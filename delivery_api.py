"""Versioned, same-process speech handoff without message transmission."""

from __future__ import annotations

import io
import wave
from contextvars import ContextVar

from .settings import BreezeError

PRIVATE_DELIVERY: ContextVar[bool] = ContextVar(
    "breeze_private_delivery", default=False
)


class DeliveryAPI:
    """Offer transient WAV synthesis to enabled plugins through the actual host registry."""

    version = 1

    def __init__(self, owner):
        self._owner = owner

    def _require(self, caller, umo: str, group_id: str = "") -> None:
        owner = self._owner
        if caller is None or caller is owner or owner.service.closed:
            raise BreezeError("插件未启用。", code="unavailable")
        active = {
            id(entry.star_cls): entry.name
            for entry in owner.context.get_all_stars()
            if entry.activated and entry.star_cls is not None and entry.name
        }
        if id(caller) not in active or id(owner) not in active:
            raise BreezeError("仅限当前已启用的插件实例。", code="unavailable")
        if not umo:
            return
        parts = umo.split(":", 2)
        if (
            len(parts) != 3
            or not all(parts)
            or parts[1] not in ("FriendMessage", "GroupMessage")
            or bool(group_id) != (parts[1] == "GroupMessage")
        ):
            raise BreezeError("请提供真实会话和对应的群信息。", code="scope")
        cfg = owner.context.get_config(umo=umo)
        enabled = cfg.get("plugin_set", ["*"])
        disabled = cfg.get("disabled_plugins", [])
        prefs = cfg.get("platform_settings", {})
        blocked = {str(i).strip() for i in prefs.get("id_blacklist") or ()}
        blocked.discard("")
        if prefs.get("enable_id_white_list"):
            permitted = {str(i).strip() for i in prefs.get("id_whitelist") or ()}
            permitted.discard("")
            if permitted and umo not in permitted and group_id not in permitted:
                adapter = owner.context.get_platform_inst(parts[0])
                if not adapter or adapter.meta().name != "webchat":
                    raise BreezeError("本会话不在允许范围。", code="scope")
        if (
            umo in blocked
            or group_id in blocked
            or any(
                name in disabled or ("*" not in enabled and name not in enabled)
                for name in (active[id(caller)], active[id(owner)])
            )
        ):
            raise BreezeError("本会话未同时启用两个插件。", code="scope")

    def capabilities(self, *, caller, umo: str = "", group_id: str = "") -> dict:
        """Describe the active voice without returning config, credentials or chat text.

        Args:
            caller: Registered plugin instance.
            umo: Optional originating session for an availability check.
            group_id: Actual group ID, required for a group session.

        Returns:
            Protocol version, settings revision, delivery format and legal controls.
        """
        self._require(caller, umo, group_id)
        service = self._owner.service
        config = service.settings()
        behavior = config["behavior"]
        profile = service.profile(config, require_provider=True)
        dynamic = behavior["dynamic_tone"]
        backend = config["backend"]
        ready = True
        if backend == "cloud":
            ready = bool(config["cloud"]["api_key"] and config["cloud"]["voice_id"])
        elif backend == "local" and config["local"]["mode"] == "reference":
            ready = bool(
                service.store and config["local"]["reference_id"] in service.store.items
            )
        return {
            "version": self.version,
            "revision": service.delivery_revision,
            "format": "wav",
            "backend": backend,
            "ready": ready,
            "max_characters": behavior["max_characters"],
            "dynamic_tone": dynamic,
            "mode": profile["mode"] if dynamic else "off",
            "styles": list(profile.get("styles", ())) if dynamic else [],
            "tags": list(profile["tags"]) if dynamic else [],
            "prompt_tags": list(profile.get("prompt_tags", profile["tags"]))
            if dynamic
            else [],
        }

    def turn_status(self, *, caller, event) -> dict:
        """Read a live turn without selecting speech or drawing another probability.

        Args:
            caller: Registered plugin instance.
            event: Original AstrBot event.

        Returns:
            Whether Breeze owns the probability decision or has handled speech.
        """
        self._require(caller, event.unified_msg_origin, str(event.get_group_id() or ""))
        state = event.get_extra("breezetts_speech_turn")
        if not state or state.session != event.unified_msg_origin:
            return {"ready": False}
        return {
            "ready": True,
            "probability_active": state.probability_active,
            "selected": state.random_selected,
            "handled": bool(state.source or state.attempted or state.audio_ids),
            "claimed": state.partner is not None,
            "ours": state.partner is caller,
            "opt_out": state.opt_out,
        }

    def claim_turn(self, *, caller, event) -> bool:
        """Reserve speech before generation if no Breeze probability or prior owner applies.

        Args:
            caller: Plugin taking responsibility for speech and control removal.
            event: The same event used for the ordinary LLM request.

        Returns:
            True for the owner, including a repeat registration on a tool continuation.
        """
        status = self.turn_status(caller=caller, event=event)
        if (
            not status["ready"]
            or status["handled"]
            or status["selected"]
            or status["probability_active"]
            or status["opt_out"]
        ):
            return False
        if status["claimed"]:
            return status["ours"]
        state = event.get_extra("breezetts_speech_turn")
        state.partner = caller
        state.autonomous = False
        return True

    async def synthesize_for_delivery(
        self,
        *,
        caller,
        umo: str,
        text: str,
        revision: str,
        group_id: str = "",
        instruction: str = "",
        event=None,
    ) -> dict:
        """Return one in-memory WAV, without sending or adding an audio library entry.

        Args:
            caller: Registered plugin responsible for permissions and billing.
            umo: Actual session, including for a background delivery.
            text: One speech unit using only advertised native controls.
            revision: Opaque revision from capabilities.
            group_id: Actual group ID for a group message.
            instruction: Optional legal direction, independent of the transcript.
            event: Original event when synthesizing a claimed ordinary reply.

        Returns:
            WAV bytes, duration in milliseconds, and a control-free transcript.

        Raises:
            BreezeError: If the turn, configuration or service is unavailable.
        """
        if not umo:
            raise BreezeError("缺少真实会话。", code="scope")
        caps = self.capabilities(caller=caller, umo=umo, group_id=group_id)
        if not caps["ready"] or caps["revision"] != revision:
            raise BreezeError("语音配置已变更或未就绪。", code="unavailable")
        if event is not None:
            status = self.turn_status(caller=caller, event=event)
            if (
                event.unified_msg_origin != umo
                or str(event.get_group_id() or "") != group_id
                or not status.get("ours")
                or status["handled"]
                or status["opt_out"]
            ):
                raise BreezeError("本轮语音未交由调用方处理。", code="scope")
        service = self._owner.service
        config = service.settings()
        token = PRIVATE_DELIVERY.set(True)
        try:
            result = await service.synthesize(
                text, config=config, for_delivery=True, instruction=instruction
            )
        finally:
            PRIVATE_DELIVERY.reset(token)
        self._require(caller, umo, group_id)
        if revision != service.delivery_revision:
            raise BreezeError("语音配置已变更。", code="unavailable")
        with wave.open(io.BytesIO(result["audio"]), "rb") as stream:
            result["duration_ms"] = round(
                1000 * stream.getnframes() / stream.getframerate()
            )
        return result

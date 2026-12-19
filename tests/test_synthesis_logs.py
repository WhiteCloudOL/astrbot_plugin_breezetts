"""Verify synthesis diagnostics retain dialogue and redact credentials."""

import asyncio
import re
from types import SimpleNamespace

import pytest
from aiohttp import web
from breezetts_test.client import SYNTHESIS_ID
from breezetts_test.delivery_api import PRIVATE_DELIVERY, DeliveryAPI
from breezetts_test.settings import BreezeError


async def test_transient_delivery_never_persists_speech(
    service, config, server, wav_audio, log_messages
):
    """A delivery request must leave no library item, raw transcript or private log context."""
    config["behavior"]["dynamic_tone"] = True
    config["backend"] = "cloud"

    async def upstream(request):
        assert (await request.json())["text"] == "Private line."
        return web.Response(body=wav_audio, content_type="audio/wav")

    config["cloud"].update(
        api_key="test-key", voice_id="opaque", base_url=await server(upstream)
    )
    caller = object()
    owner = SimpleNamespace(service=service)
    entries = [
        SimpleNamespace(name=name, star_cls=obj, activated=True)
        for name, obj in (("caller", caller), ("voice", owner))
    ]
    owner.context = SimpleNamespace(
        get_all_stars=lambda: entries, get_config=lambda **_: {}
    )
    api = DeliveryAPI(owner)
    with pytest.raises(BreezeError):
        api.capabilities(caller=object())
    spec = api.capabilities(caller=caller)
    assert "test-key" not in str(spec)
    result = await api.synthesize_for_delivery(
        caller=caller,
        umo="bot:FriendMessage:session",
        text="Private line.",
        instruction="private tone",
        revision=spec["revision"],
    )
    assert result["duration_ms"] > 0 and result["audio"].startswith(b"RIFF")
    assert (
        not PRIVATE_DELIVERY.get()
        and not service.store.items
        and not service.delivery_audio
    )
    logs = "\n".join(log_messages())
    assert (
        "Private line." not in logs
        and "private tone" not in logs
        and "test-key" not in logs
    )


@pytest.mark.parametrize("backend", ["local", "cloud"])
async def test_synthesis_logs_original_payload_and_correlated_result(
    service, config, server, wav_audio, log_messages, backend
):
    config["behavior"]["dynamic_tone"] = True
    config["backend"] = backend
    config["local"].update(mode="plain", random_seed=False, seed=42)
    config["cloud"].update(api_key="must-not-log-this-key", voice_id="opaque")

    async def upstream(request):
        if backend == "local":
            fields = await request.post()
            assert fields["text"] == "尾音不要丢。" and fields["instruction"] == "轻快"
            assert fields["seed"] == "42"
            return web.Response(body=b"\xff\x1f" * 2400, content_type="audio/pcm")
        payload = await request.json()
        assert payload["text"] == "尾音不要丢。" and payload["instructions"] == "轻快"
        return web.Response(body=wav_audio, content_type="audio/wav")

    config[backend]["base_url"] = await server(upstream)
    result = await service.synthesize("[语气:轻快]尾音不要丢。")
    messages = log_messages()
    logs = "\n".join(messages)
    start = next(m for m in messages if m.startswith("Breeze synthesis started"))
    synthesis_id = re.search(r"synthesis_id=([0-9a-f]+)", start)[1]
    assert "[语气:轻快]尾音不要丢。" in start
    marker = (
        "Breeze C++ synthesis payload"
        if backend == "local"
        else "Breeze synthesis payload"
    )
    payload = next(m for m in messages if m.startswith(marker))
    assert "尾音不要丢。" in payload and "轻快" in payload
    assert f"request_id={synthesis_id}." in payload
    assert "Breeze HTTP request" in logs and "Breeze HTTP response" in logs
    assert result["id"] in logs and "Breeze synthesis completed" in logs
    assert "must-not-log-this-key" not in logs and "Authorization" not in logs
    assert SYNTHESIS_ID.get() == ""


async def test_failed_synthesis_logs_safe_correlated_error(
    service, config, server, log_messages
):
    config["local"].update(mode="plain", api_key="secret-request-key")

    async def upstream(request):
        return web.Response(status=403, text="secret-upstream-body")

    config["local"]["base_url"] = await server(upstream)
    with pytest.raises(BreezeError):
        await service.synthesize("请记录失败的原文。")
    logs = "\n".join(log_messages())
    assert "请记录失败的原文。" in logs
    assert "Breeze HTTP request failed" in logs
    assert "Breeze synthesis failed" in logs and "upstream_http_403" in logs
    assert "secret-request-key" not in logs and "secret-upstream-body" not in logs
    assert SYNTHESIS_ID.get() == ""


async def test_concurrent_synthesis_keeps_request_ids_separate(
    service, config, server, log_messages
):
    config["local"]["mode"] = "plain"

    async def upstream(request):
        return web.Response(body=b"\xff\x1f" * 2400, content_type="audio/pcm")

    config["local"]["base_url"] = await server(upstream)
    await asyncio.gather(service.synthesize("第一条。"), service.synthesize("第二条。"))
    messages = log_messages()
    starts = [m for m in messages if m.startswith("Breeze synthesis started")]
    parents = {re.search(r"synthesis_id=([0-9a-f]+)", m)[1] for m in starts}
    requests = [m for m in messages if m.startswith("Breeze C++ synthesis payload")]
    assert len(parents) == 2 and len(requests) == 2
    assert all(
        sum(f"request_id={parent}." in m for m in requests) == 1 for parent in parents
    )
    assert SYNTHESIS_ID.get() == ""

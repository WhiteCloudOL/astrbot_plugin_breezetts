# 同进程语音接口 v1

[使用指南](usage.md) · [English](../en/usage.md)

从 BreezeTTS v1.8.0 起，已启用的 AstrBot 插件可以使用 `delivery_api` 生成一条临时 WAV。BreezeTTS 负责音色、底层服务、语气与音频格式，调用插件负责获得许可、计费提示、发送顺序与消息记录。接口本身不会发消息，也不会要求复制服务商密钥。

## 获取接口

```python
entry = context.get_registered_star("astrbot_plugin_breezetts")
api = (
    getattr(entry.star_cls, "delivery_api", None) if entry and entry.activated else None
)
if getattr(api, "version", None) != 1:
    return
caps = api.capabilities(caller=self, umo=umo, group_id=group_id)
if not caps["ready"]:
    return
```

`caller` 必须是同一宿主中另一个已启用的真实插件实例。`umo` 来自原会话，`group_id` 用实际群号，私聊传空字符串。两个插件都要在该会话可用。仅查看服务能力时可以省略会话。接口不跨进程，不要将它直接作为 HTTP 路由、聊天命令或模型工具开放。

`capabilities` 返回 `version`、`revision`、`ready`、`format`、`backend`、`max_characters`、`dynamic_tone`、`mode`、`styles`、`tags` 和 `prompt_tags`。这是本地检查。能否完成合成取决于服务端状态、音色与实际配额。工作台保存设置、重载插件后应重新取能力。不要持久化插件对象。

## 普通回复的处理权

在 `on_llm_request` 内用 `api.turn_status(caller=self, event=event)` 查看本轮状态。该操作不抽取概率。`ready` 为假时保留原有处理。`probability_active` 表示本轮概率由 BreezeTTS 负责，即便 `selected` 为假也不能再抽。`handled` 表示已有命令、工具或语音处理。`claimed`、`ours` 和 `opt_out` 分别表示已有接管者、接管者为调用方和本轮已拒绝。

只在确实要接管普通回复时调用 `api.claim_turn(caller=self, event=event)`。同一所有者重复调用幂等。返回真后，BreezeTTS 将为该轮让出语音工具、控制符处理和自动朗读。调用方需负责清理语气标签、正文与历史，并在提交前重新检查用户意愿。已有语音、语音工具执行痕迹、空结果或其他插件已处理的内容都不能重新发送。优先保留用户明确要求的原有语音工具。

## 合成和释放

```python
result = await api.synthesize_for_delivery(
    caller=self,
    umo=umo,
    group_id=group_id,
    event=event,
    text=spoken_text,
    instruction=direction,
    revision=caps["revision"],
)
wav = result["audio"]
```

普通回复传原事件且必须已成功接管。独立后台任务只用事先授权的真实会话，省略 `event`。不要构造聊天事件。请自行控制超时、配额、并发和取消，遇到异常可在尚未提交时回退文字。未知提交结果不重发。

每次调用使用当前工作台服务，可能计费。动态语调关闭时只传干净正文。开启时仅使用当前 `tags` 内的原生事件。固定语气只能用 `styles` 里的值，自由语气用简短独立指令。可以用 `[语气:温柔]` 等局部控制，合成返回一个 WAV。接口不会触发额外的语调选择模型。

结果含 `audio` 字节、`format`、`duration_ms` 和移除控制后的 `text`。调用方应仅在提交期间持有音频，若适配器要求文件，使用调用方自己的临时目录并在提交结束后清理。无需调用内部的 `release_audio`。这条路径不进入 BreezeTTS 成品库，不在 BreezeTTS 合成日志记录正文或语气。合成后端仍会接收朗读输入，也可能有其自身的留存规则。旧版工作台、命令和聊天语音的日志设置保持原样。

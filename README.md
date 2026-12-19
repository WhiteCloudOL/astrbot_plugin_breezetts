<img src="logo.png" alt="BreezeTTS" width="88" height="88">

# BreezeTTS for AstrBot

为 AstrBot 提供 BreezeBlue 官方与本地语音合成，并支持复用 AstrBot 现有的 TTS 提供商（含动态语调控制），内置音色管理与试听工作台。

许可证 [AGPL-3.0](LICENSE) · [使用指南](docs/zh/usage.md) · [同进程语音接口](docs/zh/plugin-api.md)

![BreezeTTS 工作台](docs/images/studio-desktop.webp)

## 主要功能

- **多引擎语音合成**：支持本地 `Breeze-TTS-2.cpp`、BreezeBlue 官方 API，以及 AstrBot 已配置的 TTS 提供商
- **动态语调与音频事件**：支持分段语气指令与原生音频标签（如 `[轻笑]`、`[耳语]`、`[停顿]`），并支持概率语音 LLM 语调自适应
- **音色与录音管理**：管理参考录音与文字稿、克隆或设计官方音色、维护 C++ 服务端音色库
- **语音转换（C++）**：将源录音转换为目标音色，支持保留演唱声学特征
- **多样化聊天触发**：支持聊天命令、LLM 自主调用工具或按概率自动发送语音
- **响应式工作台**：适配 PC 与移动端，提供合成试听、音色管理和连接设置三大视图

## 安装与打开

在 AstrBot 4.26.0 及以上版本的插件管理中，通过仓库地址安装：

```text
https://github.com/WhiteCloudOL/astrbot_plugin_breezetts
```

安装后进入 **插件 → BreezeTTS → BreezeTTS 工作台** 即可使用（包含“合成试听”“音色与录音”“连接与设置”三个标签页）。每次更新插件后，建议在插件管理中重载 BreezeTTS 并刷新工作台页面。

---

## 快速配置

### 1. 本地服务（Breeze-TTS-2.cpp）

插件本地 API 统一接入 **Breeze-TTS-2.cpp**，兼容以下两种部署：

| 项目 | 特点 | BaseURL 示例 |
| --- | --- | --- |
| [HoppouAI/Breeze-TTS-2.cpp](https://github.com/HoppouAI/Breeze-TTS-2.cpp) | GGUF 推理、服务端音色库、原生表单与 PCM 流 | `http://127.0.0.1:8080/v1` |
| [WhiteCloudOL/Breeze-TTS-2.cpp](https://github.com/WhiteCloudOL/Breeze-TTS-2.cpp) | 支持 Bearer 鉴权与 FIFO 请求排队 | `http://127.0.0.1:7863/v1` |

**配置步骤：**
1. 在“连接与设置”选择 **本地 API**。
2. 填写服务地址（支持根地址、`/v1` 或完整 `/v1/audio/speech`，容器部署请填容器可访问的地址）。
3. 填写 API Key（无鉴权可留空），点击 **保存并检查连接**。
4. 选择合成模式：

| 合成模式 | 说明 |
| --- | --- |
| **服务端音色（默认）** | 在“音色与录音 → 上传音色”中上传录音与准确文字稿，保存到服务端使用 |
| **使用插件参考录音** | 从插件本地录音库选择一条带准确文字稿的录音 |
| **声音设计** | 直接用自然语言描述音色，例如“声音清晰、语气温柔的年轻女性” |
| **普通朗读** | 无需参考音频或描述，直接输入文字合成 |

> **调优提示**：CFG 建议从 `1` 开始，使用声音或语气描述时可调高至 `4`；关闭“每次使用随机种子”后可填入固定种子以复现声音效果。

#### 服务端音色库与语音转换

- **音色库管理**：在“音色与录音 → 服务端音色库”中上传录音或复用插件录音创建持久音色（支持按 ID、名称、描述或文字稿搜索），也可直接选择或粘贴同步来的完整音色 ID。
- **扩展参数**：支持调整 Temperature、Top K、Top P、重复惩罚、长文本分段及最大帧数（填 `0` 或 `-1` 遵循服务端默认）。
- **语音转换**：在“合成试听 → 语音转换（C++）”中选择源录音和目标音色即可转换。普通说话建议将“保留声学码本数”设为 `0`，演唱场景可尝试 `1–2`。
- **插件参考录音**：支持上传 WAV、MP3、FLAC 或 OGG（上限 20 MiB、时长 0.1–120 秒），填写名称与文字稿后即可用于本地参考、服务端注册或官方克隆。

![C++ 服务与参数](docs/images/settings-cpp-desktop.webp)
![服务端音色库](docs/images/voices-cpp-desktop.webp)
![手机端语音转换](docs/images/conversion-cpp-mobile.webp)

### 2. BreezeBlue 官方 API

1. 在“连接与设置”选择 **BreezeBlue 官方 API**，服务地址填写 `https://api.breeze.blue/v1`。
2. 填入官方 API Key，点击 **保存并检查连接**。
3. 在“音色与录音”查询个人或公共音色并点击 **使用此音色**，也可直接在连接设置中粘贴已有 `voice_id`。
4. 按需调整模型、语言、语速、音量、表演指令及交付/输出格式（同步、流式或后台任务）。

> **创建官方音色**：在官方音色页可通过 **参考录音克隆**（录音需 ≥ 3 秒、≤ 5 MB）或 **文字设计音色** 生成预览，试听满意后保存到账号即可使用。

### 3. 复用 AstrBot TTS 提供商

在“连接与设置 → 当前服务”选择 **AstrBot TTS 提供商**，即可复用已在 AstrBot 中配置好的模型、音色和密钥（可在对应提供商设置中调整音色，并通过“合成试听”验证效果）。

已内置动态语调预设的平台与模型：

| 平台 / 模型 | 动态控制方式 |
| --- | --- |
| **Breeze 本地 / BreezeBlue** | 独立自由指令、分段语气与原生正文事件 |
| **[MiniMax Speech](https://platform.minimax.io/docs/api-reference/speech-t2a-http)** | 固定 emotion 值（2.6 支持 fluent/whisper，2.8 开放原生事件） |
| **[ElevenLabs v3 / v4](https://elevenlabs.io/docs/help-center/product/core-capabilities/text-to-speech/how-do-audio-tags-work-with-eleven-v3-and-v4)** | 自由语气转为正文方括号标签（不含旧版 `multilingual_v2`） |
| **[Fish Audio S2 / S2.1](https://github.com/fishaudio/fish-speech)** | 自由自然语言方括号标签（S1 使用圆括号情绪预设） |
| **[MiMo](https://mimo.mi.com/docs/en-US/quick-start/usage-guide/audio/speech-synthesis-v2.5)** | `style_prompt` 自由指令与正文事件 |
| **[OpenAI 指令型 TTS](https://developers.openai.com/api/reference/resources/audio/subresources/speech/methods/create)** | 独立 `instructions`（不含 `tts-1` 系列） |
| **[Gemini TTS](https://ai.google.dev/gemini-api/docs/speech-generation)** | 自由自然语言前导指令 |
| **[Dashscope Qwen / CosyVoice](https://help.aliyun.com/zh/model-studio/non-realtime-tts-user-guide)** | Qwen 使用独立指令；CosyVoice 按模型/音色支持自由指令或固定情绪 |
| **[Azure Speech](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/speech-synthesis-markup-voice)** | 固定 `style` 值（可按当前音色支持范围调整控制表） |
| **[火山引擎多情感音色](https://docs.volcengine.com/docs/doubao-voice/tone-list?lang=zh)** | `audio.emotion` 固定值（需匹配实际音色） |
| **GSVI** | 角色模型已安装的 `emotion` |

> 可通过 **连接与设置 → 编辑平台控制表** 自定义不同平台的推荐示例或允许情绪值；Breeze 平台的控制表仅作推荐参考，LLM 可自由发挥表外描述。

![Breeze 控制参考表弹窗](docs/images/expression-dialog-desktop.webp)

---

## 聊天语音与动态语调

### 聊天中使用

支持通过命令手动触发语音：

```text
/breezetts 你好，欢迎使用 BreezeTTS
/btts Hello world
/语音合成 今天也要开心
```

在“连接与设置 → 聊天与运行”中可配置自动语音行为：
- **随机语音**：按设定概率将回复中的合适片段转为语音（支持私聊与群聊分别设置概率，默认冷却间隔 90 秒）。
- **LLM 自主语音**：允许模型通过 `breeze_tts` 工具按语境主动决定是否发送语音。
- **保留朗读片段文字**：先发送文字再独立发送语音，兼顾消息完整性与 QQ 等客户端的语音转写。
- **引用回复保留文字与语音**：开启后带引用的回复也能同步附带语音。
- **输出整数秒语音**：默认开启，向上补齐语音至整数秒（适配部分客户端的时长显示习惯）。

### 动态语调与自适应

在“聊天与运行”开启 **启用动态语调** 后，命令、工作台和 `breeze_tts` 工具均支持分段语气与原生音频事件：

```text
[语气:温柔][轻笑]你终于来了。[语气:坚定]我们一起面对。[停顿]慢慢来。
```

- 支持 `[语气:描述]`、`[style:direction]`、`[話し方:説明]` 或 `[用温柔的语气]` 控制后续台词（单次最多 8 段，每段不超过 200 字符），不同语气的音频会自然拼接输出；聊天文字与转写中会自动隐藏这些控制标记。
- 工具 `breeze_tts` 还可通过 `instruction` 参数指定本次整体语气。
- **概率语音 LLM 语调自适应**：同时开启“随机语音”“启用动态语调”与本项，并选择用于判断语气的聊天模型后，插件会在随机命中语音时自动为台词匹配合适的语气或音频标签（纯自然朗读时也可以不加任何标签）。
- **自定义提示词**：点击“编辑聊天语音提示词 / 编辑概率语音自适应提示词”即可查看完整模板，并通过按钮一键插入 `{platform_name}`、`{platform_rules}`、`{audio_tags}`、`{control_syntax}`、`{output_protocol}` 等运行时变量。

![完整提示词与变量插入](docs/images/prompt-editor-desktop.webp)

---

## 注意事项与存储说明

- **官方流式格式**：BreezeBlue 选择“流式接收”时仅支持 `pcm`、`mp3`、`wav`；切换时工作台会自动适配为兼容格式，同步与后台任务支持全部格式。
- **CosyVoice 指令限制**：`v3-plus` 复刻/设计音色不支持指令，`v3-flash`、`v3.5-plus/flash` 支持自由指令，固定情感仅限[官方支持的系统音色](https://help.aliyun.com/zh/model-studio/cosyvoice-voice-list)；合并后的最终指令上限为 100 加权字符（汉字计 2，其余计 1）。
- **API Key 管理**：留空保存会保留现有密钥；需要移除时请点击输入框右侧的 **清空** 后再保存。
- **音频缓存与清理**：音频保存在 `data/plugin_data/astrbot_plugin_breezetts/`。成品与预览默认保留最近 50 条或 256 MiB（可在设置中调整），超出时自动清理较早文件；参考录音单独保存（最多 100 条）。

更多界面说明与细节请参阅 [使用文档](docs/zh/usage.md)。

## 致谢

语音触发与频率控制设计借鉴了 [astrbot_plugin_private_companion](https://github.com/menglimi/astrbot_plugin_private_companion) 中每轮概率决策、会话间隔及私聊与群聊分别配置的思路，感谢 menglimi 与项目贡献者。

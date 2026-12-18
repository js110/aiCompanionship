# 小伴 · AI Companion

一个面向个人使用的 AI 陪伴应用。每位伴侣都有自己的说话方式、音色和记忆册，可以打字、看图或连续语音聊天。聊天窗口会标明 AI 身份。

## 先试这条流程

1. 点 **创建伴侣**，填写称呼、性格与相处习惯。可选日常陪伴、偶像灵感或亲人纪念。后两种分别用于虚构互动和整理回忆，无法联系或还原本人。
2. 打开 **声音与方言**。从同一列表选择普通话、四川话、粤语、吴语、东北话、河南话、陕西话、山东话、天津话或闽南话。先试听，再保存。文字表达、语音合成和语音识别的效果分别取决于对应模型。
3. 聊一句“我喜欢喝热茶”，再说“以后回复简短一点”。在 **记忆册** 查看刚记下的内容，点 **新对话**，问“我喜欢喝什么？”。
4. 可以手动补充往事、编辑偏好，或在自己的消息下点 **记下来**。切换伴侣不会带入上一位伴侣的记录。
5. 点右上角 **语音通话** 或输入框旁的麦克风，选择 **开始通话**。可以直接插话、静音或手动打断。打字时可单独开启 **朗读回复**。

## 本机启动

使用 Python 3.11 或 3.12、Node.js 20 或 22，以及能在命令行运行的 FFmpeg。下面的命令适用于 Linux、WSL 和 macOS。服务默认只监听本机。

在仓库根目录准备后端环境。已有配置请保留。

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
test -f .env || cp .env.example .env
```

编辑 `backend/.env`。密钥只放在后端。模型供应商可能按调用量收费。

| 需要的功能 | 配置 |
| --- | --- |
| 文字聊天、性格提取、评估与调优 | 填入 `DEEPSEEK_API_KEY`，默认 `DEEPSEEK_MODEL=deepseek-flash` |
| 兼容的本地聊天服务 | 将 `DEEPSEEK_API_BASE_URL` 指向服务的 API 根路径，配置该服务的模型名和非空密钥。程序追加 `/chat/completions` |
| 看图聊天 | 对话模型还需支持图像输入 |
| 实时语音通话（S2S） | 只需 `DOUBAO_API_KEY`，使用火山引擎豆包语音的 Seeduplex 全双工服务 |
| 文字朗读默认音色、兼容转写 API | 填入 `MIMO_API_KEY` |
| 本地生成声、参考音色 | 安装下方 VoxCPM2 依赖。文字输入转本地语音无需 MiMo |
| 无密钥 | 仍可建立、编辑伴侣和记忆，导入本机录音。聊天需配置模型 |

在已激活的后端环境里启动单个服务进程。

```bash
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

另开一个终端，从仓库根目录启动前端。

```bash
cd frontend
npm ci
npm run dev
```

打开 [小伴](http://localhost:3000)、[后端状态](http://127.0.0.1:8000/health) 或 [接口文档](http://127.0.0.1:8000/docs)。使用麦克风需要 localhost 或 HTTPS 环境及浏览器授权。

也可以在仓库根目录运行 `docker compose up --build`。默认容器提供基础服务，未打包本地语音模型或 GPU 运行环境。日常通话使用 WebSocket。LiveKit 仅供实验。

## 实时语音通话

1. 在 [豆包语音控制台](https://console.volcengine.com/speech/new/setting/apikeys?projectName=default) 开通实时语音 3.0 全双工服务并取得语音服务 API Key。将 `DOUBAO_API_KEY=你的密钥` 写入后端 `backend/.env`，安装更新的 Python 依赖并重启后端。无需为通话配置 DeepSeek、MiMo 或本地 GPU。
2. 打开 **声音与方言**，选择方言和 **实时通话音色**。默认使用团子，也可选择小天、云舟或填入本人或已获授权的豆包 3.0 复刻音色 ID。每位伴侣分别保存。下方的试听只用于文字朗读。通话不会上传本地 VoxCPM2 样本，其他供应商的音色 ID 不能通用。
3. 在通话面板点 **开始通话** 并授权麦克风。建议佩戴耳机。首次连接失败时检查后端 `/health` 的 `s2s_configured`、语音服务开通情况、音色权限和额度。这个字段只反映是否配置密钥。服务不可用时会提示错误，不自动切换供应商。
4. 网页和后端跨域或使用自定义端口时，在 `CORS_ORIGINS` 里加入网页的完整来源（如 `http://127.0.0.1:3000`，多个来源用逗号分隔）。反向代理需允许 `/ws/s2s` 的 WebSocket Upgrade 并保留 Origin。Vite 和仓库的 Nginx 已代理 `/ws`。请保持单人本机使用。

如出现 **403 / 45000030** 并提示 `volc.speech.dialog` 未授权，进入[豆包语音开通管理](https://console.volcengine.com/speech/new/setting/activate)，先确认左上角的项目与 API Key 所属项目一致，再检查实时语音 3.0（Seeduplex）的开通状态。不同项目的权限相互独立。仅变更服务权限后可以直接重新拨打，若更换后端密钥则需重启。

浏览器使用 AudioWorklet 连续采集音频，每 20 ms 发送一帧 16 kHz 单声道 PCM16。后端用服务端密钥建立一条 [Seeduplex 实时连接](https://docs.volcengine.com/docs/doubao-voice/end-to-end-real-time-voice-full-duplex-version?lang=zh)，模型直接接收音频并返回 24 kHz PCM16。通话不调用独立 STT、文字对话或 TTS。面板时间从服务端判定发言结束的事件抵达浏览器算到首个回复音频包抵达，不含用户停顿和设备播放时间。

- **发往服务商的数据** 包括通话音频，以及接通时当前伴侣的角色设定、方言、最近最多 12 条聊天消息和至多 9 条记忆。通话期间由同一个模型会话维护上下文。静音会停发麦克风帧并通知服务商，挂断或关闭面板会释放麦克风。静音期间连接仍然存在，服务商可能继续计费。
- **写入本地的数据** 仅含模型返回的完整双方字幕和由用户字幕提取的记忆。音频直接在浏览器排队播放，不生成本地通话录音。开口打断会清空旧音频，手动打断也会尝试取消未生成完的回复。缺少完整字幕、播放未确认或中途挂断的轮次跳过保存。转写有误时可以在记忆册中修正。

## 本地音色

在后端虚拟环境里，先根据 [PyTorch 安装指引](https://pytorch.org/get-started/locally/) 安装与显卡驱动匹配的 torch 和 torchaudio。确认 FFmpeg 可用，再执行以下命令并重启后端。

```bash
python -m pip install "voxcpm==2.0.3"
python -m pip check
python -c "import torch; print('CUDA', torch.cuda.is_available())"
```

默认模型为 [openbmb/VoxCPM2](https://github.com/OpenBMB/VoxCPM)。首次使用可能需要下载权重，离线部署可把 `VOXCPM_MODEL_ID` 指向已有模型目录。打开 [本机语音状态](http://127.0.0.1:8000/api/voice-clone/voxcpm/status) 检查依赖、设备和加载状态。实际合成是否正常以试听为准。

- **本地生成声** 无需录音。需要更稳定的个人音色时可导入参考录音。
- **参考音色** 使用本人或获授权的 3–30 秒清晰单人录音，建议使用目标方言，文件不超过 8 MB。确认授权后导入、试听、保存。录音存到运行后端的主机，导入流程不调用云端转写。确认框是用户声明，应用无法核验权属。
- **合成方式** 使用参考音频进行推理。普通话在提供准确逐字稿且语速默认时使用续读，其他情况使用声音参考和语种指令。音色、语气和发音需实际试听，无法保证一致。模型无法使用时保留文字并显示错误。
- **撤销** 删除本地音色会移除参考文件和本版本对应的合成缓存。使用它的伴侣改用本地生成声。旧版无授权记录的音色需要重新导入。
- **云端** 默认声会把回复文字发往 MiMo。本地音色仅用于文字朗读，实时通话使用独立音色。旧版 [Noiz 接口](NOIZ_VOICE_CLONE_USAGE.md) 仍可单独调用。

## 性格和记忆怎样变化

- 创建时可粘贴已获许可、去除隐私的说话示例。配置了对话模型后会把最多 8,000 字示例发给模型分析。模型不可用时按句长和措辞估算。可手动调整五项性格参数，或用文字反馈更新设定。
- 自动记忆根据明确的第一人称偏好、“记住…”及部分风格反馈提取。仅从用户原话提取，规则会漏记或误判。说话习惯在后续对话中影响回答，删除对应记忆可以撤销长期影响。个性变化来自设定与上下文，不会训练基础模型。
- 文字聊天每轮参考同一会话最多 12 条近期消息，跨会话按关键词与时间检索最多 6 条个人信息或往事、3 条说话习惯。记忆内容可随对话发给配置的模型。选装 `chromadb` 与 `sentence-transformers` 并设置 `VECTOR_MEMORY=true` 后可额外检索同一会话的语义相关消息。
- **新对话** 会换一个会话，保留长期记忆。刷新默认恢复这位伴侣最近一次会话的 20 条消息。**关闭自动记忆** 仅停止自动提取。**删除单条记忆** 保留聊天原文。需要彻底移除当前伴侣的会话内容时，选择 **清空全部聊天和记忆**，性格设定和音色库另行管理。
- 旧版人格文件会补充默认设置。旧 Chroma 集合没有可靠的伴侣归属，因此保留旧数据但不自动参与新会话检索，升级前请备份。

## 数据边界

这是单人本机应用。伴侣 ID 用于区分角色，服务没有账户鉴权和多用户隔离。请勿直接暴露到公网或不可信局域网。设定、记忆、录音和音频缓存以明文保存在后端，分别位于 `data/`、`voice_clones/` 和 `audio_cache/`。浏览器只在本地存放当前伴侣与会话 ID。不要把密钥、私人对话、参考音频或运行时数据提交到 Git。删除本机数据不会删除外部服务保留的数据。

## 开发与验证

| 接口 | 用途 |
| --- | --- |
| `GET /api/persona/dialects` | 方言列表及试听文本 |
| `POST /api/persona`、`PUT /api/persona/{id}` | 设置 `mode`、`dialect`、朗读 `voice_id`、通话 `call_voice`（`tuanzi`、`xiaotian`、`yunzhou` 或 `clone:音色ID`）、`auto_memory` 等字段 |
| `GET /api/persona/{id}/notes`、`POST /api/persona/{id}/notes` | 读取或添加 `fact`、`story`、`style` 记忆 |
| `PUT /api/persona/{id}/notes/{note_id}`、`DELETE /api/persona/{id}/notes/{note_id}` | 修改或删除单条记忆 |
| `DELETE /api/persona/{id}/memory` | 清空该伴侣的聊天、长期记忆和关联聊天音频 |
| `WS /ws/s2s?persona_id=…&conversation_id=…` | 等待 `ready`，双向二进制音频帧，JSON 控制、字幕与播放确认 |
| `POST /api/conversation`、`POST /stream/conversation/sse` | 发送 `persona_id`、`conversation_id`、`message` 及可选的 `voice_input` |
| `POST /api/voice-clone/voxcpm` | 传 `voice_name`、Base64 格式的 `audio_data`、`authorized: true` 和可选 `transcript` |
| `POST /api/tts` | 提交 `text`、`dialect` 和 `voice_id` 试听 |

在各自目录运行测试。后端测试使用临时数据、生成的测试波形与模型替身，不调用收费模型。

```bash
(cd backend && python -m unittest discover -s tests -v)
(cd frontend && node --test tests/*.test.mjs && npm run lint && npm run build)
```

真实验收时，先试听生成声，再用同一段文字对比获授权的参考音色。检查方言发音、长句完整性与停顿，切换伴侣后确认音色和记忆没有串用。语音通话还需实测麦克风、识别准确率、首句延迟和插话体验。

## 许可证

MIT License

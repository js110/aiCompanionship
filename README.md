# 小伴 · AI Companion

一个面向个人使用的 AI 陪伴应用。每位伴侣都有自己的说话方式、音色和记忆册，可以打字、看图或连续语音聊天。聊天窗口会标明 AI 身份。

## 先试这条流程

1. 点 **创建伴侣**，从六张插画中选择头像或选用自己的照片，填写称呼、性格与相处习惯。可选日常陪伴、偶像灵感或亲人纪念。后两种分别用于虚构互动和整理回忆，无法联系或还原本人。
2. 打开 **声音与方言**。从统一列表选择普通话或 18 个方言选项之一，再保存。**试听朗读** 仅试听文字朗读音色。文字表达、语音合成和语音识别的效果分别取决于对应模型。
3. 聊一句“我喜欢喝热茶”，再说“以后回复简短一点”。在 **记忆册** 查看刚记下的内容，点 **新对话**，问“我喜欢喝什么？”。
4. 可以手动补充往事、编辑偏好，或在自己的消息下点 **记下来**。切换伴侣不会带入上一位伴侣的记录。
5. 点右上角 **语音通话** 或输入框旁的麦克风，选择 **开始通话**。可以直接插话、静音或手动打断。打字时可单独开启 **朗读回复**。

## 外观与记忆册

- 点击首页头像或打开 **性格与设定** 更换形象。头像照片支持 8 MB 以内的 JPG、PNG、WebP。浏览器将中心正方形缩放到 384 × 384，保存设定时将裁剪图同步至私有后端。旧版浏览器头像需重新保存后才同步。重新选一张插画并保存可移除照片。**看图聊天** 是独立功能，点发送会将所选图片交给看图模型。
- 初次打开时按系统外观选择湖畔或夜景。点顶部月亮或太阳切换，刷新后保留选择。浏览器启用减少动态效果时，会停用头像波纹和声波动画。
- **记忆册** 按本地最近更新时间分组。可以搜索内容、筛选“关于我”“往事”“说话习惯”，或点 **写一条**。选择 **聊聊这段往事** 会把内容追加到聊天草稿，确认发送后才会发给模型。
- 开启自动记忆后，说“以后叫我小禾”，再新开聊天或通话，模型会收到这项称呼偏好。新的明确称呼会替换同一角色自动提取的旧称呼，手动记录会保留。可以修改或删除记忆，原聊天记录需要另行清除。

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
| 文字聊天、性格成长与评估 | 填入 `DEEPSEEK_API_KEY`，默认 `DEEPSEEK_MODEL=deepseek-flash`。性格成长还要求模型支持 JSON 输出（`response_format=json_object`） |
| 兼容的本地聊天服务 | 将 `DEEPSEEK_API_BASE_URL` 指向服务的 API 根路径，配置该服务的模型名和非空密钥。程序追加 `/chat/completions` |
| 看图聊天 | 对话模型还需支持图像输入 |
| 实时语音通话（S2S） | 只需 `DOUBAO_API_KEY`，使用火山引擎豆包语音的 Seeduplex 全双工服务 |
| 注册或查询通话复刻音色 | 同一项目的 `DOUBAO_API_KEY`、声音复刻 3.0 权限与已有音色 ID |
| 文字朗读默认音色、兼容转写 API | 填入 `MIMO_API_KEY` |
| 可选云端录音转写 | `VOICE_STT_PROVIDER=deepgram` 或 `assemblyai`，配置对应 API Key |
| 可选普通话默认朗读 | `VOICE_TTS_PROVIDER=deepgram`，配置 `DEEPGRAM_API_KEY` |
| 本地生成声、参考音色 | 安装下方 VoxCPM2 依赖。文字输入转本地语音无需 MiMo |
| 无密钥 | 仍可建立、编辑伴侣和记忆，导入本机录音。聊天需配置模型 |

### 可选云端语音适配器

在原有 `backend/.env` 中新增字段（不要覆盖对话模型、豆包或克隆配置）：

```dotenv
VOICE_STT_PROVIDER=deepgram
VOICE_TTS_PROVIDER=deepgram
DEEPGRAM_API_KEY=
DEEPGRAM_STT_MODEL=nova-3
DEEPGRAM_STT_LANGUAGE=multi
DEEPGRAM_TTS_MODEL=flux-wenjing-zh
ASSEMBLYAI_API_KEY=
ASSEMBLYAI_STT_MODEL=assemblyai-stt-3-7
```

将 STT 选项切换为 `assemblyai` 并重启后端可比较两种录音转写；默认 `auto` 保留原有 MiMo/Noiz 路径。Deepgram 使用固定普通话音色，不取代已选择的克隆或方言音色。两者适配现有录音转写 → 文字对话 → 朗读流程，不改变 Seeduplex 原生全双工 S2S。选择云端 STT 会向相应供应商上传音频，选择云端 TTS 会发送回复文本；仅应在获得录音者同意后使用，不应把私密亲属录音用于未授权测试。密钥仅保存于后端环境变量或被 Git 忽略的 `.env` 文件。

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
2. 打开 **声音与方言**，选择方言和 **实时通话音色**。默认使用团子，也可选择小天、云舟或填入本人或已获授权的豆包 3.0 复刻音色 ID。每位伴侣分别保存。“试听朗读”只用于文字朗读，复刻音色的试听在查询结果中。通话不会上传本地 VoxCPM2 样本，其他供应商的音色 ID 不能通用。
3. 在通话面板点 **开始通话** 并授权麦克风。建议佩戴耳机。首次连接失败时检查后端 `/health` 的 `s2s_configured`、语音服务开通情况、音色权限和额度。这个字段只反映是否配置密钥。服务不可用时会提示错误，不自动切换供应商。
4. 网页和后端跨域或使用自定义端口时，在 `CORS_ORIGINS` 里加入网页的完整来源（如 `http://127.0.0.1:3000`，多个来源用逗号分隔）。反向代理需允许 `/ws/s2s` 的 WebSocket Upgrade 并保留 Origin。Vite 和仓库的 Nginx 已代理 `/ws`。多设备访问请使用下方私有部署配置。

如出现 **403 / 45000030** 并提示 `volc.speech.dialog` 未授权，进入[豆包语音开通管理](https://console.volcengine.com/speech/new/setting/activate)，先确认左上角的项目与 API Key 所属项目一致，再检查实时语音 3.0（Seeduplex）的开通状态。不同项目的权限相互独立。仅变更服务权限后可以直接重新拨打，若更换后端密钥则需重启。

浏览器使用 AudioWorklet 连续采集音频，每 20 ms 发送一帧 16 kHz 单声道 PCM16。后端用服务端密钥建立一条 [Seeduplex 实时连接](https://docs.volcengine.com/docs/doubao-voice/end-to-end-real-time-voice-full-duplex-version?lang=zh)，模型直接接收音频并返回 24 kHz PCM16。通话不调用独立 STT、文字对话或 TTS。通话计时从服务就绪开始。波形显示本机麦克风或正在播放的回复音量。隐藏字幕只影响屏幕显示，完整轮次仍会保留文字。“语音结束至首包”统计从收到发言结束事件到收到首个回复音频包，不含用户停顿和设备播放时间。

- **发往服务商的数据** 包括通话音频，以及接通时当前伴侣的角色设定、方言、已应用的最新说话习惯、最近最多 12 条聊天消息和至多 9 条记忆。通话期间由同一个模型会话维护上下文。静音会停发麦克风帧并通知服务商，挂断或关闭面板会释放麦克风。静音期间连接仍然存在，服务商可能继续计费。
- **写入本地的数据** 仅含模型返回的完整双方字幕和由用户字幕提取的记忆。音频直接在浏览器排队播放，不生成本地通话录音。开口打断会清空旧音频，手动打断也会尝试取消未生成完的回复。缺少完整字幕、播放未确认或中途挂断的轮次跳过保存。转写有误时可以在记忆册中修正。

### 用授权录音复刻通话音色

1. 在 **声音与方言 → 实时通话音色** 选择 **已授权的豆包复刻音色**，填写控制台已有的 3.0 音色 ID，先点 **查询状态**。已有可用音色可直接保存，无需再次上传。应用不会购买槽位或创建自定义后付费 ID。
2. 要重新训练，点 **用录音复刻**，选择 10–60 秒、最大 10 MB 的清晰中文单人录音。本机试听后确认使用授权和训练影响，再点 **上传并训练此音色**。训练可能产生费用、消耗次数并覆盖所有使用同一 ID 的伴侣的声音。后端检查时长和音量，转换为 24 kHz 单声道 WAV 后提交给豆包，不保存这份训练样本。
3. 超时或尚未就绪时先查询状态，避免重复训练。如果服务返回受支持的试听地址，可以在结果区试听，链接约一小时后失效。点 **保存并使用** 后在下次通话中使用。首次使用后付费音色可能产生槽位费，切换音色或删除本地伴侣不会删除云端音色。

参见火山引擎的 [3.0 音色注册](https://docs.volcengine.com/docs/doubao-voice/seed-tts-3-0-voice-cloning-register?lang=zh) 和 [音色查询](https://docs.volcengine.com/docs/doubao-voice/seed-tts-3-0-voice-query?lang=zh)。通话权限与复刻权限需分别确认，实际效果请用目标方言试听和通话验证。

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

### 让伴侣从反馈和示例学习

1. 打开 **性格与设定 → 性格成长**，输入“我说工作很累的时候，先听我说完，不要急着给建议”，或粘贴经授权、去除隐私的目标说话者示例。新建伴侣也可以先生成建议。
2. 点 **生成性格建议**。当前已学习的说话习惯、反馈（最多 2,000 字）与示例（最多 8,000 字）会发给配置的对话模型。默认不附带聊天。勾选后才附带这位伴侣当前会话最近最多 12 条消息（含已保存的通话字幕，每条最多 600 字）。不会额外读取记忆册。
3. 检查或编辑建议，点 **应用并保存**。新习惯用于后续文字对话和新接通的实时通话。预览和放弃建议不会修改设定。**查看上个版本或重置** 可撤回上次学习或清除学习记录。每位伴侣在 `data/personas.json` 中最多保留 8 个版本，学习记录不保存原始示例和反馈。

直接调用 [LangChain LangMem 的 prompt_memory 优化器](https://langchain-ai.github.io/langmem/guides/optimize_memory_prompt/) 从示例和反馈更新交流习惯。升级时重新安装 `backend/requirements.txt`，无需单独的 LangMem 密钥。模型不可用或输出校验失败时保留原设定。参考 [Letta 的分块记忆设计](https://docs.letta.com/v1-sdk/memory/memory-blocks) 分开维护基础角色、已学会的交流习惯和用户记忆。没有调用 Letta 服务。优化器不改身份、陪伴方式、五项手动参数或模型权重。应用层只将当前版本作为参考资料提供给对话模型。

### 聊天记忆

- 自动记忆根据明确的第一人称偏好、“记住…”及部分风格反馈提取。仅从用户原话提取，规则会漏记或误判。说话习惯在后续对话中影响回答，删除对应记忆可以停止引用这条记录。已应用的性格学习与聊天记忆单独管理。个性变化来自设定与上下文，不会训练基础模型。
- 文字聊天每轮参考同一会话最多 12 条近期消息，跨会话按关键词与时间检索最多 6 条个人信息或往事、3 条说话习惯。记忆内容可随对话发给配置的模型。选装 `chromadb` 与 `sentence-transformers` 并设置 `VECTOR_MEMORY=true` 后可额外检索同一会话的语义相关消息。
- **新对话** 会换一个会话，保留长期记忆。刷新默认恢复这位伴侣最近一次会话的 20 条消息。**关闭自动记忆** 仅停止自动提取。**删除单条记忆** 保留聊天原文。需要彻底移除当前伴侣的会话内容时，选择 **清空全部聊天和记忆**，性格设定和音色库另行管理。
- 旧版人格文件会补充默认设置。旧 Chroma 集合没有可靠的伴侣归属，因此保留旧数据但不自动参与新会话检索，升级前请备份。

## 数据边界

这是单人应用。所有持有访问密钥的设备共享全部资料和管理权限。后端明文保存档案、聊天、参考录音与缓存。浏览器会话存储保存访问密钥，小程序保存在微信本地存储。外部模型有独立的数据保留策略。请保管好主机、设备和备份密码。

## 三端私有部署

1. 在后端 `backend/.env` 设置随机的 `ACCESS_TOKEN`（可用 `openssl rand -hex 32` 生成）。本机开发留空允许免密访问。把网页的 HTTPS 来源与 `capacitor://localhost,https://localhost` 加到 `CORS_ORIGINS`。模型密钥只填在后端。
2. 在仓库根目录执行 `docker compose -f docker-compose.yml -f compose.private.yaml up -d --build`。私有配置在缺少访问密钥时拒绝启动。使用单个后端进程，确保备份和恢复可以独占访问。确认未授权请求 `/api/persona` 返回 401。
3. 将域名解析到服务器，允许 80 和 443 端口。宿主机 Caddy 设置环境变量 `COMPANION_DOMAIN` 为域名，使用仓库根目录的 Caddyfile。代理转发至本机 3000 端口，保留 WebSocket Upgrade 和 Sec-WebSocket-Protocol。不要记录 Authorization、WebSocket 协议头及请求体。
4. 网页同源时地址留空，App 首次打开填写 HTTPS 地址及访问密钥。首次升级按各伴侣最近有消息的会话初始化。各端打开时读取当前伴侣及当前会话。网页「私有空间」可切回最近 50 个有消息的会话。并行打开时可刷新获取其他设备的最新消息。

### App 和微信小程序

- 在 `frontend` 下执行 `npm ci && npm run build && npx cap sync`。每次修改 Web 后重新构建和同步。
- Android 使用 JDK 17、Android SDK 34。在 Android Studio 打开 `frontend/android` 或进入该目录执行 `./gradlew assembleDebug`。
- iOS 在装有 Xcode 和 CocoaPods 的 Mac 上同步后执行 `npx cap open ios`，设置自己的签名团队和 Bundle ID 后运行。两端使用 WebView 前台通话，需授权麦克风。App 可在添加提醒时授权本地通知，每次同步取最近 32 个未来提醒。网页打开时每分钟检查一次到期提醒。
- 微信开发者工具导入 `miniprogram`，用自己的 AppID 替换测试标识，配置 request 和 uploadFile 合法域名以及录音隐私说明。设置页面连接 HTTPS 服务。语音先转写，确认后再发送。提醒页可查看和完成提醒。

### 私有空间

- 「整理这段对话」手动请求模型归纳最近 24 条未整理的用户消息，每条截取前 600 字，最多新增 5 条笔记。可在记忆册修改或删除。导入授权的说话范例时使用逐行「说话人：内容」格式。录音转写需先填写目标说话人并提供上一句对话。文字聊天会把至多两组范例原文作为风格参考发给模型。清空全部聊天和记忆同时清除该角色的范例和提醒。
- 网页加密备份包含全部角色、会话、记忆、提醒、范例和本地 VoxCPM 参考音色。使用独立的 12 字符以上密码，解密前数据包上限 64 MiB。备份不含模型密钥、云端音色、评估报告和缓存。恢复会覆盖上述备份范围内的当前数据。先结束所有通话并另存当前备份，停用并移走旧向量索引。密码丢失无法恢复。

## 开发与验证

| 接口 | 用途 |
| --- | --- |
| `GET /api/persona/dialects` | 方言列表及试听文本 |
| `POST /api/persona`、`PUT /api/persona/{id}` | 设置 `mode`、`dialect`、朗读 `voice_id`、通话 `call_voice`（`tuanzi`、`xiaotian`、`yunzhou` 或 `clone:音色ID`）、`auto_memory` 等字段 |
| `POST /api/persona/growth/preview` | 提交 `feedback`、`examples`，可选 `persona_id`。仅在提供 `conversation_id` 时读取指定会话。返回 `style` 和 `message_count`，不写入 |
| `PUT /api/persona/{id}` | `growth_change` 包含 `action`（`apply`、`undo` 或 `clear`）和上次读取的 `expected_updated_at`，应用时另传 `text`。版本冲突返回 409。新建伴侣可传 `initial_style` |
| `GET /api/persona/{id}/notes`、`POST /api/persona/{id}/notes` | 读取或添加 `fact`、`story`、`style` 记忆 |
| `PUT /api/persona/{id}/notes/{note_id}`、`DELETE /api/persona/{id}/notes/{note_id}` | 修改或删除单条记忆 |
| `DELETE /api/persona/{id}/memory` | 清空该伴侣的聊天、长期记忆和关联聊天音频 |
| `WS /ws/s2s?persona_id=…&conversation_id=…` | 等待 `ready`，双向二进制音频帧，JSON 控制、字幕与播放确认 |
| `POST /api/conversation`、`POST /stream/conversation/sse` | 发送 `persona_id`、`conversation_id`、`message` 及可选的 `voice_input` |
| `POST /api/voice-clone/doubao/status` | 使用 `speaker_id` 查询 3.0 可用状态、剩余次数和试听地址 |
| `POST /api/voice-clone/doubao/register` | 提交已有 `speaker_id`、Base64 格式的 `audio_data`、`authorized: true` 和 `confirm_training: true`，触发云端训练 |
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

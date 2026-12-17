# 小伴 · AI Companion

一个面向个人使用的 AI 陪伴应用。每位伴侣都有自己的说话方式、音色和记忆册，可以打字、看图或连续语音聊天。聊天窗口会标明 AI 身份。

## 先试这条流程

1. 点 **创建伴侣**，填写称呼、性格与相处习惯。可选日常陪伴、偶像灵感或亲人纪念。后两种分别用于虚构互动和整理回忆，无法联系或还原本人。
2. 打开 **声音与方言**。从同一列表选择普通话、四川话、粤语、吴语、东北话、河南话、陕西话、山东话、天津话或闽南话。先试听，再保存。文字表达、语音合成和语音识别的效果分别取决于对应模型。
3. 聊一句“我喜欢喝热茶”，再说“以后回复简短一点”。在 **记忆册** 查看刚记下的内容，点 **新对话**，问“我喜欢喝什么？”。
4. 可以手动补充往事、编辑偏好，或在自己的消息下点 **记下来**。切换伴侣不会带入上一位伴侣的记录。
5. 开启 **语音回复** 可自动合成并播放。右上角 **语音通话** 使用浏览器录音，检测到停顿后转写，再按句合成和播放。可开口打断，建议使用耳机。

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
| 语音输入、默认合成声 | 填入 `MIMO_API_KEY`，语音识别使用自动语言检测 |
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

也可以在仓库根目录运行 `docker compose up --build`。默认容器提供基础服务，未打包本地语音模型或 GPU 运行环境。LiveKit 仍是实验性接入，日常通话使用浏览器录音和 SSE。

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
- **云端** 默认声会把回复文字发往 MiMo。选择本地音色只改变合成环节，麦克风录音仍交给配置的识别服务。旧版 [Noiz 接口](NOIZ_VOICE_CLONE_USAGE.md) 仍可单独调用。

## 性格和记忆怎样变化

- 创建时可粘贴已获许可、去除隐私的说话示例。配置了对话模型后会把最多 8,000 字示例发给模型分析。模型不可用时按句长和措辞估算。可手动调整五项性格参数，或用文字反馈更新设定。
- 自动记忆根据明确的第一人称偏好、“记住…”及部分风格反馈提取。仅从用户原话提取，规则会漏记或误判。说话习惯在后续对话中影响回答，删除对应记忆可以撤销长期影响。个性变化来自设定与上下文，不会训练基础模型。
- 每轮参考同一会话最多 12 条近期消息，跨会话按关键词与时间检索最多 6 条个人信息或往事、3 条说话习惯。记忆内容可随对话发给配置的模型。选装 `chromadb` 与 `sentence-transformers` 并设置 `VECTOR_MEMORY=true` 后可额外检索同一会话的语义相关消息。
- **新对话** 会换一个会话，保留长期记忆。刷新默认恢复这位伴侣最近一次会话的 20 条消息。**关闭自动记忆** 仅停止自动提取。**删除单条记忆** 保留聊天原文。需要彻底移除当前伴侣的会话内容时，选择 **清空全部聊天和记忆**，性格设定和音色库另行管理。
- 旧版人格文件会补充默认设置。旧 Chroma 集合没有可靠的伴侣归属，因此保留旧数据但不自动参与新会话检索，升级前请备份。

## 数据边界

这是单人本机应用。伴侣 ID 用于区分角色，服务没有账户鉴权和多用户隔离。请勿直接暴露到公网或不可信局域网。设定、记忆、录音和音频缓存以明文保存在后端，分别位于 `data/`、`voice_clones/` 和 `audio_cache/`。浏览器只在本地存放当前伴侣与会话 ID。不要把密钥、私人对话、参考音频或运行时数据提交到 Git。删除本机数据不会删除外部服务保留的数据。

## 开发与验证

| 接口 | 用途 |
| --- | --- |
| `GET /api/persona/dialects` | 方言列表及试听文本 |
| `POST /api/persona`、`PUT /api/persona/{id}` | 设置 `mode`、`dialect`、`voice_id`、`auto_memory` 等字段 |
| `GET /api/persona/{id}/notes`、`POST /api/persona/{id}/notes` | 读取或添加 `fact`、`story`、`style` 记忆 |
| `PUT /api/persona/{id}/notes/{note_id}`、`DELETE /api/persona/{id}/notes/{note_id}` | 修改或删除单条记忆 |
| `DELETE /api/persona/{id}/memory` | 清空该伴侣的聊天、长期记忆和关联聊天音频 |
| `POST /api/conversation`、`POST /stream/conversation/sse` | 发送 `persona_id`、`conversation_id`、`message` 及可选的 `voice_input` |
| `POST /api/voice-clone/voxcpm` | 传 `voice_name`、Base64 格式的 `audio_data`、`authorized: true` 和可选 `transcript` |
| `POST /api/tts` | 提交 `text`、`dialect` 和 `voice_id` 试听 |

在各自目录运行测试。后端测试使用临时数据、生成的测试波形与模型替身，不调用收费模型。

```bash
(cd backend && python -m unittest discover -s tests -v)
(cd frontend && npm run lint && npm run build)
```

真实验收时，先试听生成声，再用同一段文字对比获授权的参考音色。检查方言发音、长句完整性与停顿，切换伴侣后确认音色和记忆没有串用。语音通话还需实测麦克风、识别准确率、首句延迟和插话体验。

## 许可证

MIT License

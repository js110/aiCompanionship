# AI Companion - 智能陪伴助手

一个能够从对话中学习、支持语音交互的AI陪伴机器人，可以模拟特定人物的声音，提供情感陪伴。

## 项目概述

这是一个全栈AI应用，包含：
- **后端**: FastAPI + Python，集成国产LLM API
- **前端**: React + TypeScript，现代化聊天界面
- **核心功能**: 对话记忆、语音识别、语音合成、声音克隆
- **部署**: Docker容器化，支持本地和云端部署

## 功能特性

### 🤖 智能对话
- 集成智谱AI、百度文心一言等国产LLM
- 上下文感知，保持对话连贯性
- 个性化回复，模拟人类对话风格

### 🧠 学习记忆
- 向量数据库存储对话历史
- 基于语义搜索相关记忆
- 长期记忆用户偏好和重要信息

### 🎤 语音交互
- 语音输入（Speech-to-Text）
- 语音回复（Text-to-Speech）
- 支持实时语音对话

### 🎭 声音克隆
- 支持训练自定义声音模型
- 可模拟特定人物的声音
- 多种预设声音可选

### 🔄 实时通信
- WebSocket双向通信
- Server-Sent Events流式响应
- 实时打字机效果

## 快速开始

### 环境要求
- Python 3.8+
- Node.js 18+
- Redis（可选，用于缓存）
- Docker（可选，用于容器化部署）

### 1. 克隆项目
```bash
git clone <repository-url>
cd yuyin
```

### 2. 配置API密钥
```bash
cd backend
cp .env.example .env
# 编辑.env文件，配置你的API密钥
```

需要配置的API密钥：
- 智谱AI API Key
- 百度语音API Key（可选）
- 阿里云语音合成（可选）

### 3. 启动后端服务
```bash
cd backend
python run.py
```
后端将在 http://localhost:8000 启动

### 4. 启动前端服务
```bash
cd frontend
npm install
npm run dev
```
前端将在 http://localhost:3000 启动

### 5. 使用Docker（推荐）
```bash
# 使用Docker Compose启动所有服务
docker-compose up -d

# 查看日志
docker-compose logs -f
```

## 项目结构

```
yuyin/
├── backend/                 # FastAPI后端
│   ├── api/                # API路由
│   ├── services/           # 业务逻辑服务
│   │   ├── llm_service.py      # LLM服务
│   │   ├── memory_service.py   # 记忆服务
│   │   ├── voice_service.py    # 语音服务
│   │   ├── voice_clone_service.py # 声音克隆
│   │   └── streaming_service.py   # 流式服务
│   ├── models/             # 数据模型
│   ├── config.py           # 配置管理
│   ├── main.py             # 主应用
│   ├── run.py              # 启动脚本
│   ├── requirements.txt    # Python依赖
│   └── Dockerfile          # Docker配置
├── frontend/               # React前端
│   ├── src/
│   │   ├── components/     # React组件
│   │   ├── lib/           # 工具函数
│   │   ├── types.ts       # TypeScript类型
│   │   └── App.tsx        # 主应用
│   ├── package.json       # Node.js依赖
│   └── Dockerfile         # Docker配置
├── models/                 # 模型文件
├── voice_samples/          # 声音样本
├── docker-compose.yml      # Docker Compose配置
└── README.md              # 项目文档
```

## API文档

启动后端服务后，访问 http://localhost:8000/docs 查看完整的API文档。

### 主要API端点

#### 对话API
- `POST /api/conversation` - 发送消息
- `GET /api/memories/{conversation_id}` - 获取对话记忆
- `DELETE /api/memories/{conversation_id}` - 清除对话记忆

#### 语音API
- `POST /api/tts` - 文本转语音
- `POST /api/stt` - 语音转文本

#### 流式API
- `WS /ws/conversation` - WebSocket实时对话
- `POST /stream/conversation/sse` - SSE流式对话
- `POST /stream/voice` - 流式语音合成

#### 系统API
- `GET /health` - 健康检查
- `GET /api/statistics` - 系统统计

## 配置说明

### 后端配置（backend/.env）
```env
# LLM API配置
ZHIPU_API_KEY=your_zhipu_api_key
BAIDU_API_KEY=your_baidu_api_key
BAIDU_SECRET_KEY=your_baidu_secret_key

# 语音API配置
BAIDU_SPEECH_API_KEY=your_baidu_speech_api_key
BAIDU_SPEECH_SECRET_KEY=your_baidu_speech_secret_key

# 应用配置
DEBUG=true
PORT=8000
CORS_ORIGINS=http://localhost:3000
```

### 前端配置（frontend/vite.config.ts）
```typescript
server: {
  proxy: {
    '/api': {
      target: 'http://localhost:8000',
      changeOrigin: true,
    }
  }
}
```

## 声音克隆使用指南

### 1. 准备声音样本
- 收集目标人物的清晰录音（建议5-10分钟）
- 保存为WAV格式，采样率16kHz
- 确保录音环境安静，无背景噪音

### 2. 训练声音模型
```bash
# 通过API训练
curl -X POST http://localhost:8000/api/voice/train \
  -F "audio_files=@sample1.wav" \
  -F "audio_files=@sample2.wav" \
  -F "transcripts=这是第一段录音" \
  -F "transcripts=这是第二段录音" \
  -F "model_name=my_voice"
```

### 3. 使用自定义声音
```bash
# 使用自定义声音进行TTS
curl -X POST http://localhost:8000/api/tts \
  -H "Content-Type: application/json" \
  -d '{
    "text": "你好，我是你的AI陪伴助手",
    "voice_model": "custom_my_voice"
  }'
```

## 百度大模型声音复刻使用指南

百度大模型声音复刻是使用全新自研语音大模型算法打造的轻量级音色定制方案。用户只需录制5秒的音频，即可极速复刻音色。

### 功能特点
- **极速复刻**: 最低5秒即可完成高品质复刻
- **自定义文本复刻**: 无需指定音频文本，实现自由复刻
- **方言支持**: 支持河南话、上海话、四川话、湖南话、贵州话
- **精准还原**: 精准还原音色特点、说话风格、韵律起伏

### 1. 获取训练文本（可选，用于指定文本复刻）
```bash
# 获取训练文本
curl -X GET "http://localhost:8000/api/baidu-voice-clone/training-text"
```

### 2. 分析音频是否适合克隆
```bash
# 上传音频进行分析
curl -X POST "http://localhost:8000/api/baidu-voice-clone/analyze-audio" \
  -F "file=@your_audio.wav"
```

### 3. 创建百度声音克隆
```bash
# 创建百度声音克隆
curl -X POST "http://localhost:8000/api/voice-clone" \
  -H "Content-Type: application/json" \
  -d '{
    "audio_data": "base64编码的音频数据",
    "voice_name": "我的声音",
    "description": "温柔的女声",
    "provider": "baidu",
    "text_id": "可选训练文本ID"
  }'
```

### 4. 使用百度克隆声音进行语音合成
```bash
# 使用百度克隆声音
curl -X POST "http://localhost:8000/api/tts" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "你好，这是用我的克隆声音说的话",
    "voice_id": "baidu_123456",  # 百度克隆声音ID（baidu_前缀）
    "speed": 1.0,
    "pitch": 1.0,
    "volume": 1.0,
    "dialect": "zh-CN-henan",  # 可选方言
    "media_type": "mp3"
  }'
```

### 5. 管理克隆声音
```bash
# 列出所有克隆声音
curl -X GET "http://localhost:8000/api/voice-clone?provider=baidu"

# 获取克隆声音详情
curl -X GET "http://localhost:8000/api/voice-clone/baidu_123456"

# 删除克隆声音
curl -X DELETE "http://localhost:8000/api/voice-clone/baidu_123456"
```

### 6. 获取支持的方言
```bash
# 获取支持的方言列表
curl -X GET "http://localhost:8000/api/baidu-voice-clone/dialects"
```

### 音频要求
- **格式**: WAV、MP3、OGG、AAC
- **时长**: 5-20秒（建议10秒左右）
- **大小**: 5MB以内
- **采样率**: 16kHz推荐
- **声道**: 单声道
- **内容**: 清晰人声，无背景噪音

### 注意事项
1. 百度声音复刻API需要有效的百度语音API密钥
2. 创建的克隆声音如果在1年内没有使用会被自动删除
3. 支持方言迁移功能（如：普通话声音合成河南话）
4. 建议使用普通话或对应方言进行音色创建以获得最佳效果

## 豆包语音（火山引擎）使用指南

豆包语音是字节跳动火山引擎提供的语音合成服务，支持高质量的文本转语音和声音复刻功能。

### 功能特点
- **高质量语音合成**: 提供多种发音人，音质清晰自然
- **声音复刻支持**: 支持自定义声音克隆
- **混音功能**: 支持多个音色混合合成
- **情感控制**: 支持情感参数调节
- **WebSocket流式**: 基于WebSocket的双向流式API

### 1. 配置豆包语音API
在 `backend/.env` 文件中添加以下配置：
```env
# 豆包语音配置（火山引擎）
DOUBAO_APP_ID=your_doubao_app_id
DOUBAO_ACCESS_TOKEN=your_doubao_access_token
DOUBAO_RESOURCE_ID=seed-tts-2.0
```

### 2. 使用豆包语音进行TTS
```bash
# 使用豆包语音进行TTS
curl -X POST "http://localhost:8000/api/tts" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "你好，这是豆包语音测试",
    "voice_id": "doubao_default",  # 使用豆包语音
    "speed": 1.0,
    "pitch": 1.0
  }'
```

### 3. 创建豆包语音克隆
```bash
# 创建豆包语音克隆
curl -X POST "http://localhost:8000/api/voice-clone" \
  -H "Content-Type: application/json" \
  -d '{
    "audio_data": "base64编码的音频数据",
    "voice_name": "我的豆包声音",
    "description": "使用豆包语音克隆",
    "provider": "doubao"
  }'
```

### 4. 使用豆包克隆声音
```bash
# 使用豆包克隆声音
curl -X POST "http://localhost:8000/api/tts" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "你好，这是用我的豆包克隆声音说的话",
    "voice_id": "doubao_clone_123",  # 豆包克隆声音ID（doubao_前缀）
    "speed": 1.0,
    "pitch": 1.0
  }'
```

### 5. 管理豆包克隆声音
```bash
# 列出豆包克隆声音
curl -X GET "http://localhost:8000/api/voice-clone?provider=doubao"

# 获取豆包克隆声音详情
curl -X GET "http://localhost:8000/api/voice-clone/doubao_clone_123"

# 删除豆包克隆声音
curl -X DELETE "http://localhost:8000/api/voice-clone/doubao_clone_123"
```

### 6. 获取可用发音人
```bash
# 获取豆包语音支持的发音人列表
# 注意：此功能需要调用豆包语音API，当前为模拟实现
```

### 音频要求
- **格式**: WAV、MP3等常见格式
- **时长**: 建议5-20秒
- **采样率**: 16kHz推荐
- **声道**: 单声道推荐
- **内容**: 清晰人声，无背景噪音

### 注意事项
1. 豆包语音API需要有效的App ID和Access Token
2. 声音复刻功能可能需要额外的资源ID配置
3. WebSocket连接需要保持活跃状态
4. 建议使用普通话进行音色创建以获得最佳效果

## 开发指南

### 添加新功能

#### 后端开发
1. 在 `services/` 目录下创建新的服务类
2. 在 `api/` 目录下添加路由
3. 在 `models/schemas.py` 中定义数据模型
4. 更新 `requirements.txt` 添加依赖

#### 前端开发
1. 在 `src/components/` 下创建React组件
2. 在 `src/lib/api.ts` 中添加API调用
3. 在 `src/types.ts` 中定义TypeScript类型
4. 更新 `package.json` 添加依赖

### 测试
```bash
# 后端测试
cd backend
python -m pytest tests/

# 前端测试
cd frontend
npm test
```

## 部署指南

### 生产环境部署

#### 1. 使用Docker Compose
```bash
# 构建并启动
docker-compose -f docker-compose.prod.yml up -d

# 查看状态
docker-compose ps

# 查看日志
docker-compose logs -f
```

#### 2. 手动部署
```bash
# 后端
cd backend
pip install -r requirements.txt
python main.py --port 8000 --workers 4

# 前端
cd frontend
npm run build
# 将dist目录部署到Nginx/Apache
```

### 环境变量配置（生产环境）
```env
# 应用配置
DEBUG=false
PORT=8000
CORS_ORIGINS=https://your-domain.com

# 数据库配置
REDIS_URL=redis://redis:6379/0
CHROMA_PERSIST_DIRECTORY=./chroma_db

# LLM API配置
ZHIPU_API_KEY=your_zhipu_api_key
BAIDU_API_KEY=your_baidu_api_key
BAIDU_SECRET_KEY=your_baidu_secret_key
ALIYUN_ACCESS_KEY_ID=your_aliyun_access_key_id
ALIYUN_ACCESS_KEY_SECRET=your_aliyun_access_key_secret

# 语音API配置（百度声音复刻必需）
BAIDU_SPEECH_API_KEY=your_baidu_speech_api_key
BAIDU_SPEECH_SECRET_KEY=your_baidu_speech_secret_key
ALIYUN_TTS_APP_KEY=your_aliyun_tts_app_key

# 声音克隆配置
VOICE_CLONE_ENABLED=true
DEFAULT_VOICE_MODEL=baidu_standard
```

## 故障排除

### 常见问题

1. **后端启动失败**
   ```bash
   # 检查Python版本
   python --version
   
   # 检查依赖
   pip install -r requirements.txt
   
   # 检查端口占用
   lsof -i :8000
   ```

2. **前端无法连接后端**
   ```bash
   # 检查后端是否运行
   curl http://localhost:8000/health
   
   # 检查CORS配置
   # 确保CORS_ORIGINS包含前端地址
   ```

3. **语音功能不可用**
   ```bash
   # 检查API密钥配置
   # 检查网络连接
   # 检查音频文件权限
   ```

4. **内存占用过高**
   ```bash
   # 调整向量数据库设置
   # 清理旧的内存数据
   # 增加系统内存
   ```

### 日志查看
```bash
# Docker日志
docker-compose logs backend
docker-compose logs frontend

# 后端日志
tail -f backend/logs/app.log

# 前端日志
# 浏览器开发者工具 Console
```

## 性能优化建议

### 后端优化
1. 启用Redis缓存频繁查询
2. 使用连接池管理数据库连接
3. 启用Gzip压缩响应
4. 配置合理的超时设置

### 前端优化
1. 启用代码分割（Code Splitting）
2. 使用CDN加载静态资源
3. 启用浏览器缓存
4. 优化图片和音频资源

### 数据库优化
1. 定期清理旧的内存数据
2. 创建合适的索引
3. 使用批量操作减少IO

## 安全建议

1. **API密钥安全**
   - 不要将API密钥提交到版本控制
   - 使用环境变量管理敏感信息
   - 定期轮换API密钥

2. **输入验证**
   - 对所有用户输入进行验证和清理
   - 防止SQL注入和XSS攻击
   - 限制文件上传类型和大小

3. **访问控制**
   - 启用CORS保护
   - 实施速率限制
   - 使用HTTPS加密通信

4. **数据隐私**
   - 加密存储敏感数据
   - 定期备份重要数据
   - 遵守数据保护法规

## 贡献指南

1. Fork项目
2. 创建功能分支
3. 提交更改
4. 推送到分支
5. 创建Pull Request

## 许可证

MIT License

## 联系方式

如有问题或建议，请通过以下方式联系：
- 提交Issue
- 发送邮件
- 加入讨论群

---

**注意**: 本项目为开源项目，使用第三方API服务可能需要付费。请遵守各API服务商的使用条款。

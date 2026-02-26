# AI Companion - 智能陪伴助手

## 项目概述

这是一个全栈AI应用，包含：
- **后端**: FastAPI + Python，集成国产LLM API
- **前端**: React + TypeScript，现代化聊天界面
- **核心功能**: 对话记忆、语音识别、语音合成、声音克隆
- **部署**: Docker容器化，支持本地和云端部署

## 技术栈

### 后端技术栈
- **框架**: FastAPI 0.104.1 + Uvicorn
- **语言**: Python 3.8+
- **数据库**: ChromaDB (向量数据库) + Redis (缓存)
- **LLM集成**: 智谱AI、百度文心一言、阿里云通义千问
- **语音服务**: 百度语音API、阿里云语音合成
- **异步处理**: Celery + Redis
- **API文档**: 自动生成 (Swagger UI)

### 前端技术栈
- **框架**: React 18 + TypeScript
- **构建工具**: Vite 5
- **样式**: Tailwind CSS 3
- **HTTP客户端**: Axios
- **WebSocket**: Reconnecting WebSocket
- **图标**: React Icons + Lucide React

## 项目结构

```
yuyin/
├── backend/                 # FastAPI后端
│   ├── api/                # API路由
│   │   └── streaming_routes.py  # 流式API路由
│   ├── services/           # 业务逻辑服务
│   │   ├── llm_service.py      # LLM服务
│   │   ├── memory_service.py   # 记忆服务
│   │   ├── voice_service.py    # 语音服务
│   │   ├── voice_clone_service.py # 声音克隆
│   │   └── streaming_service.py   # 流式服务
│   ├── models/             # 数据模型
│   │   ├── __init__.py
│   │   └── schemas.py      # Pydantic模型
│   ├── audio_cache/        # 音频缓存目录
│   ├── chroma_db/          # 向量数据库存储
│   ├── logs/               # 日志目录
│   ├── venv/               # Python虚拟环境
│   ├── voice_samples/      # 声音样本
│   ├── config.py           # 配置管理
│   ├── main.py             # 主应用
│   ├── run.py              # 启动脚本
│   ├── requirements.txt    # Python依赖
│   ├── Dockerfile          # Docker配置
│   ├── .env.example        # 环境变量示例
│   └── .env                # 环境变量配置
├── frontend/               # React前端
│   ├── src/
│   │   ├── components/     # React组件
│   │   │   ├── ChatInterface.tsx  # 聊天界面
│   │   │   ├── Header.tsx         # 头部组件
│   │   │   └── Sidebar.tsx        # 侧边栏
│   │   ├── lib/           # 工具函数
│   │   │   └── api.ts     # API客户端
│   │   ├── types.ts       # TypeScript类型定义
│   │   ├── App.tsx        # 主应用组件
│   │   ├── index.css      # 全局样式
│   │   └── main.tsx       # 入口文件
│   ├── node_modules/      # Node.js依赖
│   ├── package.json       # Node.js依赖配置
│   ├── package-lock.json  # 依赖锁文件
│   ├── vite.config.ts     # Vite配置
│   ├── tsconfig.json      # TypeScript配置
│   ├── tsconfig.node.json # Node.js TypeScript配置
│   ├── tailwind.config.js # Tailwind配置
│   ├── postcss.config.js  # PostCSS配置
│   ├── Dockerfile         # Docker配置
│   ├── nginx.conf         # Nginx配置
│   └── index.html         # HTML入口
├── models/                 # 模型文件目录
├── voice_samples/          # 声音样本目录
├── docker-compose.yml      # Docker Compose配置
├── start.sh               # 启动脚本
├── README.md              # 项目文档
└── IFLOW.md               # iFlow上下文文档
```

## 构建和运行命令

### 开发环境启动

#### 方法1：使用启动脚本（推荐）
```bash
# 检查依赖并启动所有服务
./start.sh

# 仅启动后端
./start.sh backend

# 仅启动前端
./start.sh frontend

# 使用Docker启动
./start.sh docker

# 停止所有服务
./start.sh stop

# 查看服务状态
./start.sh status

# 设置开发环境
./start.sh setup
```

#### 方法2：手动启动
```bash
# 后端服务
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
python run.py

# 前端服务
cd frontend
npm install
npm run dev
```

#### 方法3：使用Docker Compose
```bash
# 启动所有服务
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down

# 重建并启动
docker-compose up -d --build
```

### 生产环境构建
```bash
# 后端构建
cd backend
docker build -t ai-companion-backend .

# 前端构建
cd frontend
npm run build
docker build -t ai-companion-frontend .
```

## 开发约定

### 代码风格

#### Python后端
- **格式化**: 使用Black或autopep8
- **导入顺序**: 标准库 → 第三方库 → 本地模块
- **类型提示**: 使用Python类型提示
- **错误处理**: 使用FastAPI的HTTPException
- **日志**: 使用logging模块，级别根据DEBUG配置

#### TypeScript前端
- **格式化**: 使用Prettier
- **组件**: 函数式组件 + React Hooks
- **状态管理**: 使用React状态和Context
- **API调用**: 使用Axios，错误处理统一
- **样式**: Tailwind CSS类名

### 文件命名约定
- **Python文件**: 小写字母，下划线分隔 (e.g., `llm_service.py`)
- **TypeScript文件**: 大驼峰命名 (e.g., `ChatInterface.tsx`)
- **配置文件**: 小写字母，点分隔 (e.g., `config.py`, `.env`)
- **测试文件**: `test_`前缀或`.test.ts`后缀

### API设计规范
- **RESTful**: 使用HTTP方法语义化
- **版本**: API路径包含版本 (e.g., `/api/v1/conversation`)
- **响应格式**: JSON格式，包含状态码和消息
- **错误处理**: 统一错误响应格式
- **文档**: 使用FastAPI自动生成Swagger文档

## 配置管理

### 环境变量配置 (backend/.env)
```env
# LLM API配置
ZHIPU_API_KEY=your_zhipu_api_key
BAIDU_API_KEY=your_baidu_api_key
BAIDU_SECRET_KEY=your_baidu_secret_key
ALIYUN_ACCESS_KEY_ID=your_aliyun_access_key_id
ALIYUN_ACCESS_KEY_SECRET=your_aliyun_access_key_secret

# 语音API配置
BAIDU_SPEECH_API_KEY=your_baidu_speech_api_key
BAIDU_SPEECH_SECRET_KEY=your_baidu_speech_secret_key
ALIYUN_TTS_APP_KEY=your_aliyun_tts_app_key

# 数据库配置
REDIS_URL=redis://localhost:6379/0
CHROMA_PERSIST_DIRECTORY=./chroma_db

# 应用配置
DEBUG=true
PORT=8000
CORS_ORIGINS=http://localhost:3000,http://localhost:5173

# 声音克隆配置
VOICE_CLONE_ENABLED=false
DEFAULT_VOICE_MODEL=aliyun_standard

# 模型配置
EMBEDDING_MODEL=paraphrase-multilingual-MiniLM-L12-v2
MAX_CONVERSATION_HISTORY=20
VECTOR_SEARCH_TOP_K=5
```

### 前端代理配置 (frontend/vite.config.ts)
```typescript
server: {
  proxy: {
    '/api': {
      target: 'http://localhost:8000',
      changeOrigin: true,
    },
    '/audio': {
      target: 'http://localhost:8000',
      changeOrigin: true,
    },
    '/ws': {
      target: 'ws://localhost:8000',
      ws: true,
    }
  }
}
```

## API端点

### 主要API端点

#### 对话API
- `POST /api/conversation` - 发送消息并获取回复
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
- `GET /api/statistics` - 系统统计信息
- `GET /docs` - API文档 (Swagger UI)
- `GET /redoc` - API文档 (ReDoc)

### WebSocket消息格式
```json
{
  "type": "message",
  "content": "用户消息",
  "conversation_id": "uuid",
  "stream": true
}
```

## 依赖管理

### Python依赖 (backend/requirements.txt)
```txt
fastapi==0.104.1
uvicorn[standard]==0.24.0
pydantic==2.5.0
pydantic-settings==2.1.0
python-dotenv==1.0.0
chromadb==0.4.22
sentence-transformers==2.7.0
openai==1.3.0
websockets==12.0
aiofiles==23.2.1
pydub==0.25.1
numpy==1.24.3
pandas==2.1.4
requests==2.31.0
httpx==0.25.1
redis==5.0.1
celery==5.3.4
python-multipart==0.0.6
```

### Node.js依赖 (frontend/package.json)
```json
{
  "react": "^18.2.0",
  "react-dom": "^18.2.0",
  "axios": "^1.6.2",
  "react-icons": "^4.12.0",
  "react-markdown": "^9.0.1",
  "remark-gfm": "^4.0.0",
  "reconnecting-websocket": "^4.4.0",
  "lucide-react": "^0.309.0",
  "date-fns": "^3.0.6",
  "clsx": "^2.0.0",
  "tailwind-merge": "^2.2.0"
}
```

## 测试

### 后端测试
```bash
cd backend
# 安装测试依赖
pip install pytest pytest-asyncio pytest-cov

# 运行测试
python -m pytest tests/ -v

# 运行测试并生成覆盖率报告
python -m pytest tests/ --cov=services --cov-report=html
```

### 前端测试
```bash
cd frontend
# 运行测试
npm test

# 运行测试并监听变化
npm test -- --watch

# 运行测试并生成覆盖率报告
npm test -- --coverage
```

## 部署

### Docker部署
```bash
# 构建镜像
docker-compose build

# 启动服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f backend
docker-compose logs -f frontend

# 停止服务
docker-compose down

# 清理所有资源
docker-compose down -v
```

### 生产环境配置
创建 `docker-compose.prod.yml`:
```yaml
version: '3.8'

services:
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    environment:
      - DEBUG=false
      - REDIS_URL=redis://redis:6379/0
      # 配置生产环境API密钥
    volumes:
      - audio_cache:/app/audio_cache
      - chroma_db:/app/chroma_db
    restart: always

  frontend:
    build: 
      context: ./frontend
      dockerfile: Dockerfile.prod
    ports:
      - "80:80"
    restart: always

  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data
    restart: always

volumes:
  audio_cache:
  chroma_db:
  redis_data:
```

## 故障排除

### 常见问题

1. **后端启动失败**
   ```bash
   # 检查Python版本
   python --version
   
   # 检查虚拟环境
   source venv/bin/activate
   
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

## 开发工作流

### 添加新功能
1. **后端开发**
   ```bash
   # 1. 在 services/ 目录下创建新的服务类
   # 2. 在 api/ 目录下添加路由
   # 3. 在 models/schemas.py 中定义数据模型
   # 4. 更新 requirements.txt 添加依赖
   # 5. 编写测试
   ```

2. **前端开发**
   ```bash
   # 1. 在 src/components/ 下创建React组件
   # 2. 在 src/lib/api.ts 中添加API调用
   # 3. 在 src/types.ts 中定义TypeScript类型
   # 4. 更新 package.json 添加依赖
   # 5. 编写测试
   ```

### 代码审查要点
- 遵循项目代码风格
- 添加适当的错误处理
- 编写单元测试
- 更新相关文档
- 检查API兼容性

## 性能优化建议

### 后端优化
1. 启用Redis缓存频繁查询
2. 使用连接池管理数据库连接
3. 启用Gzip压缩响应
4. 配置合理的超时设置
5. 使用异步处理耗时操作

### 前端优化
1. 启用代码分割（Code Splitting）
2. 使用CDN加载静态资源
3. 启用浏览器缓存
4. 优化图片和音频资源
5. 使用虚拟列表处理长列表

### 数据库优化
1. 定期清理旧的内存数据
2. 创建合适的索引
3. 使用批量操作减少IO
4. 配置合理的分页大小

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

## 监控和维护

### 健康检查
```bash
# 检查后端健康状态
curl http://localhost:8000/health

# 检查系统统计
curl http://localhost:8000/api/statistics
```

### 日志监控
```bash
# 实时查看后端日志
tail -f backend/logs/app.log

# 查看Docker容器日志
docker-compose logs -f

# 查看系统资源使用
docker stats
```

### 备份和恢复
```bash
# 备份向量数据库
cp -r backend/chroma_db/ chroma_db_backup/

# 备份音频缓存
cp -r backend/audio_cache/ audio_cache_backup/

# 恢复数据
cp -r chroma_db_backup/ backend/chroma_db/
cp -r audio_cache_backup/ backend/audio_cache/
```

---

**最后更新**: 2025-12-10  
**维护者**: iFlow CLI  
**项目状态**: 活跃开发中  

*注意: 本项目为开源项目，使用第三方API服务可能需要付费。请遵守各API服务商的使用条款。*
# AI Companion 前端

基于React的AI陪伴助手前端界面，支持语音对话、记忆功能和情感陪伴。

## 功能特性

- 🎯 **智能对话**：集成国产LLM API（智谱AI、百度文心一言等）
- 🎤 **语音交互**：支持语音输入和语音回复
- 🧠 **记忆功能**：对话历史存储和检索
- 🎨 **现代UI**：响应式设计，美观的聊天界面
- 🔊 **音频播放**：支持TTS语音播放
- 🔄 **实时通信**：WebSocket支持流式响应

## 技术栈

- **框架**: React 18 + TypeScript
- **构建工具**: Vite
- **样式**: Tailwind CSS
- **HTTP客户端**: Axios
- **WebSocket**: 原生WebSocket API
- **Markdown渲染**: React Markdown
- **图标**: Lucide React

## 快速开始

### 1. 安装依赖

```bash
cd frontend
npm install
```

### 2. 配置环境

复制后端`.env.example`文件并配置API密钥：

```bash
cp ../backend/.env.example ../backend/.env
# 编辑.env文件，配置你的API密钥
```

### 3. 启动后端服务

```bash
cd ../backend
python run.py
```

### 4. 启动前端开发服务器

```bash
cd ../frontend
npm run dev
```

前端将在 http://localhost:3000 启动，并自动代理到后端API。

## 项目结构

```
frontend/
├── src/
│   ├── components/     # React组件
│   │   ├── ChatInterface.tsx  # 聊天界面
│   │   ├── Sidebar.tsx        # 侧边栏
│   │   ├── Header.tsx         # 顶部导航
│   │   └── ...
│   ├── lib/           # 工具函数
│   │   └── api.ts     # API客户端
│   ├── types.ts       # TypeScript类型定义
│   ├── App.tsx        # 主应用组件
│   └── main.tsx       # 应用入口
├── public/            # 静态资源
├── index.html         # HTML模板
└── package.json       # 依赖配置
```

## API集成

前端通过以下方式与后端通信：

### REST API
- `POST /api/conversation` - 发送消息
- `POST /api/tts` - 文本转语音
- `POST /api/stt` - 语音转文本
- `GET /api/memories/:id` - 获取对话记忆
- `DELETE /api/memories/:id` - 清除对话记忆

### WebSocket
- `ws://localhost:8000/ws/conversation` - 实时对话

## 功能说明

### 1. 语音输入
- 点击麦克风按钮开始录音
- 再次点击停止录音并发送
- 需要浏览器麦克风权限

### 2. 语音回复
- AI回复可转换为语音播放
- 点击"播放语音"按钮收听
- 支持调整语速和音调

### 3. 记忆功能
- 侧边栏显示对话历史
- AI会记住重要信息
- 支持清空对话记忆

### 4. 实时对话
- 支持流式响应（打字机效果）
- WebSocket保持连接
- 断线自动重连

## 配置选项

### 环境变量
在`vite.config.ts`中配置代理：

```typescript
server: {
  proxy: {
    '/api': {
      target: 'http://localhost:8000', // 后端地址
      changeOrigin: true,
    }
  }
}
```

### API配置
在`src/lib/api.ts`中配置API基础URL：

```typescript
const API_BASE_URL = '/api' // 开发环境使用代理
// 生产环境：const API_BASE_URL = 'https://your-api-domain.com'
```

## 开发指南

### 添加新组件
1. 在`src/components/`中创建组件文件
2. 导出TypeScript接口
3. 使用Tailwind CSS进行样式设计
4. 在需要的地方导入使用

### 添加新API
1. 在`src/lib/api.ts`中添加API函数
2. 在`src/types.ts`中添加类型定义
3. 在组件中调用API函数

### 样式定制
- 使用Tailwind CSS工具类
- 在`src/index.css`中添加自定义样式
- 在`tailwind.config.js`中扩展主题

## 部署

### 构建生产版本
```bash
npm run build
```

### 预览构建结果
```bash
npm run preview
```

### 部署到服务器
1. 构建前端：`npm run build`
2. 将`dist`目录上传到Web服务器
3. 配置Nginx/Apache代理到后端API

## 故障排除

### 常见问题

1. **后端连接失败**
   - 检查后端服务是否运行：`http://localhost:8000/health`
   - 检查代理配置是否正确

2. **麦克风权限问题**
   - 确保浏览器有麦克风访问权限
   - 检查网站是否在HTTPS环境下（某些浏览器要求）

3. **音频播放失败**
   - 检查音频文件路径
   - 确保浏览器支持音频格式

4. **WebSocket连接失败**
   - 检查后端WebSocket服务是否运行
   - 检查防火墙设置

### 调试工具
- 浏览器开发者工具（Console、Network）
- React Developer Tools
- Redux DevTools（如果使用）

## 许可证

MIT License
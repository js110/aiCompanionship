# Noiz.ai 语音克隆使用指南

## 概述

Noiz.ai 是一个先进的语音克隆平台，可以：
- 使用 **3-10秒** 的音频样本克隆任何人的声音
- 生成高质量、富有情感的克隆语音
- 支持跨语言语音克隆（用您的声音说任何语言）
- 提供免费语音克隆服务

## 配置步骤

### 1. 获取Noiz.ai API密钥

1. 访问 [https://noiz.ai](https://noiz.ai)
2. 注册账户并登录
3. 在开发者控制台获取API密钥
4. 更新 `.env` 文件：

```env
# Noiz.ai语音API配置
NOIZ_API_KEY=your_real_noiz_api_key_here
```

### 2. 安装依赖

确保已安装必要的Python包：

```bash
pip install httpx pydub librosa
```

## API接口

### 创建语音克隆

**端点**: `POST /api/voice-clone`

**请求体**:
```json
{
  "audio_data": "base64编码的音频数据",
  "voice_name": "我的克隆声音",
  "description": "这是我的声音克隆"
}
```

**响应**:
```json
{
  "voice_id": "noiz_clone_abc123",
  "name": "我的克隆声音",
  "description": "这是我的声音克隆",
  "created_at": "2025-12-10 14:30:00",
  "status": "active",
  "provider": "Noiz.ai"
}
```

### 列出所有克隆声音

**端点**: `GET /api/voice-clone`

**响应**:
```json
{
  "voices": [
    {
      "voice_id": "noiz_clone_abc123",
      "name": "我的克隆声音",
      "description": "这是我的声音克隆",
      "created_at": "2025-12-10 14:30:00",
      "status": "active",
      "provider": "Noiz.ai"
    }
  ]
}
```

### 使用克隆声音进行TTS

**端点**: `POST /api/tts`

**请求体**:
```json
{
  "text": "你好，这是使用我的克隆声音说的话。",
  "voice_id": "noiz_clone_abc123",
  "speed": 1.0,
  "pitch": 1.0
}
```

### 分析音频是否适合克隆

**端点**: `POST /api/voice-clone/{voice_id}/analyze`

**请求**: 上传音频文件

**响应**:
```json
{
  "duration": 8.5,
  "sample_rate": 16000,
  "recommended": true,
  "quality": "good",
  "suggestions": ["音频质量良好，适合克隆"]
}
```

## 使用示例

### Python客户端示例

```python
import requests
import base64

# 1. 创建语音克隆
with open("my_voice_sample.wav", "rb") as f:
    audio_data = base64.b64encode(f.read()).decode("utf-8")

response = requests.post(
    "http://localhost:8000/api/voice-clone",
    json={
        "audio_data": audio_data,
        "voice_name": "我的声音",
        "description": "个人声音克隆"
    }
)

voice_id = response.json()["voice_id"]
print(f"创建的语音克隆ID: {voice_id}")

# 2. 使用克隆声音进行TTS
tts_response = requests.post(
    "http://localhost:8000/api/tts",
    json={
        "text": "你好，这是我的克隆声音。",
        "voice_id": voice_id
    }
)

print(f"生成的音频URL: {tts_response.json()['audio_url']}")
```

### cURL示例

```bash
# 创建语音克隆
curl -X POST http://localhost:8000/api/voice-clone \
  -H "Content-Type: application/json" \
  -d '{
    "audio_data": "'$(base64 -i my_voice.wav)'",
    "voice_name": "我的声音",
    "description": "测试声音克隆"
  }'

# 使用克隆声音
curl -X POST http://localhost:8000/api/tts \
  -H "Content-Type: application/json" \
  -d '{
    "text": "你好，世界！",
    "voice_id": "noiz_clone_abc123"
  }'
```

## 音频要求

### 最佳实践
- **时长**: 3-10秒清晰录音
- **格式**: WAV、MP3、M4A
- **采样率**: 16kHz或更高
- **声道**: 单声道（推荐）
- **质量**: 无背景噪音，清晰发音

### 避免的问题
- 背景噪音过大
- 音频太短（<3秒）
- 多人说话
- 音乐或特效音

## 集成到现有系统

### 1. 修改VoiceRequest
现在`VoiceRequest`支持`voice_id`参数：

```python
from models.schemas import VoiceRequest

request = VoiceRequest(
    text="要合成的文本",
    voice_id="noiz_clone_abc123",  # 使用Noiz.ai克隆声音
    speed=1.0,
    pitch=1.0
)
```

### 2. 服务优先级
系统会自动检测并优先使用Noiz.ai克隆声音：
1. 如果提供了有效的`voice_id`，使用Noiz.ai克隆声音
2. 否则使用配置的语音服务（Noiz.ai → 百度 → 阿里云 → 本地模拟）

## 错误处理

### 常见错误
- `401 Unauthorized`: Noiz.ai API密钥无效
- `404 Not Found`: 语音克隆不存在
- `500 Internal Server Error`: Noiz.ai服务异常

### 降级策略
当Noiz.ai服务不可用时，系统会自动降级：
1. 尝试百度语音服务
2. 尝试阿里云语音服务
3. 使用本地模拟TTS

## 测试

### 运行测试
```bash
cd backend
python3 test_noiz_voice_clone.py
```

### 验证步骤
1. 配置Noiz.ai API密钥
2. 准备测试音频文件
3. 运行完整测试流程
4. 验证克隆声音合成功能

## 注意事项

### 隐私和安全
- Noiz.ai会处理您上传的音频数据
- 建议不要上传敏感或私人对话
- 定期清理不需要的语音克隆

### 性能考虑
- 语音克隆创建需要几秒钟
- 合成速度取决于Noiz.ai服务状态
- 建议缓存常用的克隆声音

### 成本
- Noiz.ai提供免费额度
- 超出免费额度可能需要付费
- 查看Noiz.ai定价页面了解详情

## 故障排除

### 问题：API密钥无效
**解决方案**：
1. 确认Noiz.ai账户有效
2. 检查API密钥是否正确复制
3. 确保没有多余的空格或换行

### 问题：音频无法克隆
**解决方案**：
1. 使用`/api/voice-clone/analyze`端点分析音频
2. 确保音频符合要求
3. 尝试不同的音频样本

### 问题：合成声音质量差
**解决方案**：
1. 提供更高质量的音频样本
2. 确保录音环境安静
3. 使用清晰的发音

## 支持

- Noiz.ai官方文档: [https://noiz.ai/docs](https://noiz.ai/docs)
- 项目GitHub仓库: [你的项目地址]
- 问题反馈: 创建GitHub Issue

---

**最后更新**: 2025-12-10  
**版本**: 1.0.0  
**状态**: 已集成，等待Noiz.ai API密钥配置
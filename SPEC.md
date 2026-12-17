> 这是历史开发规划，当前功能、安装与数据处理方式见 [README](README.md)。

# AI Companion v3.0 开发计划

## Problem Statement

当前AI Companion项目（v2.0）存在以下核心问题：

1. **人格系统是纯UI演示**：`ReplyStyle.tsx`和`MemorySettings.tsx`的设置不调用任何后端API，用户修改的设置不会影响AI行为
2. **LiveKit Agent是半成品**：`livekit_agent.py`中的STT处理是占位符，音频帧未被转录，整个STT→LLM→TTS管道未接通
3. **TTS延迟高**：`streaming_service.py`的`stream_voice_synthesis`返回占位符，无流式TTS，无首包延迟优化
4. **缺少音色克隆能力**：当前仅支持Noiz.ai云端克隆，无本地高质量音色克隆方案
5. **交互模式单一**：仅支持半双工语音对话（用户说完→AI回复），不支持全双工实时对话
6. **无多模态能力**：仅支持文本和语音，不支持视频交互

用户希望达到类似[talk-to-fengge](https://github.com/YeJe-cpu/talk-to-fengge)项目的效果：实时语音对话+音色克隆+人格注入，工程延迟<1秒。

## Solution

构建AI Companion v3.0，实现完整的实时语音对话系统，包含：

### 短期（1-2周）- 人格系统 + TTS优化 + 前端交互
- 实现后端人格Skill系统，支持动态配置AI性格
- 实现流式TTS，边生成边播放，降低首包延迟
- 改进前端交互，支持连续对话模式

### 中期（1-2月）- 实时语音 + 音色克隆
- 完成LiveKit Agent集成，实现STT→LLM→TTS完整管道
- 集成VoxCPM本地音色克隆（需GPU）
- 实现全双工语音对话

### 长期（3-6月）- 多模态 + 边缘计算
- 完整人格蒸馏系统（基于女娲Skill方法论）
- 多模态交互（视频+语音）
- 边缘计算优化（本地LLM/TTS部署）

## User Stories

### 人格Skill系统

1. As a user, I want to configure AI's personality through a settings page, so that the AI responds in a style I prefer
2. As a user, I want to choose from preset personalities (professional, friendly, energetic, calm), so that I can quickly set the AI's tone
3. As a user, I want to adjust personality dimensions (tone, creativity, formality, humor, empathy), so that I can fine-tune the AI's behavior
4. As a user, I want to input custom instructions, so that I can define specific response patterns
5. As a user, I want my personality settings to persist across sessions, so that the AI remembers my preferences
6. As a user, I want to see the AI's personality reflected in real-time responses, so that I can verify the settings work
7. As a user, I want to create custom personality profiles, so that I can switch between different AI personas
8. As a user, I want to import personality skills from community, so that I can use pre-built personas
9. As a user, I want to export my custom personalities, so that I can share them with others
10. As a user, I want to see personality skill metadata (author, version, description), so that I can evaluate before using

### TTS延迟优化

11. As a user, I want to hear AI responses immediately after they are generated, so that the conversation feels natural
12. As a user, I want TTS to start playing before the full response is complete, so that I don't wait for long responses
13. As a user, I want to see a "generating..." indicator while TTS is processing, so that I know the system is working
14. As a user, I want to interrupt the AI mid-response, so that I can correct or redirect the conversation
15. As a user, I want the AI to remember where it was interrupted, so that it can continue naturally
16. As a user, I want to configure TTS speed and pitch, so that I can adjust the voice to my preference
17. As a user, I want to preview different TTS voices before selecting one, so that I can choose the best voice
18. As a user, I want TTS to work offline with local models, so that I can use the app without internet
19. As a user, I want to see TTS latency metrics, so that I can monitor performance
20. As a user, I want TTS to handle multiple languages, so that I can use the app in different languages

### 前端交互改进

21. As a user, I want to have continuous conversations without clicking "send" each time, so that the flow is more natural
22. As a user, I want to see real-time transcription of my speech, so that I can verify what the AI heard
23. As a user, I want to see the AI's thinking process in real-time, so that I understand what it's doing
24. As a user, I want to switch between text and voice modes seamlessly, so that I can use whichever is convenient
25. As a user, I want to see conversation history with timestamps, so that I can review past discussions
26. As a user, I want to search through conversation history, so that I can find specific information
27. As a user, I want to export conversation history, so that I can keep records
28. As a user, I want to see voice waveforms during recording, so that I know the microphone is working
29. As a user, I want to see connection status indicators, so that I know if the system is online
30. As a user, I want to see audio quality indicators, so that I know if the connection is good

### LiveKit实时语音

31. As a user, I want to have real-time voice conversations with AI, so that it feels like talking to a person
32. As a user, I want the AI to respond within 1 second, so that the conversation flows naturally
33. As a user, I want to interrupt the AI mid-sentence, so that I can correct it immediately
34. As a user, I want the AI to handle background noise gracefully, so that I can use it in different environments
35. As a user, I want to see who is speaking (me or AI), so that I know the conversation state
36. As a user, I want to have multiple concurrent voice sessions, so that I can use the app on multiple devices
37. As a user, I want to see voice quality metrics (latency, bitrate), so that I can monitor performance
38. As a user, I want to configure audio settings (sample rate, codec), so that I can optimize for my network
39. As a user, I want to have voice conversations in noisy environments, so that I can use it anywhere
40. As a user, I want to see connection stability indicators, so that I know if the connection is reliable

### VoxCPM音色克隆

41. As a user, I want to clone any person's voice with 15-45 seconds of audio, so that I can have conversations with custom voices
42. As a user, I want to see the quality of the cloned voice before using it, so that I can verify the result
43. As a user, I want to adjust cloned voice parameters (speed, pitch, emotion), so that I can fine-tune the result
44. As a user, I want to save multiple cloned voices, so that I can switch between them
45. As a user, I want to share cloned voices with others, so that they can use the same voice
46. As a user, I want to see the training progress of voice cloning, so that I know how long it will take
47. As a user, I want to use cloned voices in real-time conversations, so that the experience is immersive
48. As a user, I want to see voice cloning quality metrics (similarity score), so that I can evaluate the result
49. As a user, I want to delete cloned voices I no longer need, so that I can manage storage
50. As a user, I want to see voice cloning history, so that I can track my clones

### 全双工语音对话

51. As a user, I want to have natural conversations where both parties can speak simultaneously, so that it feels like a real conversation
52. As a user, I want the AI to detect when I'm about to speak, so that it can pause and listen
53. As a user, I want the AI to handle overlapping speech gracefully, so that the conversation doesn't break
54. As a user, I want to see turn-taking indicators, so that I know who should speak next
55. As a user, I want to have conversations with minimal latency, so that the flow is natural
56. As a user, I want the AI to handle interruptions gracefully, so that I can correct it immediately
57. As a user, I want to see conversation state indicators (listening, thinking, speaking), so that I know what's happening
58. As a user, I want to have conversations in different acoustic environments, so that I can use it anywhere
59. As a user, I want to see audio quality metrics during conversations, so that I can monitor performance
60. As a user, I want to have conversations with multiple participants, so that I can use it in group settings

### 人格蒸馏系统

61. As a user, I want to create custom personas from text descriptions, so that I can define AI personalities
62. As a user, I want to train personas from conversation examples, so that I can learn from real interactions
63. As a user, I want to see the training progress of persona distillation, so that I know how long it will take
64. As a user, I want to evaluate persona quality before using it, so that I can verify the result
65. As a user, I want to share personas with the community, so that others can use them
66. As a user, I want to import personas from community, so that I can use pre-built personas
67. As a user, I want to see persona metadata (author, version, description), so that I can evaluate before using
68. As a user, I want to see persona performance metrics (response quality, consistency), so that I can monitor quality
69. As a user, I want to fine-tune personas based on feedback, so that I can improve them over time
70. As a user, I want to see persona evolution history, so that I can track changes

### 多模态交互

71. As a user, I want to have video conversations with AI, so that I can see facial expressions
72. As a user, I want to share my screen with AI, so that it can help me with tasks
73. As a user, I want to share images with AI, so that it can understand visual context
74. As a user, I want to share documents with AI, so that it can help me analyze them
75. As a user, I want to see AI's visual responses (charts, diagrams), so that I can understand complex information
76. As a user, I want to have multi-modal conversations, so that I can use different media types
77. As a user, I want to see conversation history with media attachments, so that I can review past discussions
78. As a user, I want to search through media in conversations, so that I can find specific content
79. As a user, I want to export conversations with media, so that I can keep records
80. As a user, I want to see media quality indicators, so that I know if the connection is good

### 边缘计算优化

81. As a user, I want to use the app offline with local models, so that I can use it without internet
82. As a user, I want to see which models are running locally vs. cloud, so that I know the source
83. As a user, I want to configure which tasks run locally vs. cloud, so that I can optimize for my hardware
84. As a user, I want to see performance metrics for local vs. cloud, so that I can make informed decisions
85. As a user, I want to see storage usage for local models, so that I can manage space
86. As a user, I want to see compute usage for local models, so that I can monitor performance
87. As a user, I want to see network usage for cloud models, so that I can monitor bandwidth
88. As a user, I want to see battery usage for local models, so that I can optimize for mobile
89. As a user, I want to see temperature/thermal metrics for local models, so that I can monitor hardware
90. As a user, I want to see model loading times, so that I can optimize startup

## Implementation Decisions

### 1. 人格Skill系统架构

**模块设计**:
- `PersonaSkill`: 人格技能数据模型，包含name、description、version、system_prompt、style_parameters等字段
- `PersonaManager`: 人格管理器，负责加载、保存、切换人格
- `PersonaDistiller`: 人格蒸馏器，从文本/对话中提取人格特征

**数据模型**:
```python
class PersonaSkill(BaseModel):
    id: str
    name: str
    description: str
    version: str
    author: str
    system_prompt: str
    style_parameters: Dict[str, float]  # tone, creativity, formality, humor, empathy
    custom_instructions: str
    created_at: datetime
    updated_at: datetime
    tags: List[str]
    is_builtin: bool = False
```

**接口设计**:
- `POST /api/persona` - 创建人格技能
- `GET /api/persona` - 列出人格技能
- `GET /api/persona/{id}` - 获取人格技能详情
- `PUT /api/persona/{id}` - 更新人格技能
- `DELETE /api/persona/{id}` - 删除人格技能
- `POST /api/persona/{id}/activate` - 激活人格技能
- `POST /api/persona/distill` - 从文本/对话蒸馏人格

**集成点**:
- `StreamingService._build_messages()` - 从PersonaManager获取当前人格的system_prompt
- `main.py`的`/api/conversation` - 从PersonaManager获取当前人格
- 前端`ReplyStyle.tsx` - 调用后端API保存设置

### 2. TTS流式合成架构

**模块设计**:
- `StreamingTTSService`: 流式TTS服务，支持边生成边播放
- `AudioChunk`: 音频块数据模型，包含chunk_data、is_final、metadata等字段
- `TTSChunkGenerator`: TTS块生成器，将文本分割成适合流式处理的块

**接口设计**:
- `POST /stream/tts` - 流式TTS，返回SSE流
- `WebSocket /ws/tts` - WebSocket流式TTS，支持双向通信

**流式协议**:
```json
{
  "type": "audio_chunk",
  "chunk_id": "uuid",
  "audio_data": "base64_encoded_audio",
  "is_final": false,
  "metadata": {
    "sample_rate": 16000,
    "channels": 1,
    "format": "wav"
  }
}
```

**优化策略**:
- 文本分块：将长文本按句子/段落分块，边生成边播放
- 预生成：预测用户可能的回复，提前生成TTS缓存
- 并行处理：LLM生成和TTS合成并行执行
- 缓存策略：基于文本哈希的TTS缓存，避免重复生成

### 3. LiveKit Agent集成

**模块设计**:
- `VoicePipelineAgent`: 语音管道Agent，处理STT→LLM→TTS完整流程
- `STTProcessor`: 语音识别处理器，将音频帧转录为文本
- `LLMProcessor`: 语言模型处理器，生成回复文本
- `TTSProcessor`: 语音合成处理器，将文本转为语音

**集成点**:
- `livekit_agent.py` - 重写`_entrypoint()`，使用`VoicePipelineAgent`
- `mimo_voice_service.py` - 提供STT/TTS能力
- `llm_service.py` - 提供LLM能力
- `persona_manager.py` - 提供人格能力

**流程**:
1. 用户通过LiveKit发送音频帧
2. STTProcessor将音频帧转录为文本
3. LLMProcessor根据文本生成回复（注入人格）
4. TTSProcessor将回复转为语音
5. 通过LiveKit发送语音给用户

### 4. VoxCPM音色克隆集成

**模块设计**:
- `VoxCPMService`: VoxCPM服务，提供音色克隆能力
- `VoiceCloneManager`: 音色克隆管理器，管理克隆的音色
- `VoiceCloneTrainer`: 音色克隆训练器，训练新的音色模型

**接口设计**:
- `POST /api/voice-clone/voxcpm` - 使用VoxCPM创建音色克隆
- `GET /api/voice-clone/voxcpm` - 列出VoxCPM克隆的音色
- `POST /api/voice-clone/voxcpm/{id}/synthesize` - 使用VoxCPM克隆音色合成语音
- `POST /api/voice-clone/voxcpm/{id}/train` - 训练VoxCPM音色模型

**依赖**:
- GPU环境（NVIDIA CUDA）
- VoxCPM模型文件
- 15-45秒的参考音频

### 5. 全双工语音对话架构

**模块设计**:
- `FullDuplexVoiceAgent`: 全双工语音Agent，支持同时收发
- `VoiceActivityDetector`: 语音活动检测器，检测用户何时说话
- `TurnManager`: 轮次管理器，管理对话轮次
- `InterruptHandler`: 中断处理器，处理用户中断

**流程**:
1. 用户开始说话（VAD检测）
2. AI暂停当前回复
3. 用户说完（VAD检测）
4. AI处理用户输入（STT→LLM）
5. AI开始回复（TTS）
6. 用户可以随时中断

**优化策略**:
- 低延迟STT：使用流式STT，边识别边处理
- 低延迟LLM：使用小模型或量化模型
- 低延迟TTS：使用流式TTS，边生成边播放
- 智能打断：基于VAD的智能打断检测

### 6. 人格蒸馏系统架构

**模块设计**:
- `PersonaDistiller`: 人格蒸馏器，从文本/对话中提取人格特征
- `PersonaEvaluator`: 人格评估器，评估蒸馏结果质量
- `PersonaOptimizer`: 人格优化器，基于反馈优化人格参数

**蒸馏流程**:
1. 输入：文本描述/对话示例
2. 特征提取：提取语言风格、情感倾向、知识领域等特征
3. 参数生成：生成style_parameters（tone、creativity、formality、humor、empathy）
4. 系统提示词生成：根据特征生成system_prompt
5. 质量评估：评估蒸馏结果的质量
6. 优化：基于评估结果优化参数

**评估指标**:
- 一致性：人格特征在不同回复中的一致性
- 自然度：回复是否自然流畅
- 独特性：人格是否具有独特性
- 稳定性：人格是否稳定可靠

### 7. 多模态交互架构

**模块设计**:
- `MultimodalProcessor`: 多模态处理器，处理文本、图像、视频、音频
- `VideoProcessor`: 视频处理器，处理视频输入/输出
- `ImageProcessor`: 图像处理器，处理图像输入/输出
- `DocumentProcessor`: 文档处理器，处理文档输入

**接口设计**:
- `POST /api/multimodal/text` - 文本交互
- `POST /api/multimodal/image` - 图像交互
- `POST /api/multimodal/video` - 视频交互
- `POST /api/multimodal/document` - 文档交互
- `WebSocket /ws/multimodal` - 多模态WebSocket

**技术栈**:
- 图像处理：OpenCV、PIL
- 视频处理：FFmpeg、OpenCV
- 文档处理：PyPDF2、python-docx
- 多模态LLM：GPT-4V、Claude 3

### 8. 边缘计算优化架构

**模块设计**:
- `EdgeComputeManager`: 边缘计算管理器，管理本地/云端任务分配
- `LocalModelManager`: 本地模型管理器，管理本地模型的加载/卸载
- `ModelOptimizer`: 模型优化器，优化模型性能
- `ResourceMonitor`: 资源监控器，监控硬件资源使用

**优化策略**:
- 模型量化：INT8/INT4量化减少内存占用
- 模型剪枝：移除冗余参数
- 知识蒸馏：使用大模型训练小模型
- 批处理：合并多个请求批量处理
- 缓存：缓存模型输出减少重复计算

**资源监控**:
- CPU/GPU使用率
- 内存使用量
- 磁盘使用量
- 网络带宽
- 电池电量
- 温度

## Testing Decisions

### 测试策略

1. **单元测试**：测试单个模块的功能
   - PersonaManager：测试人格的创建、保存、加载、切换
   - StreamingTTSService：测试流式TTS的生成、播放、中断
   - VoicePipelineAgent：测试STT→LLM→TTS管道

2. **集成测试**：测试模块间的交互
   - 人格系统与LLM的集成：测试人格注入是否生效
   - LiveKit与TTS的集成：测试实时语音对话
   - 前端与后端的集成：测试设置保存/加载

3. **端到端测试**：测试完整用户流程
   - 用户配置人格→AI回复→验证风格
   - 用户开始语音对话→AI响应→验证延迟
   - 用户克隆音色→使用音色→验证效果

4. **性能测试**：测试系统性能
   - TTS延迟测试：测量首包延迟、总延迟
   - 并发测试：测试多用户同时使用
   - 资源使用测试：测试CPU/内存/网络使用

5. **负载测试**：测试系统负载能力
   - 长时间运行测试：测试系统稳定性
   - 大流量测试：测试系统吞吐量
   - 故障恢复测试：测试系统容错能力

### 测试覆盖目标

- 单元测试覆盖率 > 80%
- 集成测试覆盖率 > 60%
- 端到端测试覆盖率 > 40%
- 性能测试通过率 > 95%

### 测试工具

- 单元测试：pytest
- 集成测试：pytest + httpx
- 端到端测试：Playwright (前端) + pytest (后端)
- 性能测试：locust
- 负载测试：k6

## Out of Scope

1. **用户认证系统**：本spec不包含用户登录/注册/权限管理
2. **支付系统**：本spec不包含付费功能
3. **移动端开发**：本spec仅包含Web端
4. **第三方集成**：本spec不包含微信/钉钉等第三方平台集成
5. **数据迁移**：本spec不包含从v2.0到v3.0的数据迁移
6. **国际化**：本spec仅支持中文
7. **无障碍访问**：本spec不包含WCAG合规性
8. **法律合规**：本spec不包含GDPR/CCPA等法律合规性

## Further Notes

### 开发时间线

**第1-2周：人格系统 + TTS优化**
- 实现PersonaSkill数据模型
- 实现PersonaManager
- 实现流式TTS
- 更新前端ReplyStyle组件

**第3-4周：LiveKit Agent集成**
- 重写livekit_agent.py
- 集成STT/LLM/TTS
- 实现全双工语音对话

**第5-8周：VoxCPM音色克隆**
- 集成VoxCPM服务
- 实现音色克隆训练
- 实现音色克隆管理

**第9-12周：人格蒸馏系统**
- 实现PersonaDistiller
- 实现PersonaEvaluator
- 实现PersonaOptimizer

**第13-16周：多模态交互**
- 实现MultimodalProcessor
- 集成图像/视频/文档处理
- 实现多模态WebSocket

**第17-20周：边缘计算优化**
- 实现EdgeComputeManager
- 集成本地模型
- 实现资源监控

### 技术风险

1. **VoxCPM GPU依赖**：VoxCPM需要GPU环境，可能在某些部署环境中不可用
2. **LiveKit延迟**：LiveKit的延迟可能受网络环境影响
3. **模型质量**：本地模型的质量可能不如云端模型
4. **资源限制**：边缘计算可能受设备资源限制

### 缓解措施

1. **VoxCPM GPU依赖**：提供云端VoxCPM服务作为备选
2. **LiveKit延迟**：优化网络配置，提供多个LiveKit服务器节点
3. **模型质量**：提供云端/本地切换，让用户选择
4. **资源限制**：提供资源监控和自动降级机制

### 成功指标

1. **延迟**：实时语音对话延迟 < 1秒
2. **准确率**：语音识别准确率 > 95%
3. **满意度**：用户满意度 > 4.0/5.0
4. **稳定性**：系统可用性 > 99.9%
5. **性能**：TTS首包延迟 < 500ms

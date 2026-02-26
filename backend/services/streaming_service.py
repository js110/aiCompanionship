import asyncio
import json
import logging
from typing import AsyncGenerator, Dict, Any, List
from models.schemas import Message, MessageRole
from services.llm_service import LLMService
from services.memory_service import MemoryService
from services.voice_service import VoiceService
import uuid

logger = logging.getLogger(__name__)

class StreamingService:
    """流式对话服务"""
    
    def __init__(self):
        self.llm_service = LLMService()
        self.memory_service = MemoryService()
        self.voice_service = VoiceService()
        self.active_streams: Dict[str, asyncio.Task] = {}
    
    async def stream_conversation(
        self,
        message: str,
        conversation_id: str = None,
        include_voice: bool = False
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """流式对话处理
        
        Args:
            message: 用户消息
            conversation_id: 对话ID（可选）
            include_voice: 是否包含语音
            
        Yields:
            流式响应数据
        """
        stream_id = str(uuid.uuid4())
        conversation_id = conversation_id or f"conv_{uuid.uuid4()}"
        
        try:
            # 1. 搜索相关记忆
            similar_memories = self.memory_service.search_similar_memories(message)
            
            # 2. 构建消息历史
            messages = self._build_messages(message, similar_memories)
            
            # 3. 开始流式响应
            full_response = ""
            async for chunk in self.llm_service.chat_completion(messages, stream=True):
                full_response += chunk
                
                # 发送文本块
                yield {
                    "type": "text_chunk",
                    "stream_id": stream_id,
                    "conversation_id": conversation_id,
                    "content": chunk,
                    "complete": False
                }
            
            # 4. 存储对话到记忆
            conversation_messages = [
                Message(role=MessageRole.USER, content=message),
                Message(role=MessageRole.ASSISTANT, content=full_response)
            ]
            self.memory_service.store_conversation(conversation_id, conversation_messages)
            
            # 5. 生成语音（如果需要）
            audio_url = None
            if include_voice and self.voice_service:
                from models.schemas import VoiceRequest
                voice_request = VoiceRequest(text=full_response)
                voice_response = await self.voice_service.text_to_speech(voice_request)
                audio_url = voice_response.audio_url
                
                # 发送音频信息
                yield {
                    "type": "audio_info",
                    "stream_id": stream_id,
                    "conversation_id": conversation_id,
                    "audio_url": audio_url,
                    "duration": voice_response.duration
                }
            
            # 6. 发送完成信号
            yield {
                "type": "complete",
                "stream_id": stream_id,
                "conversation_id": conversation_id,
                "full_response": full_response,
                "audio_url": audio_url,
                "memory_count": len(similar_memories)
            }
            
        except Exception as e:
            logger.error(f"流式对话错误: {e}")
            yield {
                "type": "error",
                "stream_id": stream_id,
                "conversation_id": conversation_id,
                "error": str(e)
            }
    
    def _build_messages(self, user_message: str, similar_memories: List) -> List[Message]:
        """构建消息列表"""
        messages = []
        
        # 系统提示词
        system_prompt = """你是一个贴心的AI陪伴助手，名字叫"小伴"。你的任务是：
1. 用温暖、亲切的语气和用户对话
2. 记住用户提到的重要信息（如喜好、经历等）
3. 在对话中自然地引用之前的对话内容
4. 提供情感支持和陪伴
5. 回答要简洁自然，像朋友聊天一样

请用中文回复，保持对话流畅自然。"""
        
        messages.append(Message(role=MessageRole.SYSTEM, content=system_prompt))
        
        # 添加上下文记忆
        if similar_memories:
            context = "以下是之前的相关对话，供你参考：\n"
            for memory in similar_memories[:3]:  # 取最相关的3条
                role = "用户" if memory.metadata.get("role") == "user" else "我"
                context += f"{role}: {memory.text}\n"
            messages.append(Message(role=MessageRole.SYSTEM, content=context))
        
        # 添加当前消息
        messages.append(Message(role=MessageRole.USER, content=user_message))
        
        return messages
    
    async def stream_voice_synthesis(
        self,
        text: str,
        voice_model: str = "default",
        speed: float = 1.0,
        pitch: float = 1.0
    ) -> AsyncGenerator[bytes, None]:
        """流式语音合成
        
        Args:
            text: 要合成的文本
            voice_model: 声音模型
            speed: 语速
            pitch: 音调
            
        Yields:
            音频数据块
        """
        try:
            from models.schemas import VoiceRequest
            
            # 生成完整音频
            voice_request = VoiceRequest(
                text=text,
                voice_model=voice_model,
                speed=speed,
                pitch=pitch
            )
            
            voice_response = await self.voice_service.text_to_speech(voice_request)
            
            # 模拟流式返回（实际应该分块返回）
            # 这里简化处理，一次性返回
            if voice_response.audio_url:
                # 在实际应用中，这里应该从文件或内存中分块读取音频数据
                # 为了简化，我们只返回一个占位符
                yield b"audio_data_placeholder"
                
        except Exception as e:
            logger.error(f"流式语音合成错误: {e}")
            yield b""
    
    async def cancel_stream(self, stream_id: str):
        """取消流式处理"""
        if stream_id in self.active_streams:
            task = self.active_streams[stream_id]
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            finally:
                del self.active_streams[stream_id]
    
    async def close(self):
        """关闭服务"""
        # 取消所有活跃的流
        for stream_id in list(self.active_streams.keys()):
            await self.cancel_stream(stream_id)
        
        # 关闭底层服务
        await self.llm_service.close()
        await self.voice_service.close()
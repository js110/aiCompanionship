import asyncio
import json
import logging
import re
import time
from typing import AsyncGenerator, Dict, Any, List

from models.schemas import Message, MessageRole, VoiceRequest
from services.llm_service import LLMService
from services.memory_service import MemoryService
from services.voice_service import VoiceService
from services.persona_service import PersonaService

logger = logging.getLogger(__name__)

# 中文句末标点切分（保留内容，按句分割）
_SENTENCE_END_RE = re.compile(r"(?<=[。！？；!?;])\s*|\n+")


class StreamingService:
    """流式对话服务：LLM边生成边分句TTS（流水线式）"""

    def __init__(
        self,
        llm_service: LLMService = None,
        memory_service: MemoryService = None,
        voice_service: VoiceService = None,
        persona_service: PersonaService = None,
    ):
        self.llm_service = llm_service or LLMService()
        self.memory_service = memory_service or MemoryService()
        self.voice_service = voice_service or VoiceService()
        self.persona_service = persona_service or PersonaService()
        self.active_streams: Dict[str, asyncio.Task] = {}

    async def stream_conversation(
        self,
        message: str,
        conversation_id: str = None,
        include_voice: bool = False,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """流式对话处理。

        include_voice=True 时：LLM每生成一个完整句子立即启动该句的TTS任务，
        与后续LLM生成并行；文本结束后按序输出audio_chunk事件。
        """
        stream_id = conversation_id or f"conv_{uuid_hex()}"
        conversation_id = conversation_id or stream_id

        try:
            # 1. 搜索相关记忆
            similar_memories = self.memory_service.search_similar_memories(
                message, conversation_id=conversation_id
            )

            # 2. 构建消息历史（人格提示词来自PersonaService单一来源）
            messages = self._build_messages(message, similar_memories)

            # 3. 流式生成文本 + 并行分句TTS
            full_response = ""
            buffer = ""
            tts_tasks: List[asyncio.Task] = []
            first_sentence_ts: float | None = None

            async for chunk in self.llm_service.chat_completion(messages, stream=True):
                full_response += chunk
                yield {
                    "type": "text_chunk",
                    "stream_id": stream_id,
                    "conversation_id": conversation_id,
                    "content": chunk,
                    "complete": False,
                }

                if include_voice:
                    buffer += chunk
                    parts = _SENTENCE_END_RE.split(buffer)
                    if len(parts) > 1:
                        for s in parts[:-1]:
                            s = s.strip()
                            if not s:
                                continue
                            if first_sentence_ts is None:
                                first_sentence_ts = time.time()
                            tts_tasks.append(
                                asyncio.create_task(self._synthesize_sentence(s, stream_id))
                            )
                        buffer = parts[-1]

            # 收尾残句
            if include_voice:
                remainder = buffer.strip()
                if remainder:
                    tts_tasks.append(
                        asyncio.create_task(self._synthesize_sentence(remainder, stream_id))
                    )

            # 4. 存储对话到记忆
            conversation_messages = [
                Message(role=MessageRole.USER, content=message),
                Message(role=MessageRole.ASSISTANT, content=full_response),
            ]
            self.memory_service.store_conversation(conversation_id, conversation_messages)

            # 5. 等待并按序输出所有音频事件
            audio_url = None
            if include_voice and tts_tasks:
                results = await asyncio.gather(*tts_tasks, return_exceptions=True)
                index = 0
                for i, result in enumerate(results):
                    if isinstance(result, Exception):
                        logger.error(f"分句TTS失败({i}): {result}")
                        continue
                    if result is None:
                        continue
                    result["index"] = index
                    result["first_chunk_latency_ms"] = int(
                        (time.time() - (first_sentence_ts or time.time())) * 1000
                    )
                    index += 1
                    yield {
                        **result,
                        "type": "audio_chunk",
                        "is_final": False,
                    }
                    if audio_url is None and result.get("audio_url"):
                        audio_url = result["audio_url"]

                yield {
                    "type": "audio_end",
                    "stream_id": stream_id,
                    "total_chunks": index,
                    "is_final": True,
                }
            elif include_voice:
                # 非流式降级路径：整段合成一次
                voice_response = await self.voice_service.text_to_speech(
                    VoiceRequest(text=full_response)
                )
                audio_url = voice_response.audio_url
                yield {
                    "type": "audio_info",
                    "stream_id": stream_id,
                    "conversation_id": conversation_id,
                    "audio_url": audio_url,
                    "duration": voice_response.duration,
                }

            # 6. 发送完成信号
            yield {
                "type": "complete",
                "stream_id": stream_id,
                "conversation_id": conversation_id,
                "full_response": full_response,
                "audio_url": audio_url,
                "memory_count": len(similar_memories),
            }

        except Exception as e:
            logger.error(f"流式对话错误: {e}")
            yield {
                "type": "error",
                "stream_id": stream_id,
                "conversation_id": conversation_id,
                "error": str(e),
            }

    async def _synthesize_sentence(self, sentence: str, stream_id: str) -> Dict[str, Any] | None:
        """合成单个句子，返回音频事件字典"""
        try:
            voice_request = VoiceRequest(text=sentence)
            voice_response = await self.voice_service.text_to_speech(voice_request)
            return {
                "stream_id": stream_id,
                "text": sentence,
                "audio_url": voice_response.audio_url,
                "duration": voice_response.duration,
            }
        except Exception as e:
            logger.error(f"句子TTS失败: {e}")
            return None

    def _build_messages(self, user_message: str, similar_memories: List) -> List[Message]:
        """构建消息列表（系统提示词来自当前激活人格）"""
        messages = []

        system_prompt = self.persona_service.build_system_prompt()
        messages.append(Message(role=MessageRole.SYSTEM, content=system_prompt))

        if similar_memories:
            context = "以下是之前的相关对话，供你参考：\n"
            for memory in similar_memories[:3]:
                role = "用户" if memory.metadata.get("role") == "user" else "我"
                context += f"{role}: {memory.text}\n"
            messages.append(Message(role=MessageRole.SYSTEM, content=context))

        messages.append(Message(role=MessageRole.USER, content=user_message))
        return messages

    async def stream_voice_synthesis(
        self,
        text: str,
        voice_model: str = "default",
        voice_id: str | None = None,
        speed: float = 1.0,
    ) -> AsyncGenerator[bytes, None]:
        """流式语音合成：将文本按句子分块，逐块读取缓存音频字节流"""
        try:
            sentences = [s.strip() for s in _SENTENCE_END_RE.split(text) if s and s.strip()]
            if not sentences:
                sentences = [text]

            for i, sentence in enumerate(sentences):
                voice_request = VoiceRequest(
                    text=sentence,
                    voice_model=voice_model,
                    voice_id=voice_id,
                    speed=speed,
                )
                try:
                    voice_response = await self.voice_service.text_to_speech(voice_request)
                    if voice_response.audio_url:
                        audio_data = await self._read_audio_file(voice_response.audio_url)
                        if audio_data:
                            yield audio_data
                except Exception as e:
                    logger.error(f"流式TTS分句失败({i}): {e}")
                    continue

        except Exception as e:
            logger.error(f"流式语音合成错误: {e}")

    async def _read_audio_file(self, audio_url: str) -> bytes | None:
        from services.voice_service import AUDIO_CACHE_DIR

        filename = audio_url.rstrip("/").split("/")[-1]
        path = f"{AUDIO_CACHE_DIR}/{filename}"
        try:
            with open(path, "rb") as f:
                return f.read()
        except Exception as e:
            logger.error(f"读取缓存音频失败 {path}: {e}")
            return None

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
        for stream_id in list(self.active_streams.keys()):
            await self.cancel_stream(stream_id)
        await self.llm_service.close()
        await self.voice_service.close()


def uuid_hex() -> str:
    import uuid

    return uuid.uuid4().hex[:16]

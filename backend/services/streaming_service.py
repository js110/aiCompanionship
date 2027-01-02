import asyncio
import base64
import io
import logging
import re
import time
from pathlib import Path
from typing import Any, AsyncGenerator, Dict

from pydub import AudioSegment

from config import settings
from models.schemas import VoiceRequest
from services.llm_service import LLMService
from services.memory_service import MemoryService
from services.persona_service import PersonaService
from services.turn import Turn
from services.voice_service import VoiceService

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
        self.active_streams: Dict[str, asyncio.Queue] = {}

    async def stream_conversation(
        self,
        message: str,
        conversation_id: str = None,
        include_voice: bool = False,
        persona_id: str | None = None,
        low_latency_audio: bool = False,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Run text generation and one ordered voice worker concurrently."""
        session = conversation_id or f"conv_{uuid_hex()}"
        stream_id = uuid_hex()
        common = {"stream_id": stream_id, "conversation_id": session}
        events = asyncio.Queue()
        sentences = asyncio.Queue()
        started = time.monotonic()
        tasks = []

        async def generate():
            chunks, buffer = [], ""
            try:
                async for chunk in self.llm_service.chat_completion(turn.messages, stream=True):
                    chunks.append(chunk)
                    await events.put({"type": "text_chunk", "content": chunk, "complete": False})
                    if include_voice:
                        parts = _SENTENCE_END_RE.split(buffer + chunk)
                        buffer = parts.pop()
                        for text in parts:
                            if text.strip():
                                await sentences.put(text.strip())
                if include_voice and buffer.strip():
                    await sentences.put(buffer.strip())
                reply = "".join(chunks)
                if not reply.strip():
                    raise ValueError("empty response")
                note = turn.finish(self.memory_service, reply)
                await events.put({"type": "text_end", "full_response": reply, "remembered": note})
            except Exception:
                logger.warning("流式对话未完成", exc_info=True)
                await events.put({"type": "error", "error": "对话未完成，请检查模型配置。"})
            finally:
                await sentences.put(None)

        async def speak():
            index = 0
            latency = None
            while (text := await sentences.get()) is not None:
                try:
                    request = turn.voice(text)
                    if (low_latency_audio and settings.voice_tts_provider == "deepgram"
                            and not request.voice_id and request.dialect == "mandarin"):
                        async for rate, frame in self.voice_service.cloud_voice_service.deepgram_tts_pcm(text):
                            if latency is None:
                                latency = int((time.monotonic() - started) * 1000)
                            await events.put({
                                "type": "audio_pcm", "pcm": base64.b64encode(frame).decode("ascii"),
                                "sample_rate": rate, "index": index,
                                "first_chunk_latency_ms": latency,
                            })
                        index += 1
                        continue
                    voice = await self.voice_service.text_to_speech(request)
                except Exception:
                    await events.put({"type": "audio_error", "error": "所选声音暂不可用，已保留文字。"})
                    break
                if latency is None:
                    latency = int((time.monotonic() - started) * 1000)
                await events.put({
                    "type": "audio_chunk", "text": text, "audio_url": voice.audio_url,
                    "index": index, "duration": voice.duration,
                    "first_chunk_latency_ms": latency, "is_final": False,
                })
                index += 1
            await events.put({"type": "audio_end", "total_chunks": index, "is_final": True})

        try:
            turn = Turn.begin(self.persona_service, self.memory_service, persona_id, session, message)
            if low_latency_audio and include_voice:
                turn.messages[0] = turn.messages[0].model_copy(update={"content": turn.messages[0].content + "\n当前为实时语音对话。先自然地用一句简短口语回应，避免长段落；通常一两句即可，用户要求详细解释时再展开。不要使用 Markdown 表格。"})
            self.active_streams[stream_id] = events
            tasks.append(asyncio.create_task(generate()))
            if include_voice:
                tasks.append(asyncio.create_task(speak()))
            done = None
            audio_done = not include_voice
            first_url = None
            while done is None or not audio_done:
                event = await events.get()
                if event["type"] == "text_end":
                    done = event
                    continue
                if event["type"] == "audio_end":
                    audio_done = True
                if event["type"] == "audio_chunk" and not first_url:
                    first_url = event["audio_url"]
                yield {**common, **event}
                if event["type"] == "error":
                    return
            yield {
                **common,
                **done,
                "type": "complete",
                "memory_count": turn.memory_count,
                "audio_url": first_url,
            }
        except Exception:
            yield {**common, "type": "error", "error": "无法开始对话，请检查伴侣和模型配置。"}
        finally:
            self.active_streams.pop(stream_id, None)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def stream_voice_synthesis(
        self,
        text: str,
        voice_model: str = "default",
        voice_id: str | None = None,
        speed: float = 1.0,
        dialect: str = "mandarin",
    ) -> AsyncGenerator[bytes, None]:
        """Send an MP3 frame stream, even for providers returning WAV files."""

        def as_mp3(path):
            segment = AudioSegment.from_file(path)
            return segment.export(
                io.BytesIO(),
                format="mp3",
                bitrate="96k",
                parameters=["-write_xing", "0", "-id3v2_version", "0"],
            ).getvalue()

        for sentence in _SENTENCE_END_RE.split(text):
            if not sentence.strip():
                continue
            request = VoiceRequest(
                text=sentence.strip(),
                voice_model=voice_model,
                voice_id=voice_id,
                speed=speed,
                dialect=dialect,
            )
            voice = await self.voice_service.text_to_speech(request)
            path = Path(self.voice_service.audio_cache_dir) / Path(voice.audio_url).name
            try:
                chunk = await asyncio.to_thread(as_mp3, path)
            finally:
                path.unlink(missing_ok=True)
            yield chunk

    async def cancel_stream(self, stream_id: str):
        events = self.active_streams.get(stream_id)
        if events is None:
            raise KeyError("未找到正在进行的对话")
        events.put_nowait({"type": "error", "error": "对话已取消"})

    async def close(self):
        """关闭服务"""
        for stream_id in list(self.active_streams.keys()):
            await self.cancel_stream(stream_id)
        await self.llm_service.close()
        await self.voice_service.close()


def uuid_hex() -> str:
    import uuid

    return uuid.uuid4().hex[:16]

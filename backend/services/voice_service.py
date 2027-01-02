import asyncio
import hashlib
import io
import re
import uuid
from pathlib import Path

import aiofiles
import httpx
from pydub import AudioSegment

from config import settings
from models.schemas import VoiceRequest, VoiceResponse
from services.dialects import DIALECTS
from services.cloud_voice_service import CloudVoiceService
from services.mimo_voice_service import MimoVoiceService
from services.voxcpm_service import get_voxcpm_service

AUDIO_CACHE_DIR = "./audio_cache"


async def decode_audio(audio: bytes, limit: int, min_seconds: float, *, rate: int = 16000) -> bytes:
    """Bound decoded length as well as upload size. FFmpeg reads only stdin."""
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-protocol_whitelist",
        "pipe",
        "-i",
        "pipe:0",
        "-vn",
        "-t",
        str(limit + 1),
        "-ar",
        str(rate),
        "-ac",
        "1",
        "-f",
        "s16le",
        "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        pcm, _ = await asyncio.wait_for(proc.communicate(audio), timeout=15)
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    if proc.returncode or not min_seconds <= len(pcm) / (2 * rate) <= limit:
        raise ValueError("录音损坏或时长不合适")
    segment = AudioSegment(pcm, frame_rate=rate, sample_width=2, channels=1)
    if segment.rms < 12:
        raise ValueError("录音音量太低")
    return segment.export(io.BytesIO(), format="wav").getvalue()


def scope_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:24]


def purge_conversation_audio(persona_id: str, session: str | None):
    scope = scope_hash(persona_id) + "_"
    if session is not None:
        scope += scope_hash(session) + "_"
    for file in Path(AUDIO_CACHE_DIR).glob(f"*_chat_{scope}*"):
        if file.suffix in (".mp3", ".wav"):
            file.unlink(missing_ok=True)


def purge_clone_audio(clone_id: str):
    if re.fullmatch("[0-9a-f]{12}", clone_id):
        for file in Path(AUDIO_CACHE_DIR).glob(f"vx_{clone_id}_*.wav"):
            file.unlink(missing_ok=True)


class VoiceService:
    def __init__(self):
        self.audio_cache_dir = AUDIO_CACHE_DIR
        Path(self.audio_cache_dir).mkdir(parents=True, exist_ok=True)
        self.mimo_voice_service = MimoVoiceService()
        self.cloud_voice_service = CloudVoiceService()

    @property
    def stt_available(self):
        if settings.voice_stt_provider == "deepgram":
            return bool(settings.deepgram_api_key)
        if settings.voice_stt_provider == "assemblyai":
            return bool(settings.assemblyai_api_key)
        return bool(self.mimo_voice_service.available or settings.noiz_api_key)

    @property
    def default_tts_available(self):
        if settings.voice_tts_provider == "deepgram":
            return bool(settings.deepgram_api_key)
        return self.mimo_voice_service.available

    async def text_to_speech(self, request: VoiceRequest) -> VoiceResponse:
        """Never forward a failed local request to another speaker/provider."""
        voice = request.voice_id
        suffix, prefix = "wav", "tts"
        sample = None
        if voice and voice.startswith("voxcpm_"):
            service = get_voxcpm_service()
            sample = None if voice == "voxcpm_design" else voice.removeprefix("voxcpm_")
            if sample is not None and not re.fullmatch("[0-9a-f]{12}", sample):
                raise ValueError("未知音色")
            data = await service.synthesize_with_clone(request.text, sample, request.speed, request.dialect)
            if sample:
                prefix = f"vx_{sample}"
                if not service.get_clone(sample):
                    raise ValueError("音色已删除")
        elif voice and voice.startswith("noiz_"):
            if request.dialect != "mandarin" or len(request.text) > 200:
                raise ValueError("Noiz 仅用于 200 字以内的普通话，请使用 VoxCPM2 合成方言")
            from services.noiz_voice_clone_service import NoizVoiceCloneService

            noiz = NoizVoiceCloneService()
            try:
                data = await noiz.synthesize_with_cloned_voice(
                    request.text, voice.removeprefix("noiz_"), request.speed, request.pitch
                )
            finally:
                await noiz.close()
            suffix = "mp3"
        elif not voice and settings.voice_tts_provider == "deepgram":
            # A stock Mandarin voice is not a clone or a dialect provider.
            if request.dialect != "mandarin":
                raise ValueError("Deepgram 默认音色仅用于普通话；请选择方言或克隆音色")
            data = await self.cloud_voice_service.deepgram_tts(request.text)
        elif not voice and self.mimo_voice_service.available:
            instruction = f"请用{DIALECTS[request.dialect][0]}自然、温柔地说，保留原文发音和语气。"
            data = await self.mimo_voice_service.synthesize(request.text, instruction=instruction)
        elif voice:
            raise ValueError("未知音色")
        else:
            raise RuntimeError("未配置 MiMo 语音，请选择本地音色或配置 MIMO_API_KEY")
        if not data:
            raise RuntimeError("合成服务没有返回音频")

        if request._scope:
            prefix += "_chat_" + "_".join(scope_hash(v) for v in request._scope)
        filename = f"{prefix}_{uuid.uuid4().hex}.{suffix}"
        path = Path(self.audio_cache_dir) / filename
        segment = await asyncio.to_thread(AudioSegment.from_file, io.BytesIO(data))
        if not segment.rms:
            raise RuntimeError("合成服务返回静音")
        async with aiofiles.open(path, "wb") as file:
            await file.write(data)
        if sample and not service.get_clone(sample):
            path.unlink(missing_ok=True)
            raise ValueError("音色已删除")
        return VoiceResponse(audio_url=f"/audio/{filename}", text=request.text, duration=len(segment) / 1000)

    @staticmethod
    async def _convert_to_wav(audio_data: bytes) -> bytes:
        return await decode_audio(audio_data, limit=180, min_seconds=0.15)

    async def speech_to_text(self, audio_data: bytes) -> str:
        wav = await self._convert_to_wav(audio_data)
        if settings.voice_stt_provider == "deepgram":
            return await self.cloud_voice_service.deepgram_stt(wav)
        if settings.voice_stt_provider == "assemblyai":
            return await self.cloud_voice_service.assemblyai_stt(wav)
        if self.mimo_voice_service.available:
            # MiMo detects Chinese dialects automatically. Do not invent ASR language codes.
            return await self.mimo_voice_service.recognize(wav, language="auto")
        if settings.noiz_api_key:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{settings.noiz_api_base_url.rstrip('/')}/stt",
                    headers={"Authorization": f"Bearer {settings.noiz_api_key}", "Content-Type": "audio/wav"},
                    content=wav,
                )
                response.raise_for_status()
                result = response.json()
                for field in ("text", "transcript", "result", "content"):
                    if isinstance(result.get(field), str) and result[field].strip():
                        return result[field].strip()
        raise RuntimeError("语音识别未配置或没有识别结果")

    async def close(self):
        await self.mimo_voice_service.close()
        await self.cloud_voice_service.close()

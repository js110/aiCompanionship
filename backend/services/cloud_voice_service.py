"""Opt-in cloud voice adapters for the existing push-to-talk pipeline."""
import asyncio
import re
import struct
import time

import httpx

from config import settings


class CloudVoiceService:
    def __init__(self, client: httpx.AsyncClient | None = None):
        self.client = client or httpx.AsyncClient(timeout=30.0, follow_redirects=False, limits=httpx.Limits(keepalive_expiry=1.0))

    @staticmethod
    def _token(key: str | None, *, deepgram=False):
        if not key or not key.strip():
            raise RuntimeError("未配置所选语音服务的 API Key")
        return {"Authorization": ("Token " if deepgram else "") + key.strip()}

    @staticmethod
    def _text(value):
        if not isinstance(value, str) or not value.strip():
            raise RuntimeError("语音服务没有返回有效文字")
        return value.strip()

    async def deepgram_stt(self, wav: bytes) -> str:
        response = await self.client.post(
            "https://api.deepgram.com/v1/listen",
            params={
                "model": settings.deepgram_stt_model,
                "language": settings.deepgram_stt_language,
                "smart_format": "true",
                "mip_opt_out": "true",
            },
            headers={**self._token(settings.deepgram_api_key, deepgram=True), "Content-Type": "audio/wav"},
            content=wav,
        )
        response.raise_for_status()
        return self._text(response.json()["results"]["channels"][0]["alternatives"][0]["transcript"])

    async def deepgram_tts(self, text: str) -> bytes:
        if len(text) > 2000:
            raise ValueError("Deepgram 单次合成限制为 2000 字符")
        response = await self.client.post(
            "https://api.deepgram.com/v2/speak",
            params={
                "model": settings.deepgram_tts_model,
                "encoding": "linear16",
                "container": "wav",
                "mip_opt_out": "true",
            },
            headers=self._token(settings.deepgram_api_key, deepgram=True),
            json={"text": text},
        )
        response.raise_for_status()
        if not response.content.startswith(b"RIFF") or response.content[8:12] != b"WAVE":
            raise RuntimeError("Deepgram 没有返回 WAV 音频")
        return response.content

    async def deepgram_tts_pcm(self, text: str):
        """Yield validated mono PCM frames from the same supported WAV endpoint."""
        if len(text) > 2000:
            raise ValueError("Deepgram 单次合成限制为 2000 字符")
        # Avoid replaying a request on error; use short-lived keepalive to avoid
        # a stale connection after STT/LLM pauses.
        async with self.client.stream(
            "POST", "https://api.deepgram.com/v2/speak",
            params={"model": settings.deepgram_tts_model, "encoding": "linear16",
                    "container": "wav", "mip_opt_out": "true"},
            headers=self._token(settings.deepgram_api_key, deepgram=True),
            json={"text": text},
        ) as response:
            response.raise_for_status()
            async for rate, frame in wav_pcm_frames(response.aiter_bytes()):
                yield rate, frame

    async def assemblyai_stt(self, wav: bytes) -> str:
        headers = self._token(settings.assemblyai_api_key)
        base = "https://api.assemblyai.com/v2"
        async with asyncio.timeout(90):
            upload = await self.client.post(
                base + "/upload", headers={**headers, "Content-Type": "application/octet-stream"}, content=wav
            )
            upload.raise_for_status()
            job = await self.client.post(
                base + "/transcript", headers=headers,
                json={"audio_url": upload.json()["upload_url"],
                      "speech_models": [settings.assemblyai_stt_model],
                      "language_detection": True},
            )
            job.raise_for_status()
            result = job.json()
            job_id = result["id"]
            if not isinstance(job_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", job_id):
                raise RuntimeError("AssemblyAI 返回了无效任务编号")
            deadline = time.monotonic() + 60
            while True:
                status = result.get("status")
                if status == "completed":
                    return self._text(result.get("text"))
                if status == "error":
                    raise RuntimeError("AssemblyAI 转写失败")
                if status not in ("queued", "processing"):
                    raise RuntimeError("AssemblyAI 返回未知任务状态")
                if time.monotonic() >= deadline:
                    raise TimeoutError("AssemblyAI 转写超时")
                await asyncio.sleep(1)
                poll = await self.client.get(base + "/transcript/" + job_id, headers=headers)
                poll.raise_for_status()
                result = poll.json()

    async def close(self):
        await self.client.aclose()


async def wav_pcm_frames(chunks):
    """Incrementally parse RIFF headers, including split and extra chunks.

    Only PCM mono signed 16-bit is accepted. Emit complete sample pairs in
    bounded frames rather than waiting for the full WAV download.
    """
    buf = bytearray()
    rate = None
    remaining = None
    header = False
    seen_data = False
    emitted = False
    async for chunk in chunks:
        buf.extend(chunk)
        if not header:
            if len(buf) < 12:
                continue
            if buf[:4] != b"RIFF" or buf[8:12] != b"WAVE":
                raise ValueError("无效 WAV 音频")
            del buf[:12]
            header = True
        while not seen_data and len(buf) >= 8:
            kind, size = struct.unpack_from("<4sI", buf)
            if kind == b"data":
                if rate is None:
                    raise ValueError("WAV 缺少 PCM 格式")
                # Deepgram streamed WAV uses 0x7fff0000, as well as
                # standard unknown-length sentinels. Successful HTTP EOF is
                # the boundary; a finite ordinary length remains strict.
                remaining = size if size not in (0, 0xffffffff, 0x7fff0000) else None
                del buf[:8]
                seen_data = True
                break
            if size > 65536:
                raise ValueError("无效 WAV 头")
            padded = size + (size & 1)
            if len(buf) < 8 + padded:
                break
            if kind == b"fmt ":
                if size < 16:
                    raise ValueError("无效 WAV 格式")
                fmt, channels, rate, _, align, bits = struct.unpack_from("<HHIIHH", buf, 8)
                if (fmt, channels, align, bits) != (1, 1, 2, 16) or not 8000 <= rate <= 48000:
                    raise ValueError("不支持的 PCM 格式")
            del buf[:8 + padded]
        if not seen_data:
            if len(buf) > 65544:
                raise ValueError("WAV 头过大")
            continue
        available = len(buf) if remaining is None else min(len(buf), remaining)
        available -= available % 2
        while available:
            n = min(available, 4096)
            frame = bytes(buf[:n])
            del buf[:n]
            available -= n
            if remaining is not None:
                remaining -= n
            emitted = True
            yield rate, frame
        if remaining == 0:
            break
    if not emitted or (remaining is not None and remaining != 0) or (remaining is None and len(buf) % 2):
        raise ValueError("WAV 音频为空或不完整")

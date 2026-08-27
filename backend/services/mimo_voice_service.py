import base64
from typing import Optional

import httpx

from config import settings


class MimoVoiceService:
    """MiMo-V2.5 ASR and TTS client using the Chat Completions API."""

    def __init__(self, client: Optional[httpx.AsyncClient] = None):
        self.client = client or httpx.AsyncClient(timeout=60.0)

    @property
    def available(self) -> bool:
        return bool(settings.mimo_api_key)

    @property
    def endpoint(self) -> str:
        return f"{settings.mimo_api_base_url.rstrip('/')}/chat/completions"

    @property
    def headers(self) -> dict[str, str]:
        if not settings.mimo_api_key:
            raise ValueError("MIMO_API_KEY not configured")
        return {
            "api-key": settings.mimo_api_key,
            "Content-Type": "application/json",
        }

    async def recognize(self, audio_data: bytes, language: str = "auto") -> str:
        audio_base64 = base64.b64encode(audio_data).decode("ascii")
        if len(audio_base64) > 10 * 1024 * 1024:
            raise ValueError("MiMo ASR audio exceeds the 10 MB Base64 limit")

        payload = {
            "model": settings.mimo_asr_model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_audio",
                            "input_audio": {
                                "data": f"data:audio/wav;base64,{audio_base64}",
                            },
                        }
                    ],
                }
            ],
            "asr_options": {"language": language},
        }
        response = await self.client.post(self.endpoint, headers=self.headers, json=payload)
        response.raise_for_status()
        result = response.json()
        choices = result.get("choices") or []
        if not choices:
            raise ValueError("MiMo ASR response did not contain choices")
        content = choices[0].get("message", {}).get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("MiMo ASR response did not contain transcription text")
        return content.strip()

    async def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        instruction: str = "请使用温暖、自然、亲切的中文语气。",
    ) -> bytes:
        payload = {
            "model": settings.mimo_tts_model,
            "messages": [
                {"role": "user", "content": instruction},
                {"role": "assistant", "content": text},
            ],
            "audio": {
                "format": "wav",
                "voice": voice or settings.mimo_tts_voice,
            },
        }
        response = await self.client.post(self.endpoint, headers=self.headers, json=payload)
        response.raise_for_status()
        result = response.json()
        choices = result.get("choices") or []
        if not choices:
            raise ValueError("MiMo TTS response did not contain choices")
        audio = choices[0].get("message", {}).get("audio") or {}
        encoded_audio = audio.get("data") if isinstance(audio, dict) else None
        if not encoded_audio:
            raise ValueError("MiMo TTS response did not contain audio data")
        return base64.b64decode(encoded_audio)

    async def close(self) -> None:
        await self.client.aclose()

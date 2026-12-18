"""Seed TTS 3.0 clone registration. One explicit upload to an existing slot."""
import base64
import binascii
import uuid
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, StrictBool

from config import settings
from services.voice_service import decode_audio

router = APIRouter(prefix="/api/voice-clone/doubao", tags=["doubao"])
BASE = "https://voice.cn-beijing.volces.com/api/v3/tts"
in_progress: set[str] = set()


class VoiceSlot(BaseModel):
    speaker_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,128}$")


class Registration(VoiceSlot):
    audio_data: str = Field(min_length=1, max_length=13_333_336)
    authorized: StrictBool
    confirm_training: StrictBool


def verify(request: Request, slot: VoiceSlot):
    origin = request.headers.get("origin")
    if origin and origin not in settings.cors_origins_list:
        raise HTTPException(403, "请检查后端允许的网页来源。")
    if not settings.doubao_api_key:
        raise HTTPException(503, "请先在后端配置 DOUBAO_API_KEY。")
    if slot.speaker_id in ("custom_speaker_id", settings.doubao_api_key):
        raise HTTPException(422, "请填写控制台已有的音色 ID。")


def preview_url(value) -> str | None:
    # No server-side download or proxying. Only expose HTTPS links from known CDN domains.
    if isinstance(value, str) and len(value) <= 4096:
        try:
            url = urlsplit(value)
            host = url.hostname or ""
            if (url.scheme == "https" and url.port in (None, 443) and not url.username
                    and host.endswith((".bytespeech.com", ".volces.com", ".volccdn.com"))):
                return value
        except ValueError:
            pass
    return None


async def submit(speaker_id: str, wav: bytes | None = None):
    path = "voice_clone" if wav else "get_voice"
    body = {"speaker_id": speaker_id}
    if wav:
        body.update(audio={"format": "wav", "data": base64.b64encode(wav).decode()}, language=0)
    try:
        async with httpx.AsyncClient(timeout=100) as client:
            response = await client.post(
                f"{BASE}/{path}", json=body, headers={
                    "X-Api-Key": settings.doubao_api_key,
                    "X-Api-Request-Id": str(uuid.uuid4()),
                },
            )
        if response.status_code in (401, 403):
            raise HTTPException(403, "请确认豆包密钥、声音复刻 3.0 权限及音色所属项目。")
        if response.status_code == 429:
            raise HTTPException(429, "请求过于频繁，请稍后查询音色状态。")
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "无法确认豆包处理结果。请先查询状态，避免重复训练。") from None

    if (not isinstance(data, dict) or data.get("code") not in (None, 0, 20000000)
            or data.get("speaker_id") != speaker_id or type(data.get("status")) is not int):
        raise HTTPException(502, "豆包未返回匹配的音色结果。请核对音色 ID 并查询状态。")
    models = data.get("speaker_status")
    if not isinstance(models, list):
        models = []
    v3 = next((s for s in models if isinstance(s, dict) and s.get("model_type") == 5), None)
    ready = data["status"] in (2, 4) and v3 is not None
    remaining = data.get("available_training_times")
    return {
        "speaker_id": speaker_id, "ready": ready, "status": data["status"],
        "remaining": remaining if type(remaining) is int and remaining >= 0 else None,
        "demo_url": preview_url(v3.get("demo_audio")) if ready else None,
    }


@router.post("/status")
async def status(slot: VoiceSlot, request: Request):
    verify(request, slot)
    return await submit(slot.speaker_id)


@router.post("/register")
async def register(slot: Registration, request: Request):
    verify(request, slot)
    if not (slot.authorized and slot.confirm_training):
        raise HTTPException(403, "请确认音色使用授权及云端训练影响。")
    if slot.speaker_id in in_progress:
        raise HTTPException(409, "该音色正在提交，请稍后查询状态。")
    in_progress.add(slot.speaker_id)
    try:
        try:
            raw = base64.b64decode(slot.audio_data, validate=True)
            if len(raw) > 10_000_000:
                raise HTTPException(413, "录音不能超过 10 MB。")
            wav = await decode_audio(raw, limit=60, min_seconds=10, rate=24000)
        except (ValueError, binascii.Error, TimeoutError):
            raise HTTPException(422, "请提供 10–60 秒、音量清晰的单人录音。") from None
        except OSError:
            raise HTTPException(503, "请检查后端 FFmpeg 安装。") from None
        return await submit(slot.speaker_id, wav)
    finally:
        in_progress.discard(slot.speaker_id)

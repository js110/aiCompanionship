import base64
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field, StrictBool

from api.persona_routes import get_persona_service
from models.schemas import PersonaUpdateRequest
from services.dialects import Dialect
from services.voice_service import purge_clone_audio
from services.voxcpm_service import MODEL_ID, VOXCPM_AVAILABLE, get_voxcpm_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/voice-clone/voxcpm", tags=["voxcpm"])


class VoxCPMCreateRequest(BaseModel):
    authorized: StrictBool
    audio_data: str = Field(min_length=1, max_length=12_000_000, description="base64编码的音频数据")
    voice_name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)
    transcript: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="参考音频的文字内容；可选，仅用于普通话续读",
    )


class VoxCPMTranscriptRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=2000)


class VoxCPMSynthesizeRequest(BaseModel):
    dialect: Dialect = "mandarin"
    text: str = Field(min_length=1, max_length=400)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


@router.get("/status")
async def voxcpm_status():
    """检查VoxCPM可用性与GPU环境（用于在GPU机器上自检）"""
    service = get_voxcpm_service()
    gpu = service.gpu_info()
    device = "cpu"
    if gpu["cuda_available"]:
        device = "cuda"
    elif gpu["mps_available"]:
        device = "mps"

    hints = []
    if not VOXCPM_AVAILABLE:
        hints.append("未安装voxcpm: pip install voxcpm")
    if not gpu["torch_installed"]:
        hints.append("未安装pytorch: pip install torch torchaudio")
    elif not gpu["cuda_available"] and not gpu["mps_available"]:
        hints.append("未检测到CUDA/MPS，将以CPU模式运行（速度较慢）")

    return {
        "available": VOXCPM_AVAILABLE,
        "device": device,
        "gpu": gpu,
        "model_id": MODEL_ID,
        "loaded": service._model is not None,
        "config": (
            {
                "inference_timesteps": service.inference_timesteps,
                "cfg_value": service.cfg_value,
            }
            if VOXCPM_AVAILABLE
            else {}
        ),
        "ready": VOXCPM_AVAILABLE and gpu["torch_installed"],
        "hint": "；".join(hints) if hints else "已就绪",
    }


@router.post("")
async def create_voxcpm_clone(request: VoxCPMCreateRequest):
    """创建VoxCPM本地克隆音色（zero-shot，无需训练）"""
    if not request.authorized:
        raise HTTPException(403, "请确认拥有声音使用授权")
    try:
        audio_data = base64.b64decode(request.audio_data, validate=True)
        entry = await get_voxcpm_service().create_clone(
            audio_data,
            request.voice_name,
            request.description,
            transcript=request.transcript,
        )
    except (OSError, TimeoutError) as exc:
        raise HTTPException(503, "无法处理录音，请检查 FFmpeg 安装与目录写入权限") from exc
    except ValueError as exc:
        raise HTTPException(400, "需要 3–30 秒清晰、非静音的录音，请检查格式及 FFmpeg") from exc
    return {
        "clone_id": entry["clone_id"],
        "name": entry["name"],
        "description": entry["description"],
        "transcript": entry.get("transcript", ""),
        "transcript_source": entry.get("transcript_source"),
        "created_at": entry["created_at"],
        "status": entry["status"],
        "voice_id": f"voxcpm_{entry['clone_id']}",
    }


@router.get("")
async def list_voxcpm_clones():
    return {
        "clones": [
            {k: v for k, v in entry.items() if k not in ("audio_file", "transcript")}
            for entry in get_voxcpm_service().list_clones()
        ]
    }


@router.get("/{clone_id}")
async def get_voxcpm_clone(clone_id: str):
    clone = get_voxcpm_service().get_clone(clone_id)
    if clone is None:
        raise HTTPException(status_code=404, detail=f"克隆不存在: {clone_id}")
    return {k: v for k, v in clone.items() if k != "audio_file"}


@router.put("/{clone_id}/transcript")
async def update_voxcpm_transcript(clone_id: str, request: VoxCPMTranscriptRequest):
    """补充/修正参考音频的文字转写（提升克隆相似度）"""
    entry = get_voxcpm_service().update_transcript(clone_id, request.transcript)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"克隆不存在: {clone_id}")
    return {"message": "转写已更新", "success": True}


@router.delete("/{clone_id}")
async def delete_voxcpm_clone(clone_id: str):
    if not get_voxcpm_service().delete_clone(clone_id):
        raise HTTPException(status_code=404, detail=f"克隆不存在: {clone_id}")

    profiles = get_persona_service()
    for profile in profiles.list_personas():
        if profile.voice_id == f"voxcpm_{clone_id}":
            profiles.update_persona(profile.id, PersonaUpdateRequest(voice_id="voxcpm_design"))
    purge_clone_audio(clone_id)
    return {"message": f"已删除: {clone_id}", "success": True}


@router.post("/{clone_id}/synthesize")
async def synthesize_with_voxcpm(clone_id: str, request: VoxCPMSynthesizeRequest):
    """用克隆音色合成语音，返回WAV字节流"""
    service = get_voxcpm_service()
    try:
        audio = await service.synthesize_with_clone(request.text, clone_id, request.speed, request.dialect)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=410, detail=str(e))
    except RuntimeError as e:
        # 未安装/模型加载失败 → 明确提示而非500
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"VoxCPM合成失败: {type(e).__name__}: {e}")
        raise HTTPException(status_code=500, detail=f"合成失败: {e}")

    return Response(content=audio, media_type="audio/wav")

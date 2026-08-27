import base64
import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from typing import Optional

from services.voxcpm_service import VoxCPMService, VOXCPM_AVAILABLE

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/voice-clone/voxcpm", tags=["voxcpm"])


class VoxCPMCreateRequest(BaseModel):
    audio_data: str = Field(min_length=1, description="base64编码的音频数据")
    voice_name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)
    transcript: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="参考音频的文字内容；不传则自动用ASR提取",
    )


class VoxCPMTranscriptRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=2000)


class VoxCPMSynthesizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=400)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


@router.get("/status")
async def voxcpm_status():
    """检查VoxCPM可用性与GPU环境（用于在GPU机器上自检）"""
    service = VoxCPMService()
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
        "model_id": None if not VOXCPM_AVAILABLE else __import__("os").getenv(
            "VOXCPM_MODEL_ID", "openbmb/VoxCPM-0.5B"
        ),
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
    try:
        audio_data = base64.b64decode(request.audio_data)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"音频数据格式错误: {e}")

    service = VoxCPMService()
    entry = await service.create_clone(
        audio_data,
        request.voice_name,
        request.description,
        transcript=request.transcript,
    )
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
    return {"clones": VoxCPMService().list_clones()}


@router.get("/{clone_id}")
async def get_voxcpm_clone(clone_id: str):
    clone = VoxCPMService().get_clone(clone_id)
    if clone is None:
        raise HTTPException(status_code=404, detail=f"克隆不存在: {clone_id}")
    return clone


@router.put("/{clone_id}/transcript")
async def update_voxcpm_transcript(clone_id: str, request: VoxCPMTranscriptRequest):
    """补充/修正参考音频的文字转写（提升克隆相似度）"""
    entry = VoxCPMService().update_transcript(clone_id, request.transcript)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"克隆不存在: {clone_id}")
    return {"message": "转写已更新", "success": True}


@router.delete("/{clone_id}")
async def delete_voxcpm_clone(clone_id: str):
    if not VoxCPMService().delete_clone(clone_id):
        raise HTTPException(status_code=404, detail=f"克隆不存在: {clone_id}")
    return {"message": f"已删除: {clone_id}", "success": True}


@router.post("/{clone_id}/synthesize")
async def synthesize_with_voxcpm(clone_id: str, request: VoxCPMSynthesizeRequest):
    """用克隆音色合成语音，返回WAV字节流"""
    service = VoxCPMService()
    try:
        audio = await service.synthesize_with_clone(request.text, clone_id, request.speed)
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

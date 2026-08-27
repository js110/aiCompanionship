from fastapi import APIRouter, HTTPException

from models.schemas import (
    PersonaCreateRequest,
    PersonaUpdateRequest,
    PersonaListResponse,
    ActivePersonaResponse,
    PersonaDistillRequest,
    PersonaSkill,
    PersonaOptimizeRequest,
    PersonaHistoryResponse,
)
from services.persona_service import PersonaService
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/persona", tags=["persona"])

persona_service: PersonaService | None = None


def configure_persona_service(service: PersonaService) -> None:
    global persona_service
    persona_service = service


def get_persona_service() -> PersonaService:
    if persona_service is None:
        raise HTTPException(status_code=503, detail="Persona service not available")
    return persona_service


@router.get("", response_model=PersonaListResponse)
async def list_personas():
    """列出所有人格技能"""
    personas = get_persona_service().list_personas()
    return PersonaListResponse(personas=personas)


@router.post("", response_model=PersonaSkill)
async def create_persona(request: PersonaCreateRequest):
    """创建人格技能"""
    persona = get_persona_service().create_persona(request)
    logger.info(f"创建人格: {persona.name}")
    return persona


@router.get("/active", response_model=ActivePersonaResponse)
async def get_active_persona():
    """获取当前激活的人格技能"""
    return ActivePersonaResponse(persona=get_persona_service().get_active_persona())


@router.post("/distill", response_model=PersonaSkill)
async def distill_persona(request: PersonaDistillRequest):
    """从文本材料蒸馏人格技能"""
    try:
        persona = await get_persona_service().distill_persona(
            source_text=request.source_text,
            persona_name=request.persona_name,
        )
        return persona
    except Exception as e:
        logger.error(f"人格蒸馏失败: {e}")
        raise HTTPException(status_code=500, detail=f"人格蒸馏失败: {str(e)}")


@router.post("/{persona_id}/activate", response_model=ActivePersonaResponse)
async def activate_persona(persona_id: str):
    """激活指定人格技能"""
    persona = get_persona_service().activate_persona(persona_id)
    if persona is None:
        raise HTTPException(status_code=404, detail=f"人格不存在: {persona_id}")
    return ActivePersonaResponse(persona=persona)


@router.post("/{persona_id}/evaluate")
async def evaluate_persona(persona_id: str):
    """评估人格质量：探针采样 + LLM评审打分"""
    try:
        return await get_persona_service().evaluate_persona(persona_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"人格评估失败: {e}")
        raise HTTPException(status_code=500, detail=f"人格评估失败: {e}")


@router.post("/{persona_id}/optimize", response_model=PersonaSkill)
async def optimize_persona(persona_id: str, request: PersonaOptimizeRequest):
    """基于用户反馈优化人格参数（自动升版本）"""
    try:
        return await get_persona_service().optimize_persona(persona_id, request.feedback)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"人格优化失败: {e}")
        raise HTTPException(status_code=500, detail=f"人格优化失败: {e}")


@router.get("/{persona_id}/history", response_model=PersonaHistoryResponse)
async def persona_history(persona_id: str):
    """获取人格的评估与优化历史"""
    if get_persona_service().get_persona(persona_id) is None:
        raise HTTPException(status_code=404, detail=f"人格不存在: {persona_id}")
    return PersonaHistoryResponse(
        persona_id=persona_id,
        history=get_persona_service().get_history(persona_id),
    )


@router.get("/{persona_id}")
async def get_persona(persona_id: str):
    persona = get_persona_service().get_persona(persona_id)
    if persona is None:
        raise HTTPException(status_code=404, detail=f"人格不存在: {persona_id}")
    return persona


@router.put("/{persona_id}")
async def update_persona(persona_id: str, request: PersonaUpdateRequest):
    persona = get_persona_service().update_persona(persona_id, request)
    if persona is None:
        raise HTTPException(status_code=404, detail=f"人格不存在: {persona_id}")
    return persona


@router.delete("/{persona_id}")
async def delete_persona(persona_id: str):
    service = get_persona_service()
    try:
        success = service.delete_persona(persona_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not success:
        raise HTTPException(status_code=404, detail=f"人格不存在: {persona_id}")
    return {"message": f"人格已删除: {persona_id}", "success": True}

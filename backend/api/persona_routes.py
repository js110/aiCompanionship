import logging
import sqlite3

from fastapi import APIRouter, HTTPException

from models.schemas import (
    ActivePersonaResponse,
    NoteRequest,
    GrowthPreview,
    PersonaCreateRequest,
    PersonaDistillRequest,
    PersonaHistoryResponse,
    PersonaListResponse,
    PersonaOptimizeRequest,
    PersonaSkill,
    PersonaUpdateRequest,
)
from services.dialects import DIALECTS
from services.memory_service import MemoryService
from services.persona_service import PersonaService, StaleProfile
from services.personality import suggest_style, GrowthError
from services.voice_service import purge_conversation_audio

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/persona", tags=["persona"])

persona_service: PersonaService | None = None
memory_service: MemoryService | None = None


def configure_persona_service(service: PersonaService, memory: MemoryService) -> None:
    global persona_service, memory_service
    memory_service = memory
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
    try:
        persona = get_persona_service().create_persona(request)
    except OSError:
        raise HTTPException(503, "保存失败，请检查后端存储空间和写入权限。") from None
    logger.info(f"创建人格: {persona.name}")
    return persona


@router.get("/active", response_model=ActivePersonaResponse)
async def get_active_persona():
    """获取当前激活的人格技能"""
    return ActivePersonaResponse(persona=get_persona_service().get_active_persona())


@router.post("/growth/preview")
async def preview_growth(request: GrowthPreview):
    """Read only the requested session. Do not write anything before approval."""
    service = get_persona_service()
    persona = service.get_persona(request.persona_id) if request.persona_id else None
    if request.persona_id is not None and not persona:
        raise HTTPException(404, "伴侣不存在")
    recent = []
    if request.conversation_id:
        if not persona or not memory_service:
            raise HTTPException(422, "请先选择伴侣。")
        recent = list(reversed(memory_service.get_conversation_history(
            request.conversation_id, limit=12, persona_id=persona.id
        )))
    current = persona.growth[-1].text if persona and persona.growth else ""
    try:
        style = await suggest_style(current, request.feedback.strip(), request.examples.strip(), recent)
    except GrowthError as e:
        raise HTTPException(503, str(e)) from None
    if persona and service.get_persona(persona.id) != persona:
        raise HTTPException(409, "伴侣设定已更改，请重新生成建议。")
    return {"style": style, "message_count": len(recent), "engine": "langmem/prompt_memory"}


@router.post("/distill", response_model=PersonaSkill)
async def distill_persona(request: PersonaDistillRequest):
    try:
        return await get_persona_service().distill_persona(request.source_text, request.persona_name)
    except GrowthError as e:
        raise HTTPException(503, str(e)) from None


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
    """兼容旧客户端，按反馈生成并直接应用说话习惯"""
    try:
        return await get_persona_service().optimize_persona(persona_id, request.feedback)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except GrowthError as e:
        raise HTTPException(503, str(e)) from None
    except StaleProfile as e:
        raise HTTPException(409, str(e)) from None


@router.get("/{persona_id}/history", response_model=PersonaHistoryResponse)
async def persona_history(persona_id: str):
    """获取人格的评估与优化历史"""
    if get_persona_service().get_persona(persona_id) is None:
        raise HTTPException(status_code=404, detail=f"人格不存在: {persona_id}")
    return PersonaHistoryResponse(
        persona_id=persona_id,
        history=get_persona_service().get_history(persona_id),
    )


@router.get("/dialects")
async def dialects():
    return [{"id": key, "name": label, "example": sample} for key, (label, sample) in DIALECTS.items()]


def journal_for(persona_id: str):
    if not get_persona_service().get_persona(persona_id):
        raise HTTPException(404, "伴侣不存在")
    if memory_service is None:
        raise HTTPException(503, "记忆服务尚未启动")
    return memory_service.journal


@router.get("/{persona_id}/sessions")
async def sessions_for_persona(persona_id: str):
    journal = journal_for(persona_id)
    from contextlib import closing
    with closing(journal.connect()) as db:
        rows = db.execute(
            """SELECT session AS session_id, COUNT(*) AS message_count,
               MAX(timestamp) AS updated_at,
               (SELECT m2.content FROM messages m2
                WHERE m2.persona=messages.persona AND m2.session=messages.session
                ORDER BY m2.id DESC LIMIT 1) AS last_message
               FROM messages WHERE persona=? GROUP BY session ORDER BY MAX(id) DESC LIMIT 50""",
            (persona_id,),
        ).fetchall()
    return [dict(row) for row in rows]


@router.get("/{persona_id}/notes")
async def read_notes(persona_id: str):
    return journal_for(persona_id).list_notes(persona_id)


@router.post("/{persona_id}/notes")
async def add_note(persona_id: str, request: NoteRequest):
    journal = journal_for(persona_id)
    if not journal.save(persona_id, request):
        raise HTTPException(409, "已经记过这件事了")
    return journal.list_notes(persona_id)


@router.put("/{persona_id}/notes/{note_id}")
async def edit_note(persona_id: str, note_id: str, request: NoteRequest):
    journal = journal_for(persona_id)
    try:
        if not journal.save(persona_id, request, note_id=note_id):
            raise HTTPException(404, "记忆不存在")
    except sqlite3.IntegrityError:
        raise HTTPException(409, "已经记过这件事了")
    return journal.list_notes(persona_id)


@router.delete("/{persona_id}/notes/{note_id}")
async def remove_note(persona_id: str, note_id: str):
    journal = journal_for(persona_id)
    if not journal.remove(persona_id, note_id):
        raise HTTPException(404, "记忆不存在")
    return journal.list_notes(persona_id)


@router.delete("/{persona_id}/memory")
async def forget_all(persona_id: str):
    journal = journal_for(persona_id)
    memory_service.clear_conversation_memories(None, persona_id)
    journal.remove(persona_id)
    purge_conversation_audio(persona_id, None)
    return {"success": True}


@router.get("/{persona_id}")
async def get_persona(persona_id: str):
    persona = get_persona_service().get_persona(persona_id)
    if persona is None:
        raise HTTPException(status_code=404, detail=f"人格不存在: {persona_id}")
    return persona


@router.put("/{persona_id}")
async def update_persona(persona_id: str, request: PersonaUpdateRequest):
    try:
        persona = get_persona_service().update_persona(persona_id, request)
    except StaleProfile as e:
        raise HTTPException(409, str(e)) from None
    except OSError:
        raise HTTPException(503, "保存失败，原设定已保留。请检查后端存储空间和写入权限。") from None
    except ValueError:
        raise HTTPException(422, "请检查伴侣设定和要保存的说话习惯。") from None
    if persona is None:
        raise HTTPException(status_code=404, detail=f"人格不存在: {persona_id}")
    return persona


@router.delete("/{persona_id}")
async def delete_persona(persona_id: str):
    service = get_persona_service()
    try:
        persona = service.get_persona(persona_id)
        if persona and not persona.is_builtin:
            await forget_all(persona_id)
        success = service.delete_persona(persona_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not success:
        raise HTTPException(status_code=404, detail=f"人格不存在: {persona_id}")
    return {"message": f"人格已删除: {persona_id}", "success": True}

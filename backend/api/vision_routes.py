import base64
import logging
import uuid

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from typing import Optional

from models.schemas import VisionChatResponse
from services.llm_service import LLMService
from services.memory_service import MemoryService
from services.persona_service import PersonaService
from config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/multimodal", tags=["multimodal"])

_vision_llm: Optional[LLMService] = None
_memory: Optional[MemoryService] = None
_persona: Optional[PersonaService] = None

MAX_IMAGE_MB = 8
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp", "image/gif"}


def configure_vision_service(
    llm_service: LLMService,
    memory_service: MemoryService,
    persona_service: PersonaService,
) -> None:
    global _vision_llm, _memory, _persona
    _vision_llm = llm_service
    _memory = memory_service
    _persona = persona_service


@router.post("/image", response_model=VisionChatResponse)
async def vision_chat(
    file: UploadFile = File(...),
    prompt: str = Form(default="请描述这张图片，并和我聊聊它"),
    conversation_id: Optional[str] = Form(default=None),
):
    """图像对话：上传图片+文字，视觉模型结合当前人格回复"""
    if not (_vision_llm and _memory):
        raise HTTPException(status_code=503, detail="Vision service not available")

    mime = (file.content_type or "").lower()
    if mime not in ALLOWED_MIME:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的图片类型: {mime}（支持 {', '.join(sorted(ALLOWED_MIME))}）",
        )

    image_bytes = await file.read()
    if len(image_bytes) > MAX_IMAGE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"图片超过{MAX_IMAGE_MB}MB限制")
    if not image_bytes:
        raise HTTPException(status_code=400, detail="空文件")

    prompt = (prompt or "").strip() or "请描述这张图片"
    conversation_id = conversation_id or f"conv_{uuid.uuid4().hex[:16]}"

    image_b64 = base64.b64encode(image_bytes).decode("ascii")

    # 注入人格系统提示词：作为前置文本合并到prompt
    persona_context = ""
    if _persona:
        try:
            persona_context = _persona.build_system_prompt()
        except Exception as e:
            logger.warning(f"读取人格失败，使用默认: {e}")
    full_prompt = (
        f"{persona_context}\n\n---\n用户上传了一张图片并说：{prompt}"
        if persona_context
        else prompt
    )

    try:
        reply = await _vision_llm.vision_chat(image_b64, mime, full_prompt)
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"视觉对话失败: {type(e).__name__}: {e}")
        raise HTTPException(status_code=502, detail=f"视觉模型调用失败: {e}")

    # 记忆沉淀（图片以摘要形式入库）
    try:
        from models.schemas import Message, MessageRole

        _memory.store_conversation(
            conversation_id,
            [
                Message(role=MessageRole.USER, content=f"[图片:{file.filename}] {prompt}"),
                Message(role=MessageRole.ASSISTANT, content=reply),
            ],
        )
    except Exception as e:
        logger.warning(f"视觉对话记忆存储失败: {e}")

    return VisionChatResponse(
        conversation_id=conversation_id,
        reply=reply,
        image_name=file.filename,
    )

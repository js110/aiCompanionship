import json
import uuid
from contextlib import aclosing
from typing import Optional

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse

from models.schemas import ConversationRequest, TTSStreamRequest
from services.llm_service import LLMService
from services.memory_service import MemoryService
from services.persona_service import PersonaService
from services.streaming_service import StreamingService
from services.voice_service import VoiceService

router = APIRouter(prefix="/stream", tags=["streaming"])
streaming_service: Optional[StreamingService] = None


def configure_streaming_service(
    llm_service: LLMService,
    memory_service: MemoryService,
    voice_service: VoiceService,
    persona_service: Optional[PersonaService] = None,
) -> None:
    global streaming_service
    streaming_service = StreamingService(llm_service, memory_service, voice_service, persona_service)


def get_streaming_service() -> StreamingService:
    if streaming_service is None:
        raise HTTPException(status_code=503, detail="Streaming service not available")
    return streaming_service


@router.websocket("/conversation")
async def websocket_stream_conversation(websocket: WebSocket):
    """WebSocket流式对话"""
    service = get_streaming_service()
    await websocket.accept()
    stream_id = str(uuid.uuid4())

    try:
        while True:
            # 接收消息
            data = await websocket.receive_text()
            message_data = json.loads(data)

            # 解析请求
            request = ConversationRequest(**message_data)

            # 开始流式处理
            async for chunk in service.stream_conversation(
                message=request.message,
                conversation_id=request.conversation_id,
                include_voice=request.voice_input,
                persona_id=request.persona_id,
                low_latency_audio=request.low_latency_audio,
            ):
                await websocket.send_text(json.dumps(chunk))

    except WebSocketDisconnect:
        print(f"WebSocket断开连接: {stream_id}")
    except Exception:
        await websocket.close(code=1011, reason="对话异常")


@router.post("/conversation/sse")
async def sse_stream_conversation(request: ConversationRequest):
    """Server-Sent Events流式对话"""
    service = get_streaming_service()

    async def event_generator():
        """事件生成器"""
        try:
            async with aclosing(
                service.stream_conversation(
                    message=request.message,
                    conversation_id=request.conversation_id,
                    include_voice=request.voice_input,
                    persona_id=request.persona_id,
                    low_latency_audio=request.low_latency_audio,
                )
            ) as events:
                async for chunk in events:
                    yield f"data: {json.dumps(chunk)}\n\n"
        except Exception as e:
            error_data = json.dumps({"type": "error", "error": str(e)})
            yield f"data: {error_data}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁用Nginx缓冲
        },
    )


@router.post("/voice")
async def stream_voice_synthesis(request: TTSStreamRequest):
    """流式语音合成：文本按句分块，逐块返回MP3字节流"""
    service = get_streaming_service()

    chunks = service.stream_voice_synthesis(**request.model_dump())
    try:
        first = await anext(chunks)
    except Exception as exc:
        raise HTTPException(503, "无法合成所选声音") from exc

    async def audio_generator():
        yield first
        async for part in chunks:
            yield part

    return StreamingResponse(audio_generator(), media_type="audio/mpeg")


@router.post("/{stream_id}/cancel")
async def cancel_stream(stream_id: str):
    """取消流式处理"""
    service = get_streaming_service()
    try:
        await service.cancel_stream(stream_id)
        return {"status": "cancelled", "stream_id": stream_id}
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Stream not found: {e}")


@router.get("/status")
async def get_streaming_status():
    """获取流式服务状态"""
    service = get_streaming_service()
    return {
        "active_streams": len(service.active_streams),
        "service_available": True,
        "supported_protocols": ["websocket", "sse"],
    }

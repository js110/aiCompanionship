from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import StreamingResponse
import json
import asyncio
from typing import Dict, Any
import uuid

from services.streaming_service import StreamingService
from models.schemas import ConversationRequest

router = APIRouter(prefix="/stream", tags=["streaming"])
streaming_service = StreamingService()

@router.websocket("/conversation")
async def websocket_stream_conversation(websocket: WebSocket):
    """WebSocket流式对话"""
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
            async for chunk in streaming_service.stream_conversation(
                message=request.message,
                conversation_id=request.conversation_id,
                include_voice=request.voice_input
            ):
                await websocket.send_text(json.dumps(chunk))
                
    except WebSocketDisconnect:
        print(f"WebSocket断开连接: {stream_id}")
    except Exception as e:
        print(f"WebSocket错误: {e}")
        await websocket.close(code=1011, reason=str(e))

@router.post("/conversation/sse")
async def sse_stream_conversation(request: ConversationRequest):
    """Server-Sent Events流式对话"""
    
    async def event_generator():
        """事件生成器"""
        try:
            async for chunk in streaming_service.stream_conversation(
                message=request.message,
                conversation_id=request.conversation_id,
                include_voice=request.voice_input
            ):
                # 格式化SSE数据
                event_data = json.dumps(chunk)
                yield f"data: {event_data}\n\n"
                
                # 添加延迟以模拟流式效果
                await asyncio.sleep(0.01)
                
        except Exception as e:
            error_data = json.dumps({
                "type": "error",
                "error": str(e)
            })
            yield f"data: {error_data}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # 禁用Nginx缓冲
        }
    )

@router.post("/voice")
async def stream_voice_synthesis(
    text: str,
    voice_model: str = "default",
    speed: float = 1.0,
    pitch: float = 1.0
):
    """流式语音合成"""
    
    async def audio_generator():
        """音频生成器"""
        try:
            async for audio_chunk in streaming_service.stream_voice_synthesis(
                text=text,
                voice_model=voice_model,
                speed=speed,
                pitch=pitch
            ):
                if audio_chunk:
                    yield audio_chunk
                    
        except Exception as e:
            print(f"语音合成流错误: {e}")
            # 返回空音频或错误信息
    
    return StreamingResponse(
        audio_generator(),
        media_type="audio/mpeg",
        headers={
            "Content-Type": "audio/mpeg",
            "Transfer-Encoding": "chunked"
        }
    )

@router.post("/stream/{stream_id}/cancel")
async def cancel_stream(stream_id: str):
    """取消流式处理"""
    try:
        await streaming_service.cancel_stream(stream_id)
        return {"status": "cancelled", "stream_id": stream_id}
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Stream not found: {e}")

@router.get("/status")
async def get_streaming_status():
    """获取流式服务状态"""
    return {
        "active_streams": len(streaming_service.active_streams),
        "service_available": True,
        "supported_protocols": ["websocket", "sse"]
    }

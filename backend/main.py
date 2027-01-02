import os

# 设置环境变量解决tokenizers多线程fork问题
os.environ['TOKENIZERS_PARALLELISM'] = 'false'

import json
import logging
import time
import uuid
from typing import List

import uvicorn
from fastapi import (
    FastAPI,
    File,
    HTTPException,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware

from fastapi.staticfiles import StaticFiles

from api.backup_routes import router as backup_router, configure_backup
from api.companion_routes import router as companion_router, configure_companion
from api.persona_routes import configure_persona_service
from api.persona_routes import router as persona_router
from api.streaming_routes import configure_streaming_service, get_streaming_service
from api.streaming_routes import router as streaming_router
from api.system_routes import router as system_router
from api.vision_routes import configure_vision_service
from api.vision_routes import router as vision_router
from api.voxcpm_routes import router as voxcpm_router
from api.doubao_routes import router as doubao_router
from config import settings
from models.schemas import (
    ConversationRequest,
    ConversationResponse,
    SystemStatus,
    VoiceCloneListResponse,
    VoiceCloneRequest,
    VoiceCloneResponse,
    VoiceRequest,
    VoiceResponse,
)
from services.auth import auth_enabled, PrivateAccess
from services.seeduplex import serve_call
from services.livekit_agent import init_livekit_agent, shutdown_livekit_agent
from services.llm_service import LLMService
from services.memory_service import MemoryService
from services.persona_service import PersonaService
from services.turn import Turn, resolve_persona
from services.voice_service import VoiceService, purge_conversation_audio
from services.voxcpm_service import VOXCPM_AVAILABLE

os.makedirs("./logs", exist_ok=True)
os.makedirs("./audio_cache", exist_ok=True)

# 配置日志
logging.basicConfig(
    level=logging.INFO if settings.debug else logging.WARNING,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),  # 输出到控制台
        logging.FileHandler('./logs/app.log')  # 输出到文件
    ]
)
logger = logging.getLogger(__name__)

app = FastAPI(title="AI Companion API", version="2.0.0")

app.add_middleware(PrivateAccess)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载静态文件
app.mount("/audio", StaticFiles(directory="./audio_cache"), name="audio")
app.include_router(streaming_router)
app.include_router(persona_router)
app.include_router(backup_router)
app.include_router(companion_router)
app.include_router(voxcpm_router)
app.include_router(doubao_router)
app.include_router(system_router)
app.include_router(vision_router)

# 全局服务实例
llm_service = None
memory_service = None
voice_service = None
persona_service = None
start_time = time.time()

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            
    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)
        
    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)

manager = ConnectionManager()

@app.on_event("startup")
async def startup_event():
    """启动时初始化服务"""
    global llm_service, memory_service, voice_service, persona_service
    logger.info("Starting AI Companion API v2.0...")
    
    if settings.require_access_token and not auth_enabled():
        raise RuntimeError("私有服务必须配置 ACCESS_TOKEN")
    # 初始化服务
    llm_service = LLMService()
    memory_service = MemoryService()
    voice_service = VoiceService()
    persona_service = PersonaService()
    persona_service.initialize_sessions(memory_service.journal)
    configure_streaming_service(llm_service, memory_service, voice_service, persona_service)
    configure_persona_service(persona_service, memory_service)
    configure_backup(persona_service, memory_service)
    configure_companion(persona_service, memory_service)
    configure_vision_service(llm_service, memory_service, persona_service)
    
    # 初始化LiveKit Agent（如果配置了API密钥）
    await init_livekit_agent(llm_service, memory_service, voice_service)
    
    logger.info("Services initialized successfully")

@app.on_event("shutdown")
async def shutdown_event():
    """关闭时清理资源"""
    logger.info("Shutting down AI Companion API...")
    
    # 关闭LiveKit Agent
    await shutdown_livekit_agent()
    
    if llm_service:
        await llm_service.close()
    if voice_service:
        await voice_service.close()
    
    logger.info("Services cleaned up successfully")

@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "AI Companion API v2.0 - Real-time Voice Chat",
        "version": "2.0.0",
        "status": "running",
        "features": [
            "Seeduplex S2S voice calls",
            "Reference voices (VoxCPM2 / Noiz.ai)",
            "Per-persona memory and dialects",
            "LiveKit (experimental)"
        ]
    }

@app.get("/health")
async def health_check():
    """健康检查"""
    uptime = time.time() - start_time
    return SystemStatus(
        status="healthy",
        llm_available=bool(llm_service and llm_service.available),
        tts_available=bool(voice_service and (voice_service.default_tts_available or settings.noiz_api_key or VOXCPM_AVAILABLE)),
        stt_available=bool(voice_service and voice_service.stt_available),
        s2s_configured=bool((settings.doubao_api_key or "").strip()),
        memory_available=memory_service is not None,
        auth_required=auth_enabled(),
        uptime=uptime
    )

@app.post("/api/conversation", response_model=ConversationResponse)
async def create_conversation(request: ConversationRequest):
    """创建新的对话"""
    if not llm_service:
        raise HTTPException(status_code=503, detail="LLM service not available")
    
    conversation_id = request.conversation_id or str(uuid.uuid4())
    
    if not llm_service.available:
        raise HTTPException(503, "请先配置对话模型 DEEPSEEK_API_KEY")
    turn = Turn.begin(persona_service, memory_service, request.persona_id, conversation_id, request.message)
    try:
        response_text = "".join([chunk async for chunk in llm_service.chat_completion(
            turn.messages, stream=request.stream
        )])
        if not response_text.strip():
            raise ValueError("empty response")
    except Exception as exc:
        logger.warning("对话模型不可用 (%s)", type(exc).__name__)
        raise HTTPException(502, "对话模型没有返回有效内容，请检查模型和密钥") from exc

    remembered = turn.finish(memory_service, response_text)
    audio_url = audio_error = None
    if request.voice_input:
        try:
            audio_url = (await voice_service.text_to_speech(turn.voice(response_text))).audio_url
        except Exception as exc:
            logger.warning("语音合成失败 (%s)", type(exc).__name__)
            audio_error = "已保留文字回复，所选声音暂时无法合成，请在声音设置中试听。"

    return ConversationResponse(
        conversation_id=conversation_id, message=response_text, audio_url=audio_url,
        remembered=remembered, audio_error=audio_error,
    )


@app.post("/api/tts", response_model=VoiceResponse)
async def text_to_speech(request: VoiceRequest):
    """文本转语音"""
    if not voice_service:
        raise HTTPException(503, "语音服务尚未启动")
    try:
        return await voice_service.text_to_speech(request)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(400, "音色或文本无效，请检查样本及转写") from exc
    except Exception as exc:
        raise HTTPException(503, "语音合成失败，请检查音色、模型依赖和密钥") from exc


@app.post("/api/stt")
async def speech_to_text(file: UploadFile = File(...)):
    audio = await file.read(8_000_001)
    if not audio or len(audio) > 8_000_000:
        raise HTTPException(400, "请提供 8 MB 以内的录音")
    try:
        return {"text": await voice_service.speech_to_text(audio)}
    except Exception as exc:
        raise HTTPException(503, "语音识别不可用，请检查所选语音服务配置和音频格式") from exc


@app.get("/api/memories/{conversation_id}")
async def get_conversation_memories(conversation_id: str, persona_id: str | None = None):
    """获取对话记忆"""
    if not memory_service:
        raise HTTPException(status_code=503, detail="Memory service not available")
    
    history = memory_service.get_conversation_history(conversation_id, persona_id=resolve_persona(persona_service, persona_id).id)
    return {
        "conversation_id": conversation_id,
        "memories": history,
        "count": len(history)
    }

@app.delete("/api/memories/{conversation_id}")
async def clear_conversation_memories(conversation_id: str, persona_id: str | None = None):
    """清除对话记忆"""
    if not memory_service:
        raise HTTPException(status_code=503, detail="Memory service not available")
    
    profile = resolve_persona(persona_service, persona_id)
    memory_service.clear_conversation_memories(conversation_id, profile.id)
    purge_conversation_audio(profile.id, conversation_id)
    return {"message": f"Memories cleared for conversation: {conversation_id}"}

@app.get("/api/statistics")
async def get_statistics():
    """获取系统统计信息"""
    stats = {}
    
    if memory_service:
        stats["memory"] = memory_service.get_statistics()
    
    return stats

# ==================== 语音克隆API（仅Noiz.ai） ====================

@app.post("/api/voice-clone", response_model=VoiceCloneResponse)
async def create_voice_clone(request: VoiceCloneRequest):
    """创建语音克隆（Noiz.ai）"""
    if not request.authorized:
        raise HTTPException(403, "请确认拥有声音使用授权")
    
    try:
        # 解码base64音频数据
        import base64
        try:
            audio_data = base64.b64decode(request.audio_data, validate=True)
            logger.info(f"解码音频数据，大小: {len(audio_data)} bytes")
        except Exception as e:
            logger.error(f"解码base64音频数据失败: {e}")
            raise HTTPException(status_code=400, detail=f"音频数据格式错误: {str(e)}")
        
        # 使用Noiz.ai
        from services.noiz_voice_clone_service import NoizVoiceCloneService
        
        clone_service = NoizVoiceCloneService()
        
        try:
            # 转换音频格式
            converted_audio = await clone_service.convert_audio_for_cloning(audio_data)
            
            # 分析音频
            analysis = await clone_service.analyze_audio_for_cloning(converted_audio)
            if not analysis.get("recommended", False):
                logger.warning(f"音频可能不适合克隆: {analysis}")
            
            # 创建语音克隆
            clone_info = await clone_service.create_voice_clone(
                audio_data=converted_audio,
                voice_name=request.voice_name,
                description=request.description or ""
            )
            
        finally:
            await clone_service.close()
        
        if not clone_info:
            raise HTTPException(status_code=500, detail="创建Noiz.ai语音克隆失败")
        
        logger.info(f"语音克隆创建成功: {clone_info['voice_id']}")
        
        return VoiceCloneResponse(
            voice_id="noiz_" + clone_info["voice_id"].removeprefix("noiz_"),
            name=clone_info["name"],
            description=clone_info["description"],
            created_at=clone_info.get("created_at", ""),
            status=clone_info["status"],
            provider=clone_info["provider"]
        )
            
    except ImportError as e:
        logger.error(f"声音克隆服务未找到: {e}")
        raise HTTPException(status_code=501, detail=f"语音克隆功能未实现: {str(e)}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"创建语音克隆失败: {type(e).__name__}: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"创建语音克隆失败: {str(e)}")

@app.get("/api/voice-clone", response_model=VoiceCloneListResponse)
async def list_voice_clones():
    """列出语音克隆（Noiz.ai）"""
    logger.info("列出语音克隆")
    
    voice_responses = []
    
    try:
        from services.noiz_voice_clone_service import NoizVoiceCloneService
        
        noiz_clone_service = NoizVoiceCloneService()
        
        try:
            voices = await noiz_clone_service.list_cloned_voices()
            for voice in voices:
                voice["provider"] = voice.get("provider", "Noiz.ai")
                # 添加前缀以区分
                if "voice_id" in voice and not voice["voice_id"].startswith("noiz_"):
                    voice["voice_id"] = f"noiz_{voice['voice_id']}"
                
                voice_responses.append(VoiceCloneResponse(
                    voice_id=voice["voice_id"],
                    name=voice["name"],
                    description=voice.get("description", ""),
                    created_at=voice.get("created_at", ""),
                    status=voice.get("status", "active"),
                    provider=voice.get("provider", "Noiz.ai")
                ))
            
            logger.info(f"获取到 {len(voices)} 个Noiz.ai克隆声音")
        finally:
            await noiz_clone_service.close()
    except ImportError:
        logger.warning("NoizVoiceCloneService未找到，跳过Noiz.ai克隆声音")
    except Exception as e:
        logger.error(f"获取Noiz.ai克隆声音失败: {e}")
    
    logger.info(f"总共列出 {len(voice_responses)} 个克隆声音")
    return VoiceCloneListResponse(voices=voice_responses)

@app.delete("/api/voice-clone/{voice_id}")
async def delete_voice_clone(voice_id: str):
    """删除语音克隆（Noiz.ai）"""
    logger.info(f"删除语音克隆: {voice_id}")
    
    try:
        from services.noiz_voice_clone_service import NoizVoiceCloneService
        
        clone_service = NoizVoiceCloneService()
        
        # 去掉前缀
        actual_voice_id = voice_id.replace("noiz_", "") if voice_id.startswith("noiz_") else voice_id
        
        try:
            success = await clone_service.delete_cloned_voice(actual_voice_id)
            
            if not success:
                raise HTTPException(status_code=404, detail=f"语音克隆不存在: {voice_id}")
            
            return {"message": f"Noiz.ai语音克隆已删除: {voice_id}", "success": True}
            
        finally:
            await clone_service.close()
            
    except ImportError as e:
        logger.error(f"声音克隆服务未找到: {e}")
        raise HTTPException(status_code=501, detail=f"语音克隆功能未实现: {str(e)}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除语音克隆失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除语音克隆失败: {str(e)}")

@app.get("/api/voice-clone/{voice_id}", response_model=VoiceCloneResponse)
async def get_voice_clone_info(voice_id: str):
    """获取语音克隆详细信息（Noiz.ai）"""
    logger.info(f"获取语音克隆信息: {voice_id}")
    
    try:
        from services.noiz_voice_clone_service import NoizVoiceCloneService
        
        clone_service = NoizVoiceCloneService()
        
        # 去掉前缀
        actual_voice_id = voice_id.replace("noiz_", "") if voice_id.startswith("noiz_") else voice_id
        
        try:
            voice_info = await clone_service.get_voice_clone_info(actual_voice_id)
            
            if not voice_info:
                raise HTTPException(status_code=404, detail=f"语音克隆不存在: {voice_id}")
            
            # 确保voice_id包含前缀
            if not voice_info["voice_id"].startswith("noiz_"):
                voice_info["voice_id"] = f"noiz_{voice_info['voice_id']}"
            
            return VoiceCloneResponse(
                voice_id=voice_info["voice_id"],
                name=voice_info["name"],
                description=voice_info.get("description", ""),
                created_at=voice_info.get("created_at", ""),
                status=voice_info.get("status", "active"),
                provider=voice_info.get("provider", "Noiz.ai")
            )
            
        finally:
            await clone_service.close()
            
    except ImportError as e:
        logger.error(f"声音克隆服务未找到: {e}")
        raise HTTPException(status_code=501, detail=f"语音克隆功能未实现: {str(e)}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取语音克隆信息失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取语音克隆信息失败: {str(e)}")

@app.post("/api/voice-clone/{voice_id}/analyze")
async def analyze_voice_clone_audio(file: UploadFile = File(...)):
    """分析音频是否适合语音克隆（Noiz.ai）"""
    logger.info(f"分析音频是否适合语音克隆，文件名: {file.filename}")
    
    try:
        audio_data = await file.read()
        logger.info(f"读取音频数据，大小: {len(audio_data)} bytes")
        
        from services.noiz_voice_clone_service import NoizVoiceCloneService
        clone_service = NoizVoiceCloneService()
        
        try:
            # 转换音频格式
            converted_audio = await clone_service.convert_audio_for_cloning(audio_data)
            
            # 分析音频
            analysis = await clone_service.analyze_audio_for_cloning(converted_audio)
            
            return analysis
            
        finally:
            await clone_service.close()
            
    except ImportError as e:
        logger.error(f"声音克隆服务未找到: {e}")
        raise HTTPException(status_code=501, detail=f"语音克隆功能未实现: {str(e)}")
    except Exception as e:
        logger.error(f"分析音频失败: {e}")
        raise HTTPException(status_code=500, detail=f"分析音频失败: {str(e)}")

# ==================== WebSocket API ====================

@app.websocket("/ws/s2s")
async def s2s_call(websocket: WebSocket):
    await serve_call(websocket, persona_service, memory_service)


@app.websocket("/ws/conversation")
async def websocket_conversation(websocket: WebSocket):
    """WebSocket实时对话"""
    await manager.connect(websocket)
    conversation_id = str(uuid.uuid4())
    
    try:
        while True:
            # 接收消息
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            # 处理对话请求
            request = ConversationRequest(**message_data)
            request.conversation_id = request.conversation_id or conversation_id
            if request.stream:
                async for event in get_streaming_service().stream_conversation(
                    request.message, request.conversation_id, request.voice_input, request.persona_id, request.low_latency_audio
                ):
                    if event["type"] == "text_chunk":
                        event["type"] = "chunk"
                    await websocket.send_json(event)
            else:
                response = await create_conversation(request)
                await websocket.send_text(response.model_dump_json())

    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info(f"WebSocket disconnected: {conversation_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await websocket.close()

if __name__ == "__main__":
    print(f"Starting AI Companion API v2.0 on port {settings.port}...")
    print(f"Debug mode: {settings.debug}")
    print(f"CORS origins: {settings.cors_origins}")
    
    uvicorn.run(
        "main:app",
        host=os.getenv("BIND_HOST", "127.0.0.1"),
        port=settings.port,
        reload=settings.debug,
        log_level="info" if settings.debug else "warning"
    )

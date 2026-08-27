import asyncio
import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

try:
    from livekit import rtc, agents
    from livekit.agents import AutoSubscribe, JobContext, WorkerOptions

    LIVEKIT_AVAILABLE = True
except ImportError:
    rtc = None
    agents = None
    AutoSubscribe = None
    JobContext = None
    WorkerOptions = None
    LIVEKIT_AVAILABLE = False
    logger.info("livekit 未安装，实时语音Agent功能不可用（其他功能不受影响）")


class VoiceAgent:
    """实时语音对话Agent - 基于LiveKit"""
    
    def __init__(self, llm_service, memory_service, voice_service):
        self.llm_service = llm_service
        self.memory_service = memory_service
        self.voice_service = voice_service
        self.worker = None
        
    async def start(self, livekit_url: str, api_key: str, api_secret: str):
        """启动LiveKit Agent"""
        logger.info("启动LiveKit语音Agent...")
        
        # 创建Agent Worker
        self.worker = agents.Worker(
            entrypoint_fnc=self._entrypoint,
            worker_options=WorkerOptions(
                entrypoint_fnc=self._entrypoint,
            )
        )
        
        # 启动Worker
        await self.worker.start(
            url=livekit_url,
            api_key=api_key,
            api_secret=api_secret
        )
        
        logger.info("LiveKit语音Agent已启动")
    
    async def _entrypoint(self, ctx: JobContext):
        """Agent入口点"""
        logger.info(f"Agent已连接到房间: {ctx.room.name}")
        
        # 连接到房间
        await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
        
        # 创建音频流处理器
        audio_stream = rtc.AudioStream()
        
        # 订阅音频轨道
        @ctx.room.on("track_subscribed")
        def on_track_subscribed(track: rtc.Track, publication: rtc.RemoteTrackPublication, participant: rtc.RemoteParticipant):
            if track.kind == rtc.TrackKind.KIND_AUDIO:
                logger.info(f"订阅音频轨道: {track.sid}")
                audio_stream.subscribe(track)
        
        # 处理音频流
        async for event in audio_stream:
            audio_frame = event.frame
            # 这里可以集成STT处理
            # 暂时使用占位符
            logger.debug(f"收到音频帧: {len(audio_frame.data)} bytes")
        
        # 发送欢迎消息
        welcome_text = "你好！我是你的AI陪伴助手。你现在可以和我实时语音对话了。"
        await self._speak(ctx, welcome_text)
    
    async def _speak(self, ctx: JobContext, text: str):
        """语音合成并发送"""
        try:
            # 使用voice_service生成语音
            from models.schemas import VoiceRequest
            voice_request = VoiceRequest(text=text)
            voice_response = await self.voice_service.text_to_speech(voice_request)
            
            if voice_response.audio_url:
                # 从URL读取音频数据
                audio_data = await self._download_audio(voice_response.audio_url)
                if audio_data:
                    # 创建音频源并发送
                    audio_source = rtc.AudioSource(
                        sample_rate=16000,
                        num_channels=1,
                        samples_per_channel=1600  # 100ms
                    )
                    
                    # 将音频数据转换为帧并发送
                    # 这里需要根据实际音频格式处理
                    logger.info(f"发送语音回复: {len(audio_data)} bytes")
                    
        except Exception as e:
            logger.error(f"语音合成失败: {e}")
    
    async def _download_audio(self, audio_url: str) -> Optional[bytes]:
        """下载音频文件"""
        import httpx
        
        try:
            # 构建完整URL
            if audio_url.startswith("/"):
                base_url = os.getenv("BACKEND_URL", "http://localhost:8000")
                audio_url = f"{base_url}{audio_url}"
            
            async with httpx.AsyncClient() as client:
                response = await client.get(audio_url)
                if response.status_code == 200:
                    return response.content
        except Exception as e:
            logger.error(f"下载音频失败: {e}")
        
        return None
    
    async def stop(self):
        """停止Agent"""
        if self.worker:
            await self.worker.stop()
            logger.info("LiveKit语音Agent已停止")

# LiveKit配置
LIVEKIT_URL = os.getenv("LIVEKIT_URL", "ws://localhost:7880")
LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY", "")
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET", "")

# 全局Agent实例
voice_agent: Optional[VoiceAgent] = None

async def init_livekit_agent(llm_service, memory_service, voice_service):
    """初始化LiveKit Agent"""
    global voice_agent
    
    if not LIVEKIT_AVAILABLE:
        logger.info("livekit 未安装，跳过LiveKit Agent初始化")
        return
    
    if not LIVEKIT_API_KEY or not LIVEKIT_API_SECRET:
        logger.warning("LiveKit API密钥未配置，跳过LiveKit Agent初始化")
        return
    
    try:
        voice_agent = VoiceAgent(llm_service, memory_service, voice_service)
        await voice_agent.start(LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
        logger.info("LiveKit Agent初始化成功")
    except Exception as e:
        logger.error(f"LiveKit Agent初始化失败: {e}")

async def shutdown_livekit_agent():
    """关闭LiveKit Agent"""
    global voice_agent
    
    if voice_agent:
        await voice_agent.stop()
        voice_agent = None

import os
from typing import List, Literal, Optional

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(ENV_FILE, override=False)

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        extra='ignore'
    )
    
    # LLM API配置
    deepseek_api_key: Optional[str] = None
    deepseek_api_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-flash"
    zhipu_api_key: Optional[str] = None
    
    # Full-duplex calls use a server-side Volcengine Speech API key.
    doubao_api_key: Optional[str] = None

    # 语音API配置
    mimo_api_key: Optional[str] = None
    mimo_api_base_url: str = "https://api.xiaomimimo.com/v1"
    mimo_asr_model: str = "mimo-v2.5-asr"
    mimo_tts_model: str = "mimo-v2.5-tts"
    mimo_tts_voice: str = "mimo_default"
    noiz_api_key: Optional[str] = None
    noiz_api_base_url: str = "https://api.noiz.ai/v1"
    
    # Opt-in cloud voice providers. Existing defaults remain unchanged.
    voice_stt_provider: Literal["auto", "deepgram", "assemblyai"] = "auto"
    voice_tts_provider: Literal["auto", "deepgram"] = "auto"
    deepgram_api_key: Optional[str] = None
    deepgram_stt_model: str = "nova-3"
    deepgram_stt_language: str = "multi"
    deepgram_tts_model: str = "flux-wenjing-zh"
    assemblyai_api_key: Optional[str] = None
    assemblyai_stt_model: str = "assemblyai-stt-3-7"

    # LiveKit配置（可选）
    livekit_url: str = "ws://localhost:7880"
    livekit_api_key: Optional[str] = None
    livekit_api_secret: Optional[str] = None
    
    memory_db: str = "./data/memory.sqlite3"
    vector_memory: bool = False
    # 数据库配置
    redis_url: str = "redis://localhost:6379/0"
    chroma_persist_directory: str = "./chroma_db"
    
    # 应用配置
    debug: bool = True
    port: int = 8000
    access_token: Optional[str] = None
    require_access_token: bool = False
    cors_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:5173,http://127.0.0.1:5173,"
        "capacitor://localhost,http://localhost,https://localhost"
    )
    
    # 声音克隆配置
    voxcpm_model_id: str = "openbmb/VoxCPM2"
    
    # 模型配置
    embedding_model: str = "all-MiniLM-L6-v2"  # 更小的模型
    max_conversation_history: int = 20
    vector_search_top_k: int = 5
    
    @property
    def cors_origins_list(self) -> List[str]:
        """将CORS origins字符串转换为列表"""
        if isinstance(self.cors_origins, str):
            return [origin.strip() for origin in self.cors_origins.split(",")]
        return self.cors_origins

settings = Settings()

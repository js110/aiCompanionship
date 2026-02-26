import os
from typing import Optional, List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

import os
from dotenv import load_dotenv

# 强制重新加载.env文件
load_dotenv(override=True)

# 调试：打印加载的环境变量
print(f"[DEBUG] 加载.env文件后，BAIDU_SPEECH_API_KEY: {os.getenv('BAIDU_SPEECH_API_KEY')}")
print(f"[DEBUG] 加载.env文件后，BAIDU_SPEECH_SECRET_KEY: {os.getenv('BAIDU_SPEECH_SECRET_KEY')}")

# 调试：直接读取.env文件内容
env_path = os.path.join(os.path.dirname(__file__), '.env')
if os.path.exists(env_path):
    with open(env_path, 'r') as f:
        content = f.read()
        if 'BAIDU_SPEECH_API_KEY' in content:
            print(f"[DEBUG] .env文件包含BAIDU_SPEECH_API_KEY")
        if '6DPccp92htkpgeotq2r8G876' in content:
            print(f"[DEBUG] .env文件包含正确的API Key")

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra='ignore'
    )
    
    # LLM API配置
    zhipu_api_key: Optional[str] = None
    baidu_api_key: Optional[str] = None
    baidu_secret_key: Optional[str] = None
    aliyun_access_key_id: Optional[str] = None
    aliyun_access_key_secret: Optional[str] = None
    
    # 语音API配置
    baidu_speech_api_key: Optional[str] = None
    baidu_speech_secret_key: Optional[str] = None
    aliyun_tts_app_key: Optional[str] = None
    noiz_api_key: Optional[str] = None
    noiz_api_base_url: str = "https://api.noiz.ai/v1"
    minimax_api_key: Optional[str] = None
    
    # 豆包语音配置
    doubao_app_id: Optional[str] = None
    doubao_access_token: Optional[str] = None
    doubao_resource_id: str = "seed-tts-2.0"
    
    # 数据库配置
    redis_url: str = "redis://localhost:6379/0"
    chroma_persist_directory: str = "./chroma_db"
    
    # 应用配置
    debug: bool = True
    port: int = 8000
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    
    # 声音克隆配置
    voice_clone_enabled: bool = False
    default_voice_model: str = "aliyun_standard"
    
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
import httpx
import json
import time
from typing import List, Dict, Any, Optional, AsyncGenerator
from models.schemas import Message, LLMProvider, LLMConfig
from config import settings
import logging

logger = logging.getLogger(__name__)

class LLMService:
    def __init__(self, config: LLMConfig = None):
        self.config = config or LLMConfig()
        self.client = httpx.AsyncClient(timeout=30.0)
        
    async def chat_completion(
        self, 
        messages: List[Message], 
        stream: bool = False
    ) -> AsyncGenerator[str, None]:
        """调用LLM API进行对话"""
        if self.config.provider == LLMProvider.ZHIPU:
            async for chunk in self._call_zhipu(messages, stream):
                yield chunk
        elif self.config.provider == LLMProvider.BAIDU:
            async for chunk in self._call_baidu(messages, stream):
                yield chunk
        elif self.config.provider == LLMProvider.ALIYUN:
            async for chunk in self._call_aliyun(messages, stream):
                yield chunk
        else:
            raise ValueError(f"Unsupported LLM provider: {self.config.provider}")
    
    async def _call_zhipu(self, messages: List[Message], stream: bool) -> AsyncGenerator[str, None]:
        """调用智谱AI API"""
        if not settings.zhipu_api_key:
            raise ValueError("ZHIPU_API_KEY not configured")
            
        url = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.zhipu_api_key}",
            "Content-Type": "application/json"
        }
        
        formatted_messages = [
            {"role": msg.role.value, "content": msg.content}
            for msg in messages
        ]
        
        data = {
            "model": self.config.model,
            "messages": formatted_messages,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "stream": stream
        }
        
        try:
            if stream:
                async with self.client.stream("POST", url, headers=headers, json=data) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            chunk = line[6:]
                            if chunk.strip() == "[DONE]":
                                break
                            try:
                                chunk_data = json.loads(chunk)
                                if "choices" in chunk_data and chunk_data["choices"]:
                                    delta = chunk_data["choices"][0].get("delta", {})
                                    if "content" in delta:
                                        yield delta["content"]
                            except json.JSONDecodeError:
                                continue
            else:
                response = await self.client.post(url, headers=headers, json=data)
                response.raise_for_status()
                result = response.json()
                if "choices" in result and result["choices"]:
                    yield result["choices"][0]["message"]["content"]
                    
        except Exception as e:
            logger.error(f"Zhipu API error: {e}")
            raise
    
    async def _call_baidu(self, messages: List[Message], stream: bool) -> AsyncGenerator[str, None]:
        """调用百度文心一言API"""
        if not settings.baidu_api_key or not settings.baidu_secret_key:
            raise ValueError("BAIDU_API_KEY or BAIDU_SECRET_KEY not configured")
            
        # 获取access token
        token_url = f"https://aip.baidubce.com/oauth/2.0/token"
        token_params = {
            "grant_type": "client_credentials",
            "client_id": settings.baidu_api_key,
            "client_secret": settings.baidu_secret_key
        }
        
        try:
            token_resp = await self.client.post(token_url, params=token_params)
            token_resp.raise_for_status()
            token_data = token_resp.json()
            access_token = token_data.get("access_token")
            
            if not access_token:
                raise ValueError("Failed to get access token")
                
            url = f"https://aip.baidubce.com/rpc/2.0/ai_custom/v1/wenxinworkshop/chat/completions"
            
            formatted_messages = [
                {"role": msg.role.value, "content": msg.content}
                for msg in messages
            ]
            
            data = {
                "messages": formatted_messages,
                "temperature": self.config.temperature,
                "max_output_tokens": self.config.max_tokens,
                "stream": stream
            }
            
            params = {"access_token": access_token}
            
            if stream:
                # 百度流式API调用
                async with self.client.stream("POST", url, params=params, json=data) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            chunk = line[6:]
                            try:
                                chunk_data = json.loads(chunk)
                                if "result" in chunk_data:
                                    yield chunk_data["result"]
                            except json.JSONDecodeError:
                                continue
            else:
                response = await self.client.post(url, params=params, json=data)
                response.raise_for_status()
                result = response.json()
                if "result" in result:
                    yield result["result"]
                    
        except Exception as e:
            logger.error(f"Baidu API error: {e}")
            raise
    
    async def _call_aliyun(self, messages: List[Message], stream: bool) -> AsyncGenerator[str, None]:
        """调用阿里通义千问API"""
        if not settings.aliyun_access_key_id or not settings.aliyun_access_key_secret:
            raise ValueError("ALIYUN_ACCESS_KEY_ID or ALIYUN_ACCESS_KEY_SECRET not configured")
            
        # 阿里云API调用逻辑
        # 这里需要实现阿里云API的具体调用
        # 暂时返回模拟数据
        yield "这是来自阿里通义千问的回复（模拟）。请配置阿里云API密钥以使用完整功能。"
    
    async def close(self):
        await self.client.aclose()
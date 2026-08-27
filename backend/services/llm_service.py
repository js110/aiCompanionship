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
        self.config = config or LLMConfig(model=settings.deepseek_model)
        self.client = httpx.AsyncClient(timeout=30.0)

    @property
    def available(self) -> bool:
        if self.config.provider == LLMProvider.DEEPSEEK:
            return bool(settings.deepseek_api_key)
        if self.config.provider == LLMProvider.ZHIPU:
            return bool(settings.zhipu_api_key)
        return False
        
    async def chat_completion(
        self, 
        messages: List[Message], 
        stream: bool = False
    ) -> AsyncGenerator[str, None]:
        """调用LLM API进行对话"""
        if self.config.provider == LLMProvider.DEEPSEEK:
            async for chunk in self._call_deepseek(messages, stream):
                yield chunk
        elif self.config.provider == LLMProvider.ZHIPU:
            async for chunk in self._call_zhipu(messages, stream):
                yield chunk
        else:
            raise ValueError(f"Unsupported LLM provider: {self.config.provider}")

    async def _call_deepseek(
        self,
        messages: List[Message],
        stream: bool,
    ) -> AsyncGenerator[str, None]:
        """调用 DeepSeek OpenAI 兼容的 Chat Completions API。"""
        if not settings.deepseek_api_key:
            raise ValueError("DEEPSEEK_API_KEY not configured")

        url = f"{settings.deepseek_api_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.deepseek_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.config.model,
            "messages": [
                {"role": message.role.value, "content": message.content}
                for message in messages
            ],
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "stream": stream,
        }

        try:
            if stream:
                async with self.client.stream("POST", url, headers=headers, json=payload) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        data = line[6:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            event = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        choices = event.get("choices") or []
                        if choices:
                            content = choices[0].get("delta", {}).get("content")
                            if content:
                                yield content
            else:
                response = await self.client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                result = response.json()
                choices = result.get("choices") or []
                if not choices:
                    raise ValueError("DeepSeek response did not contain choices")
                content = choices[0].get("message", {}).get("content")
                if not content:
                    raise ValueError("DeepSeek response did not contain message content")
                yield content
        except Exception as error:
            logger.error("DeepSeek API error: %s", error)
            raise
    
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
    
    async def vision_chat(
        self,
        image_base64: str,
        media_type: str,
        prompt: str,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        """带图像输入的对话（OpenAI兼容vision格式，走DeepSeek视觉模型）。

        media_type 例如 "image/jpeg"、"image/png"。
        history 可选：此前对话的消息列表（纯文本）。
        """
        if not settings.deepseek_api_key:
            raise ValueError("DEEPSEEK_API_KEY not configured")

        url = f"{settings.deepseek_api_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.deepseek_api_key}",
            "Content-Type": "application/json",
        }

        messages: List[Dict[str, Any]] = []
        if self.config.provider == LLMProvider.DEEPSEEK:
            pass  # 模型名由config.model决定（deepseek-v4-flash-vision-exp）
        if history:
            messages.extend(history)
        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{media_type};base64,{image_base64}"},
                    },
                ],
            }
        )

        payload = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "stream": False,
        }

        try:
            response = await self.client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            result = response.json()
            choices = result.get("choices") or []
            if not choices:
                raise ValueError("Vision response did not contain choices")
            content = choices[0].get("message", {}).get("content")
            if not content:
                raise ValueError("Vision response did not contain content")
            return content
        except Exception as error:
            logger.error("Vision API error: %s", error)
            raise

    async def close(self):
        await self.client.aclose()

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

import main
from config import settings
from models.schemas import ConversationRequest, Message, MessageRole
from services.llm_service import LLMService
from services.memory_service import MemoryService
from services.persona_service import PersonaService


class FakeLLMService:
    available = True

    async def chat_completion(self, messages, stream=False):
        user_message = next(message.content for message in reversed(messages) if message.role == MessageRole.USER)
        yield f"收到：{user_message}"

    async def close(self):
        return None


class IsolatedMemoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.enterContext(patch.object(settings, "memory_db", str(self.tmp / "memory.sqlite3")))
        self.enterContext(patch.object(settings, "vector_memory", False))
        self.enterContext(patch.object(main, "PersonaService", lambda: PersonaService(self.tmp / "personas.json")))


class ApiSmokeTests(IsolatedMemoryTest):
    def test_conversation_and_memory_round_trip(self):
        with patch.object(main, "LLMService", FakeLLMService), TestClient(main.app) as client:
            response = client.post(
                "/api/conversation",
                json={"message": "今天心情不错", "conversation_id": "test-conversation"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["message"], "收到：今天心情不错")

            memories = client.get("/api/memories/test-conversation")
            self.assertEqual(memories.status_code, 200)
            self.assertEqual(memories.json()["count"], 2)

    def test_health_endpoint(self):
        with patch.object(main, "LLMService", FakeLLMService), TestClient(main.app) as client:
            response = client.get("/health")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["status"], "healthy")


class MemoryFallbackTests(IsolatedMemoryTest):
    def test_fallback_memory_is_scoped_by_conversation(self):
        service = MemoryService()
        service.embedding_enabled = False
        service.collection = None
        service.store_conversation(
            "conversation-a",
            [Message(role=MessageRole.USER, content="喜欢咖啡")],
        )
        service.store_conversation(
            "conversation-b",
            [Message(role=MessageRole.USER, content="喜欢红茶")],
        )

        results = service.search_similar_memories("咖啡", conversation_id="conversation-a")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].text, "喜欢咖啡")


class SchemaTests(unittest.TestCase):
    def test_conversation_rejects_blank_message(self):
        with self.assertRaises(ValueError):
            ConversationRequest(message="")


class DeepSeekServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_non_streaming_chat_completion(self):
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.path, "/chat/completions")
            self.assertEqual(request.headers["authorization"], "Bearer test-key")
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "测试回复"}}]},
            )

        service = LLMService()
        await service.client.aclose()
        service.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))

        with patch("services.llm_service.settings.deepseek_api_key", "test-key"):
            chunks = [
                chunk
                async for chunk in service.chat_completion(
                    [Message(role=MessageRole.USER, content="你好")],
                    stream=False,
                )
            ]

        await service.close()
        self.assertEqual(chunks, ["测试回复"])

    async def test_streaming_chat_completion(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                text=(
                    'data: {"choices":[{"delta":{"content":"你"}}]}\n\n'
                    'data: {"choices":[{"delta":{"content":"好"}}]}\n\n'
                    'data: [DONE]\n\n'
                ),
                headers={"content-type": "text/event-stream"},
            )

        service = LLMService()
        await service.client.aclose()
        service.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))

        with patch("services.llm_service.settings.deepseek_api_key", "test-key"):
            chunks = [
                chunk
                async for chunk in service.chat_completion(
                    [Message(role=MessageRole.USER, content="你好")],
                    stream=True,
                )
            ]

        await service.close()
        self.assertEqual(chunks, ["你", "好"])


if __name__ == "__main__":
    unittest.main()

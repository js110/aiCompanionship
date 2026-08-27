import base64
import json
import unittest
from unittest.mock import patch

import httpx

from services.mimo_voice_service import MimoVoiceService


class MimoVoiceServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_speech_recognition_uses_official_payload(self):
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.path, "/v1/chat/completions")
            self.assertEqual(request.headers["api-key"], "test-key")
            payload = json.loads(request.content)
            self.assertEqual(payload["model"], "mimo-v2.5-asr")
            self.assertEqual(payload["asr_options"], {"language": "auto"})
            audio = payload["messages"][0]["content"][0]
            self.assertEqual(audio["type"], "input_audio")
            self.assertTrue(audio["input_audio"]["data"].startswith("data:audio/wav;base64,"))
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "你好，小伴。"}}]},
            )

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        service = MimoVoiceService(client=client)
        with patch("services.mimo_voice_service.settings.mimo_api_key", "test-key"):
            result = await service.recognize(b"RIFF-test-wave")

        await service.close()
        self.assertEqual(result, "你好，小伴。")

    async def test_speech_synthesis_decodes_wav_audio(self):
        wav_audio = b"RIFF-test-wave"

        def handler(request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content)
            self.assertEqual(payload["model"], "mimo-v2.5-tts")
            self.assertEqual(payload["messages"][-1], {"role": "assistant", "content": "你好"})
            self.assertEqual(payload["audio"], {"format": "wav", "voice": "mimo_default"})
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "audio": {"data": base64.b64encode(wav_audio).decode("ascii")}
                            }
                        }
                    ]
                },
            )

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        service = MimoVoiceService(client=client)
        with patch("services.mimo_voice_service.settings.mimo_api_key", "test-key"):
            result = await service.synthesize("你好")

        await service.close()
        self.assertEqual(result, wav_audio)


if __name__ == "__main__":
    unittest.main()

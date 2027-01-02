import unittest
from unittest.mock import AsyncMock, patch

import httpx

from config import settings
from models.schemas import VoiceRequest
from services.cloud_voice_service import CloudVoiceService
from services.voice_service import VoiceService


class CloudVoiceAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_deepgram_stt_and_tts(self):
        wav = b"RIFF" + b"\x00" * 4 + b"WAVE" + b"test"
        def handler(request):
            self.assertEqual(request.headers["authorization"], "Token test-deepgram")
            if request.url.path == "/v1/listen":
                self.assertEqual(request.url.params["language"], "multi")
                self.assertEqual(request.url.params["mip_opt_out"], "true")
                self.assertEqual(request.content, wav)
                return httpx.Response(200, json={"results":{"channels":[{"alternatives":[{"transcript":"你好"}]}]}})
            self.assertEqual(request.url.path, "/v2/speak")
            self.assertEqual(request.url.params["model"], "flux-wenjing-zh")
            self.assertEqual(request.url.params["container"], "wav")
            return httpx.Response(200, content=wav)

        service = CloudVoiceService(httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        try:
            with patch.object(settings, "deepgram_api_key", "test-deepgram"):
                self.assertEqual(await service.deepgram_stt(wav), "你好")
                self.assertEqual(await service.deepgram_tts("你好"), wav)
        finally:
            await service.close()

    async def test_assemblyai_upload_submit_poll(self):
        paths = []
        def handler(request):
            paths.append(request.url.path)
            self.assertEqual(request.headers["authorization"], "test-assembly")
            if request.url.path == "/v2/upload":
                self.assertEqual(request.content, b"wav")
                return httpx.Response(200, json={"upload_url":"https://cdn.assemblyai.com/upload/test"})
            if request.url.path == "/v2/transcript":
                return httpx.Response(200, json={"id":"test-job", "status":"queued"})
            self.assertEqual(request.url.path, "/v2/transcript/test-job")
            return httpx.Response(200, json={"status":"completed", "text":"你好"})
        service = CloudVoiceService(httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        try:
            with patch.object(settings, "assemblyai_api_key", "test-assembly"), patch("services.cloud_voice_service.asyncio.sleep", new_callable=AsyncMock):
                self.assertEqual(await service.assemblyai_stt(b"wav"), "你好")
        finally:
            await service.close()
        self.assertEqual(paths, ["/v2/upload", "/v2/transcript", "/v2/transcript/test-job"])

    async def test_explicit_provider_failure_never_falls_back(self):
        service = VoiceService()
        try:
            with patch.object(settings, "voice_stt_provider", "assemblyai"), patch.object(
                service, "_convert_to_wav", new_callable=AsyncMock, return_value=b"wav"
            ), patch.object(service.cloud_voice_service, "assemblyai_stt", new_callable=AsyncMock, side_effect=RuntimeError("failure")), patch.object(
                service.mimo_voice_service, "recognize", new_callable=AsyncMock
            ) as other:
                with self.assertRaises(RuntimeError):
                    await service.speech_to_text(b"wav")
                other.assert_not_awaited()
        finally:
            await service.close()

    async def test_stock_tts_never_substitutes_dialect_or_clone(self):
        service = VoiceService()
        try:
            with patch.object(settings, "voice_tts_provider", "deepgram"), patch.object(service.cloud_voice_service, "deepgram_tts", new_callable=AsyncMock) as stock:
                with self.assertRaises(ValueError):
                    await service.text_to_speech(VoiceRequest(text="你好", dialect="cantonese"))
                with self.assertRaises(ValueError):
                    await service.text_to_speech(VoiceRequest(text="你好", voice_id="unknown"))
                stock.assert_not_awaited()
        finally:
            await service.close()

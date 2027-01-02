"""Integration tests with temporary stores, generated PCM and offline model doubles."""

import asyncio
import base64
import io
import json
import wave
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import numpy as np
from fastapi.testclient import TestClient

import main
from config import settings
from models.schemas import VoiceResponse
from services.dialects import DIALECTS
from services.journal import extract_note
from services.streaming_service import StreamingService
from services.voxcpm_service import VoxCPMService
from tests.test_api_smoke import IsolatedMemoryTest


class ChatModel:
    available = True

    def __init__(self):
        self.calls = []

    async def chat_completion(self, messages, stream=False):
        self.calls.append(messages)
        yield "在听。"
        yield "慢慢说。"

    async def vision_chat(self, image, mime, prompt, history):
        self.history = history
        return "窗外下雨了。"

    async def close(self):
        pass


def sample(seconds=4, silent=False):
    data = io.BytesIO()
    with wave.open(data, "wb") as file:
        file.setparams((1, 2, 16000, 0, "NONE", "none"))
        signal = np.sin(np.arange(seconds * 16000) * 0.1)
        file.writeframes((signal * (0 if silent else 2000)).astype("<i2").tobytes())
    return base64.b64encode(data.getvalue()).decode()


class CompanionTests(IsolatedMemoryTest):
    def setUp(self):
        super().setUp()
        self.model = ChatModel()
        self.enterContext(patch.object(main, "LLMService", return_value=self.model))
        self.enterContext(patch.object(settings, "mimo_api_key", None))
        self.enterContext(patch.object(settings, "noiz_api_key", None))
        self.enterContext(patch("services.voice_service.AUDIO_CACHE_DIR", str(self.tmp / "audio")))
        self.vox = VoxCPMService(self.tmp / "samples")
        self.enterContext(patch("services.voice_service.get_voxcpm_service", return_value=self.vox))
        self.enterContext(patch("api.voxcpm_routes.get_voxcpm_service", return_value=self.vox))
        self.client = TestClient(main.app)
        self.client.__enter__()
        self.addCleanup(self.close_client)
        self.profile = self.create(mode="memorial", dialect="sichuan")
        self.notes = f"/api/persona/{self.profile}/notes"

    def close_client(self):
        self.client.__exit__(None, None, None)

    def create(self, **kwargs):
        result = self.client.post("/api/persona", json={"name": "测试", **kwargs})
        self.assertEqual(result.status_code, 200, result.text)
        return result.json()["id"]

    def chat(self, text, session="same", persona=None, **options):
        result = self.client.post(
            "/api/conversation",
            json={
                "persona_id": persona or self.profile,
                "conversation_id": session,
                "message": text,
                **options,
            },
        )
        self.assertEqual(result.status_code, 200, result.text)
        return result.json()

    @property
    def latest(self):
        return "\n".join(m.content for m in self.model.calls[-1])

    def test_scoped_persistent_history_and_notes(self):
        self.chat("我喜欢热茶")
        self.chat("我喜欢热茶")
        self.chat("一段临时话题")
        self.close_client()
        self.client = TestClient(main.app)
        self.client.__enter__()
        self.chat("新的一天", session="new")
        self.assertIn("热茶", self.latest)
        self.assertNotIn("临时话题", self.latest)
        self.assertIn("四川话", self.latest)
        self.assertIn("不编造共同经历", self.latest)
        self.assertEqual(len(self.client.get(self.notes).json()), 1)
        self.chat("来了", persona="persona_friend")
        self.assertNotIn("热茶", self.latest)
        self.assertNotIn("临时话题", self.latest)
        self.assertEqual(
            len(self.client.get("/api/memories/same?persona_id=persona_friend").json()["memories"]), 2
        )
        self.assertEqual(
            self.client.get("/api/memories/same", params={"persona_id": self.profile}).json()["count"], 6
        )
        self.client.delete("/api/persona/" + self.profile + "/memory")
        self.assertFalse(self.client.get(self.notes).json())
        self.chat("在吗")
        self.assertNotIn("临时话题", self.latest)
        self.assertNotIn("热茶", self.latest)

    def test_style_feedback_and_reversal(self):
        self.chat("以后回复简短一点")
        self.chat("你好", "another")
        self.assertIn("一两句话", self.model.calls[-1][0].content)
        note = self.client.get(self.notes).json()[0]
        self.assertEqual(note["kind"], "style")
        self.assertEqual(
            self.client.delete("/api/persona/persona_friend/notes/" + note["id"]).status_code, 404
        )
        self.assertEqual(self.client.delete(f"{self.notes}/{note['id']}").json(), [])
        self.chat("你好", "again")
        self.assertNotIn("一两句话", self.latest)

    def test_address_survives_style_changes_is_scoped_and_reversible(self):
        self.chat("以后就叫我阿南吧。")
        self.chat("以后叫我阿竹")
        for text in ["以后温柔一点", "以后正式一点", "以后回复简短一点"]:
            self.chat(text)
        self.chat("在吗", "new")
        self.assertIn("以后叫我阿竹", self.latest)
        self.assertNotIn("阿南", self.latest)
        self.assertNotIn("阿竹", self.model.calls[-1][0].content)
        self.chat("你好", "other", persona="persona_friend")
        self.assertNotIn("阿竹", self.latest)
        notes = self.client.get(self.notes).json()
        self.assertEqual(len(notes), 4)
        address = next(n for n in notes if "阿竹" in n["text"])
        self.client.delete(self.notes + "/" + address["id"])
        self.chat("你好", "clean")
        self.assertNotIn("阿竹", self.latest)
        for text in ["以后叫我起床", "以后叫我什么", "以后叫我小风？", "不要记住以后叫我小风"]:
            self.assertIsNone(extract_note(text))

    def test_edit_forget_and_disable_learning(self):
        profile = "/api/persona/" + self.profile
        self.client.put(profile, json={"auto_memory": False})
        self.chat("我喜欢柚子")
        self.assertEqual(self.client.get(self.notes).json(), [])
        story = self.client.post(self.notes, json={"text": "奶奶煲汤", "kind": "story"}).json()[0]
        self.client.put(self.notes + "/" + story["id"], json={"text": "奶奶煮粥", "kind": "story"})
        self.chat("以前的事", session="next")
        self.assertIn("奶奶煮粥", self.latest)
        self.assertNotIn("奶奶煲汤", self.latest)
        self.assertNotIn("奶奶", self.model.calls[-1][0].content)
        self.client.delete(profile)
        self.assertEqual(main.memory_service.journal.list_notes(self.profile), [])
        self.assertFalse(main.memory_service.get_conversation_history("same", persona_id=self.profile))
        self.assertEqual(
            self.client.post(
                "/api/conversation", json={"message": "嗨", "persona_id": self.profile}
            ).status_code,
            404,
        )

    def test_auto_note_limits_and_corrections(self):
        for text in ["我喜欢喝什么？", "不要记住我喜欢什么", "记住我的密码 123", "我喜欢" + "书" * 410]:
            self.assertIsNone(extract_note(text))
        self.assertIsNone(extract_note("我叫了一辆车"))
        self.chat("我叫阿蓝")
        self.chat("我叫阿紫")
        self.assertEqual([n["text"] for n in self.client.get(self.notes).json()], ["我叫阿紫"])
        self.assertEqual(extract_note("記低我鍾意飲茶").text, "我鍾意飲茶")

    def test_dialect_catalog_and_every_voice_request(self):
        voice = AsyncMock(return_value=VoiceResponse(text="测试", audio_url="/audio/test.wav", duration=1))
        main.voice_service.text_to_speech = voice
        options = self.client.get("/api/persona/dialects").json()
        self.assertEqual({d["id"] for d in options}, set(DIALECTS))
        self.assertIn("cantonese", DIALECTS)
        for key, (name, example) in DIALECTS.items():
            with self.subTest(key=key):
                profile = self.create(dialect=key, voice_id="voxcpm_design", mode="idol")
                self.chat("今天怎么样", persona=profile, voice_input=True)
                self.assertIn(name, self.latest)
                self.assertIn(example, self.latest)
                self.assertIn("不可自称真实艺人", self.latest)
                self.assertEqual(voice.await_args.args[0].dialect, key)
                self.assertEqual(voice.await_args.args[0].voice_id, "voxcpm_design")
        self.assertEqual(
            self.client.put("/api/persona/" + self.profile, json={"dialect": "unknown"}).status_code, 422
        )

    def test_sse_voice_order_error_and_profile_snapshot(self):
        self.client.put("/api/persona/" + self.profile, json={"voice_id": "voxcpm_design"})
        voice = AsyncMock(return_value=VoiceResponse(text="测试", audio_url="/audio/test.wav", duration=1))
        main.voice_service.text_to_speech = voice

        def stream():
            response = self.client.post(
                "/stream/conversation/sse",
                json={
                    "message": "我喜欢可可",
                    "conversation_id": "same",
                    "persona_id": self.profile,
                    "voice_input": True,
                },
            )
            return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]

        events = stream()
        self.assertEqual([e["text"] for e in events if e["type"] == "audio_chunk"], ["在听。", "慢慢说。"])
        self.assertEqual(events[-1]["remembered"], "我喜欢可可")
        self.assertTrue(
            all(
                c.args[0].voice_id == "voxcpm_design" and c.args[0].dialect == "sichuan"
                for c in voice.await_args_list
            )
        )
        voice.side_effect = RuntimeError("no speaker")
        events = stream()
        self.assertIn("audio_error", [e["type"] for e in events])
        self.assertEqual(events[-1]["full_response"], "在听。慢慢说。")

    def test_low_latency_pcm_sse_only_for_default_mandarin(self):
        self.client.put("/api/persona/" + self.profile, json={"voice_id": None, "dialect": "mandarin"})
        called = []
        async def pcm(text):
            called.append(text)
            yield 24000, b"\x01\x00" * 120
        main.voice_service.cloud_voice_service.deepgram_tts_pcm = pcm
        with patch.object(settings, "voice_tts_provider", "deepgram"):
            response = self.client.post("/stream/conversation/sse", json={
                "message": "你好",
                "conversation_id": "pcm",
                "persona_id": self.profile,
                "voice_input": True,
                "low_latency_audio": True,
            })
        events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
        frames = [e for e in events if e["type"] == "audio_pcm"]
        self.assertEqual(called, ["在听。", "慢慢说。"])
        self.assertEqual([e["index"] for e in frames], [0, 1])
        self.assertEqual(base64.b64decode(frames[0]["pcm"]), b"\x01\x00" * 120)
        self.assertEqual(events[-1]["full_response"], "在听。慢慢说。")
        self.assertIn("实时语音对话", self.latest)

    def test_first_audio_precedes_next_text_and_cancel_stops_generation(self):
        async def run():
            closed = asyncio.Event()

            async def waiting_model(messages, stream):
                try:
                    yield "第一句。"
                    await asyncio.Event().wait()
                finally:
                    closed.set()

            self.model.chat_completion = waiting_model
            main.voice_service.text_to_speech = AsyncMock(
                return_value=VoiceResponse(text="第一句。", audio_url="/audio/1.wav", duration=1)
            )
            service = StreamingService(
                self.model, main.memory_service, main.voice_service, main.persona_service
            )
            stream = service.stream_conversation("我喜欢滑雪", "cancel", True, self.profile)
            try:
                first = await asyncio.wait_for(anext(stream), 2)
                self.assertEqual(first["type"], "text_chunk")
                self.assertEqual((await asyncio.wait_for(anext(stream), 2))["type"], "audio_chunk")
                await service.cancel_stream(first["stream_id"])
                self.assertEqual((await asyncio.wait_for(anext(stream), 2))["type"], "error")
            finally:
                await stream.aclose()
            self.assertTrue(closed.is_set())
            self.assertFalse(service.active_streams)

        asyncio.run(run())
        self.assertFalse(self.client.get(self.notes).json())

    def test_stream_voice_is_decodable_mp3(self):
        from pydub import AudioSegment

        main.voice_service.mimo_voice_service.synthesize = AsyncMock(return_value=base64.b64decode(sample(1)))
        with patch.object(settings, "mimo_api_key", "test"):
            result = self.client.post(
                "/stream/voice", json={"text": "第一句。第二句。", "dialect": "dongbei"}
            )
        self.assertEqual(result.status_code, 200)
        self.assertIn(
            "东北话", main.voice_service.mimo_voice_service.synthesize.await_args.kwargs["instruction"]
        )
        self.assertIn("audio/mpeg", result.headers["content-type"])
        self.assertGreater(len(AudioSegment.from_file(io.BytesIO(result.content), format="mp3")), 1900)
        self.assertFalse(list((self.tmp / "audio").glob("*.wav")))

    def test_vision_and_websocket_share_profile(self):
        self.chat("记住我爱爬山")
        result = self.client.post(
            "/api/multimodal/image",
            files={"file": ("sample.png", b"fixture", "image/png")},
            data={"persona_id": self.profile, "prompt": "看窗外", "conversation_id": "new"},
        )
        self.assertEqual(result.status_code, 200)
        self.assertIn("四川话", self.model.history[0]["content"])
        self.assertIn("爬山", self.model.history[1]["content"])
        with self.client.websocket_connect("/ws/conversation") as socket:
            socket.send_json(
                {"message": "再看一眼", "conversation_id": "new", "persona_id": self.profile, "stream": True}
            )
            self.assertEqual(socket.receive_json()["type"], "chunk")
            self.assertEqual(socket.receive_json()["type"], "chunk")
            self.assertEqual(socket.receive_json()["type"], "complete")
        self.assertIn("窗外下雨了", self.latest)

    def test_voice_errors_keep_text_and_do_not_fall_back_to_cloud(self):
        self.client.put("/api/persona/" + self.profile, json={"voice_id": "voxcpm_design"})
        self.vox.synthesize_with_clone = AsyncMock(side_effect=RuntimeError("missing model"))
        main.voice_service.mimo_voice_service.synthesize = AsyncMock()
        with patch.object(settings, "mimo_api_key", "test"):
            result = self.chat("我喜欢山茶花", voice_input=True)
        self.assertEqual(result["message"], "在听。慢慢说。")
        self.assertTrue(result["audio_error"])
        self.assertIsNone(result["audio_url"])
        main.voice_service.mimo_voice_service.synthesize.assert_not_awaited()
        self.assertEqual(self.client.get(self.notes).json()[0]["text"], "我喜欢山茶花")
        self.assertEqual(
            self.client.post(
                "/api/stt", files={"file": ("sample.wav", base64.b64decode(sample()))}
            ).status_code,
            503,
        )

    def test_consent_and_media_validation(self):
        for route in ("/api/voice-clone", "/api/voice-clone/voxcpm"):
            body = {"voice_name": "参考", "audio_data": "AAAA"}
            self.assertEqual(self.client.post(route, json=body).status_code, 422)
            self.assertEqual(self.client.post(route, json={**body, "authorized": False}).status_code, 403)
        for data in ("?", "AAAA", sample(1), sample(silent=True), sample(32)):
            response = self.client.post(
                "/api/voice-clone/voxcpm", json={**body, "authorized": True, "audio_data": data}
            )
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.vox.list_clones(), [])

    def test_local_reference_synthesis_and_deletion(self):
        class VoxCPM2Model:
            sample_rate = 48000

        generate = Mock(return_value=np.sin(np.arange(4800) * 0.1))
        self.vox._model = SimpleNamespace(tts_model=VoxCPM2Model(), generate=generate)
        endpoint = "/api/voice-clone/voxcpm"
        data = {"voice_name": "参考", "audio_data": sample(), "authorized": True, "transcript": "转写"}
        with patch(
            "services.mimo_voice_service.MimoVoiceService.recognize", new_callable=AsyncMock
        ) as recognize:
            registered = self.client.post(endpoint, json=data).json()
            recognize.assert_not_awaited()
        voice_id = registered["voice_id"]
        clone_id = registered["clone_id"]
        self.assertNotIn("audio_file", self.client.get(endpoint).json()["clones"][0])
        self.client.put("/api/persona/" + self.profile, json={"voice_id": voice_id})
        result = self.chat("嗨", voice_input=True)
        filename = self.tmp / "audio" / result["audio_url"].split("/")[-1]
        with wave.open(str(filename)) as audio:
            self.assertEqual(audio.getframerate(), 48000)
        args = generate.call_args.kwargs
        self.assertTrue(args["text"].startswith("(用四川话"))
        self.assertIn("reference_wav_path", args)
        self.assertNotIn("prompt_text", args)
        self.client.delete("/api/memories/same", params={"persona_id": self.profile})
        self.assertFalse(filename.exists())
        self.client.post("/api/tts", json={"text": "预览", "voice_id": voice_id})
        self.assertEqual(generate.call_args.kwargs["prompt_text"], "转写")
        self.assertEqual(self.client.delete(endpoint + "/" + clone_id).status_code, 200)
        self.assertFalse(list((self.tmp / "audio").glob("*.wav")))
        self.assertFalse(list((self.tmp / "samples").glob("*.wav")))
        self.assertEqual(self.client.get("/api/persona/" + self.profile).json()["voice_id"], "voxcpm_design")
        self.assertEqual(
            self.client.post("/api/tts", json={"text": "再试", "voice_id": voice_id}).status_code, 400
        )

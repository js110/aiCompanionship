"""Exercise LangMem itself, replacing only the paid HTTP services."""
import base64
import io
import json
import wave
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

import main
from config import settings
from services.seeduplex import session_create
from tests.test_api_smoke import IsolatedMemoryTest
from tests.test_companions import sample

STYLE = "先听完，再用一句轻松的反问接话。"


def response(data, status=200):
    return httpx.Response(status, json=data, request=httpx.Request("POST", "https://example.invalid"))


def completion(text=STYLE, update=True):
    content = json.dumps({"logic": "调整节奏", "update_prompt": update, "new_prompt": text})
    return response({"choices": [{"message": {"content": content}}]})


class OfflineEndpoints(IsolatedMemoryTest):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(settings, "doubao_api_key", "speech-test-secret"))
        self.enterContext(patch.object(settings, "deepseek_api_key", "model-test-secret"))
        self.client = self.enterContext(TestClient(main.app))
        self.upstream = self.enterContext(patch.object(httpx.AsyncClient, "post", new_callable=AsyncMock))
        self.profile = self.client.post("/api/persona", json={"name": "小舟", "mode": "memorial"}).json()
        self.persona = self.profile["id"]
        self.url = "/api/persona/" + self.persona
        self.preview = "/api/persona/growth/preview"


class PersonalityTests(OfflineEndpoints):
    def change(self, profile, action="apply", text=STYLE):
        return self.client.put(self.url, json={"growth_change": {
            "action": action, "expected_updated_at": profile["updated_at"], "text": text,
        }})

    def test_langmem_preview_context_apply_undo_and_clear(self):
        self.upstream.return_value = completion()
        p = main.persona_service.get_persona(self.persona)
        for i in range(7):
            main.memory_service.finish_turn(p, "test", "本次话题" + str(i), "示例回答")
        main.memory_service.finish_turn(p, "other", "另一个会话", "秘密")
        main.memory_service.finish_turn(main.persona_service.get_active_persona(), "test", "其他伴侣", "秘密")
        self.client.post(self.url + "/notes", json={"text": "私下记录的往事"})
        body = {"persona_id": self.persona, "feedback": "少提建议", "examples": "喝了茶没？坐会儿呗。"}
        preview = self.client.post(self.preview, json=body)
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(preview.json()["style"], STYLE)
        self.assertEqual(preview.json()["message_count"], 0)
        self.assertNotIn("本次话题", str(self.upstream.call_args.kwargs["json"]))
        result = self.client.post(self.preview, json={**body, "conversation_id": "test"}).json()
        self.assertEqual(result["message_count"], 12)
        payload = self.upstream.call_args.kwargs["json"]
        self.assertEqual(payload["response_format"], {"type": "json_object"})
        prompt = payload["messages"][-1]["content"]
        for fragment in ["<trajectory 0>", "本次话题6", "少提建议", "喝了茶没"]:
            self.assertIn(fragment, prompt)
        for private in ["本次话题0", "另一个会话", "其他伴侣", "秘密", "私下记录的往事"]:
            self.assertNotIn(private, prompt)
        self.assertEqual(self.client.get(self.url).json(), self.profile)
        changed = self.change(self.profile).json()
        self.assertEqual(self.change(self.profile).status_code, 409)
        self.assertEqual(changed["style_parameters"], self.profile["style_parameters"])
        self.assertEqual(changed["system_prompt"], self.profile["system_prompt"])
        self.assertNotIn("本次话题", json.dumps(changed, ensure_ascii=False))
        persona = main.persona_service.get_persona(self.persona)
        system = main.persona_service.build_system_prompt(persona)
        self.assertNotIn(STYLE, system)
        self.assertIn("不编造共同经历", system)
        messages, _ = main.memory_service.build_messages(persona, system, "new", "在吗")
        self.assertIn(STYLE, messages[1].content)
        call = session_create(main.persona_service, main.memory_service, persona, "new")
        self.assertIn(STYLE, call["extension"]["dialog"]["dialog_context"][0]["text"])
        changed2 = self.change(changed, text="安静一些").json()
        undone = self.change(changed2, "undo", None).json()
        self.assertEqual(undone["growth"], changed["growth"])
        self.assertEqual(self.change(undone, "clear", None).json()["growth"], [])

    def test_latest_eight_distinct_versions_survive_reload(self):
        saved = self.profile
        for i in range(10):
            saved = self.change(saved, text=f"风格 {i}").json()
        saved = self.change(saved, text="风格 9").json()
        self.assertEqual([v["text"] for v in saved["growth"]], [f"风格 {i}" for i in range(2, 10)])
        restarted = main.PersonaService()
        profile = restarted.get_persona(self.persona)
        self.assertEqual(profile.model_dump(mode="json")["growth"], saved["growth"])
        _, notes, _ = main.memory_service.context(profile, "", "new")
        self.assertEqual(notes, [{"kind": "learned_style", "text": "风格 9"}])
        self.assertEqual(restarted.get_active_persona().growth, [])
        self.upstream.assert_not_called()

    def test_failed_save_rolls_back_creation_and_update(self):
        before = self.client.get("/api/persona").json()
        with patch.object(main.persona_service, "_save", side_effect=OSError("disk full")):
            self.assertEqual(self.change(self.profile).status_code, 503)
            self.assertEqual(self.client.post("/api/persona", json={
                "name": "未保存", "initial_style": STYLE,
            }).status_code, 503)
        self.assertEqual(self.client.get("/api/persona").json(), before)
        self.assertEqual(main.PersonaService().get_persona(self.persona).growth, [])

    def test_missing_key_no_update_and_bad_response(self):
        body = {"feedback": "说慢点"}
        with patch.object(settings, "deepseek_api_key", None):
            self.assertEqual(self.client.post(self.preview, json=body).status_code, 503)
        self.upstream.assert_not_called()
        self.upstream.return_value = completion("不能应用", False)
        self.assertEqual(self.client.post(self.preview, json=body).json()["style"], "")
        self.upstream.return_value = response({"choices": [{"message": {"content": "secret-data"}}]})
        res = self.client.post(self.preview, json=body)
        self.assertEqual(res.status_code, 503)
        self.assertNotIn("secret-data", res.text)
        self.assertEqual(self.client.get(self.url).json(), self.profile)

    def test_new_persona_and_legacy_endpoints_use_langmem(self):
        self.upstream.return_value = completion()
        result = self.client.post("/api/persona/distill", json={
            "persona_name": "南风", "source_text": "今天也别太辛苦啦，听首歌歇一会儿。"
        })
        self.assertEqual(result.json()["growth"][0]["text"], STYLE)
        self.assertEqual(self.client.post(self.url + "/optimize", json={
            "feedback": "先听再说"}).json()["growth"][0]["text"], STYLE)
        self.assertEqual(self.upstream.await_count, 2)


class CloneTests(OfflineEndpoints):
    register = "/api/voice-clone/doubao/register"
    status = "/api/voice-clone/doubao/status"
    slot = {"speaker_id": "S_test"}
    ready = {**slot, "status": 2, "available_training_times": 3, "speaker_status": [
        {"model_type": 5, "demo_audio": "https://demo.bytespeech.com/preview"}
    ]}

    def test_training_consent_validation_and_failure(self):
        body = {**self.slot, "audio_data": "QQ==", "authorized": True, "confirm_training": True}
        for field in ["authorized", "confirm_training"]:
            self.assertEqual(self.client.post(self.register, json={**body, field: False}).status_code, 403)
            self.assertEqual(self.client.post(self.register, json={**body, field: "true"}).status_code, 422)
        self.assertEqual(self.client.post(self.register, json=body, headers={"Origin": "https://other.invalid"}).status_code, 403)
        for data in ["invalid", sample(seconds=3), sample(seconds=10, silent=True), sample(seconds=61)]:
            self.assertEqual(self.client.post(self.register, json={**body, "audio_data": data}).status_code, 422)
        self.upstream.assert_not_called()
        self.upstream.return_value = response({"message": "speech-test-secret"}, 403)
        error = self.client.post(self.status, json=self.slot)
        self.assertEqual(error.status_code, 403)
        self.assertNotIn("speech-test-secret", error.text)

    def test_upload_preview_and_explicit_binding(self):
        self.upstream.return_value = response(self.ready)
        result = self.client.post(self.register, json={
            **self.slot, "authorized": True, "confirm_training": True, "audio_data": sample(10),
        })
        self.assertEqual(result.status_code, 200, result.text)
        self.assertTrue(result.json()["ready"])
        self.assertEqual(result.json()["remaining"], 3)
        self.assertEqual(result.json()["demo_url"], "https://demo.bytespeech.com/preview")
        self.assertNotIn("speech-test-secret", result.text)
        self.upstream.assert_awaited_once()
        call = self.upstream.call_args
        self.assertTrue(call.args[0].endswith("/api/v3/tts/voice_clone"))
        self.assertEqual(call.kwargs["headers"]["X-Api-Key"], "speech-test-secret")
        with wave.open(io.BytesIO(base64.b64decode(call.kwargs["json"]["audio"]["data"]))) as wav:
            self.assertEqual((wav.getframerate(), wav.getnchannels()), (24000, 1))
        self.assertEqual(self.client.get(self.url).json()["call_voice"], "tuanzi")
        self.client.put(self.url, json={"call_voice": "clone:S_test"})
        persona = main.persona_service.get_persona(self.persona)
        session = session_create(main.persona_service, main.memory_service, persona, "test")
        self.assertEqual(session["session"]["audio"]["output"]["voice"], "S_test")
        self.assertEqual(session["extension"]["tts"]["extra"]["model_id"], "doubao-seed-tts-3.0")

    def test_status_requires_registered_v3_and_matching_id(self):
        for patch_data in [{"status": 0}, {"speaker_status": [{"model_type": 4}]}]:
            self.upstream.return_value = response({**self.ready, **patch_data})
            self.assertFalse(self.client.post(self.status, json=self.slot).json()["ready"])
        self.assertTrue(self.upstream.call_args.args[0].endswith("/get_voice"))
        self.assertEqual(self.upstream.call_args.kwargs["json"], self.slot)
        self.upstream.return_value = response({**self.ready, "speaker_id": "S_wrong"})
        self.assertEqual(self.client.post(self.status, json=self.slot).status_code, 502)
        self.upstream.return_value = response({**self.ready, "status": 4,
            "speaker_status": [{"model_type": 5, "demo_audio": "https://other.invalid/preview"}]})
        self.assertIsNone(self.client.post(self.status, json=self.slot).json()["demo_url"])

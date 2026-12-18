"""Offline Seeduplex protocol tests. The browser endpoint is the real ASGI app."""

import asyncio
import base64
import json
from contextlib import asynccontextmanager
from unittest.mock import patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from websockets.datastructures import Headers
from websockets.exceptions import InvalidStatus
from websockets.http11 import Response

import main
from config import settings
from services import seeduplex
from tests.test_api_smoke import IsolatedMemoryTest


class Model:
    def __init__(self):
        self.sent = []
        self.pending = asyncio.Queue()
        self.ack = {"type": "session.created"}
        self.on_audio = []
        self.closed = False

    async def send(self, raw):
        event = json.loads(raw)
        self.sent.append(event)
        if event["type"] == "session.create":
            self.pending.put_nowait(self.ack)
        if event["type"] == "input_audio_buffer.append":
            for item in self.on_audio:
                self.pending.put_nowait(item)
            self.on_audio = []

    async def recv(self):
        return json.dumps(await self.pending.get())


MIC = b"\x2c\x01" * 320
SPEECH = b"\x64\x00" * 480


def answer(user="我喜欢喝热茶", reply="好呀。", tag="1"):
    return [
        {"type": seeduplex.TRANSCRIPTION + "started", "item_id": "u" + tag},
        {"type": seeduplex.TRANSCRIPTION + "delta", "delta": "我喜"},
        {"type": seeduplex.TRANSCRIPTION + "completed", "transcript": user},
        {"type": "response.output_text.delta", "delta": reply, "response_id": tag},
        {"type": "response.output_text.done", "text": reply},
        {"type": "response.output_audio.delta", "delta": base64.b64encode(SPEECH).decode(), "response_id": tag},
        {"type": "response.output_audio.done", "response_id": tag},
    ]


class SeeduplexTests(IsolatedMemoryTest):
    def setUp(self):
        super().setUp()
        self.model = Model()
        self.enterContext(patch.object(settings, "cors_origins", "http://localhost:3000"))
        self.enterContext(patch.object(settings, "doubao_api_key", "test-secret"))
        self.enterContext(patch.object(settings, "deepseek_api_key", None))
        self.enterContext(patch.object(settings, "mimo_api_key", None))
        self.connect = self.enterContext(patch.object(seeduplex, "connect", side_effect=self.provider))
        self.client = self.enterContext(TestClient(main.app))
        self.persona = self.client.post("/api/persona", json={
            "name": "南风", "mode": "memorial", "dialect": "wu", "voice_id": "voxcpm_design",
            "call_voice": "clone:S_example",
        }).json()["id"]
        self.path = f"/ws/s2s?persona_id={self.persona}&conversation_id=local"
        self.notes = f"/api/persona/{self.persona}/notes"

    @asynccontextmanager
    async def provider(self, *args, **kwargs):
        try:
            yield self.model
        finally:
            self.model.closed = True

    def call(self, path=None, origin="http://localhost:3000"):
        return self.client.websocket_connect(path or self.path, headers={"origin": origin})

    def history(self):
        return self.client.get(f"/api/memories/local?persona_id={self.persona}").json()["memories"]

    def receive_answer(self, ws, number=1):
        self.assertEqual(ws.receive_json(), {"type": "speech", "turn": number})
        self.assertFalse(ws.receive_json()["final"])
        self.assertTrue(ws.receive_json()["final"])
        self.assertEqual(ws.receive_json()["type"], "reply")
        self.assertEqual(ws.receive_json()["type"], "reply")
        self.assertEqual(ws.receive_bytes(), SPEECH)
        self.assertEqual(ws.receive_json(), {"type": "audio_end", "turn": number})

    def test_one_connection_audio_memory_and_playback_ack(self):
        self.client.post(self.notes, json={"kind": "story", "text": "小时候常去海边"})
        self.client.post(self.notes, json={"kind": "style", "text": "以后回复简短一点"})
        p = main.persona_service.get_persona(self.persona)
        main.memory_service.finish_turn(p, "local", "今天好累", "先坐会儿吧")
        main.memory_service.finish_turn(p, "other", "其他聊天", "隔离")
        main.memory_service.finish_turn(main.persona_service.get_active_persona(), "local", "其他角色", "隔离")
        with self.call() as ws:
            self.assertEqual(ws.receive_json(), {"type": "ready"})
            self.assertEqual(self.connect.call_args.kwargs["additional_headers"], {"X-Api-Key": "test-secret"})
            payload = self.model.sent[0]
            text = json.dumps(payload, ensure_ascii=False)
            for value in ["其他聊天", "其他角色", "test-secret", "voxcpm_design"]:
                self.assertNotIn(value, text)
            for value in ["南风", "亲人纪念", "吴语", "一两句话"]:
                self.assertIn(value, payload["session"]["instructions"])
            self.assertNotIn("海边", payload["session"]["instructions"])
            context = payload["extension"]["dialog"]["dialog_context"]
            self.assertIn("海边", context[0]["text"])
            self.assertEqual(context[-1]["text"], "先坐会儿吧")
            self.assertEqual(payload["extension"]["tts"]["extra"], {
                "explicit_dialect": "wuyu", "model_id": "doubao-seed-tts-3.0",
            })
            self.assertEqual(payload["session"]["audio"]["output"]["voice"], "S_example")
            self.model.on_audio = answer()
            ws.send_bytes(MIC)
            self.receive_answer(ws)
            self.assertEqual(base64.b64decode(self.model.sent[1]["audio"]), MIC)
            self.assertEqual(len(self.history()), 2)
            for n in [0, 1, 1]:
                ws.send_json({"type": "played", "turn": n})
            self.assertEqual(ws.receive_json()["user"], "我喜欢喝热茶")
            ws.send_json({"type": "mute"})
            ws.send_json({"type": "unmute"})
            self.model.on_audio = answer(user="你好", tag="2")
            ws.send_bytes(MIC)
            self.receive_answer(ws, 2)
            ws.send_json({"type": "stop"})
            self.assertEqual(ws.receive()["type"], "websocket.close")
        self.assertEqual(len(self.history()), 4)
        self.assertIn("我喜欢喝热茶", [n["text"] for n in self.client.get(self.notes).json()])
        self.assertEqual([e["type"] for e in self.model.sent], [
            "session.create", "input_audio_buffer.append", "input_audio_mute.commit",
            "input_audio_unmute.commit", "input_audio_buffer.append", "session.close",
        ])
        self.assertTrue(self.model.closed)
        self.connect.assert_called_once()

    def test_revised_hypotheses_and_final_text_from_live_protocol(self):
        with self.call() as ws:
            ws.receive_json()
            prefix = seeduplex.TRANSCRIPTION
            self.model.on_audio = [
                {"type": prefix + "started", "item_id": "a", "round_id": "r"},
                *[{"type": prefix + "delta", "item_id": "a", "delta": part}
                  for part in ("我喜", "我喜欢", "我喜欢红茶")],
                {"type": prefix + "completed", "item_id": "a", "text": "我喜欢绿茶。"},
                {"type": "response.output_text.delta", "delta": "好", "response_id": "b"},
                {"type": "response.output_audio.started", "response_id": "b"},
                {"type": "response.output_text.done", "text": "好呀。", "response_id": "b"},
                {"type": "response.output_audio.delta", "delta": base64.b64encode(SPEECH).decode()},
                {"type": "response.output_audio.done", "response_id": "b"},
            ]
            ws.send_bytes(MIC)
            self.assertEqual(ws.receive_json()["type"], "speech")
            for text in ("我喜", "我喜欢", "我喜欢红茶", "我喜欢绿茶。", "好", "好呀。"):
                self.assertEqual(ws.receive_json()["text"], text)
            self.assertEqual(ws.receive_bytes(), SPEECH)
            self.assertEqual(ws.receive_json()["type"], "audio_end")
            ws.send_json({"type": "played", "turn": 1})
            self.assertEqual(ws.receive_json()["user"], "我喜欢绿茶。")
        self.assertEqual([m["content"] for m in self.history()], ["好呀。", "我喜欢绿茶。"])
        self.assertEqual([n["text"] for n in self.client.get(self.notes).json()], ["我喜欢绿茶"])

    def test_audio_does_not_wait_for_transcription_or_text(self):
        with self.call() as ws:
            ws.receive_json()
            self.model.on_audio = answer()[-2:]
            ws.send_bytes(MIC)
            self.assertEqual(ws.receive_bytes(), SPEECH)
            self.assertEqual(ws.receive_json()["type"], "audio_end")
            ws.send_json({"type": "played", "turn": 0})
            ws.send_json({"type": "stop"})
            ws.receive()
        self.assertEqual(self.history(), [])

    def test_barge_in_discards_old_audio_and_stale_ack(self):
        with self.call() as ws:
            ws.receive_json()
            new = answer("新问题", "新回答", "2")
            stale = {"type": "response.output_audio.delta", "delta": "AQI="}
            self.model.on_audio = answer()[:-1] + new[:1] + [stale] + answer()[-2:] + new[1:]
            ws.send_bytes(MIC)
            for _ in range(6):
                ws.receive()
            self.receive_answer(ws, 2)
            ws.send_json({"type": "played", "turn": 1})
            ws.send_json({"type": "played", "turn": 2})
            self.assertEqual(ws.receive_json()["reply"], "新回答")
        self.assertEqual([m["content"] for m in self.history()], ["新回答", "新问题"])
        self.assertEqual(self.client.get(self.notes).json(), [])

    def test_late_playback_ack_saves_the_right_exchange_once(self):
        with self.call() as ws:
            ws.receive_json()
            # Both turns reach the server before the first browser ack arrives.
            self.model.on_audio = answer() + answer("还有呢", "慢慢来。", "2")
            ws.send_bytes(MIC)
            self.receive_answer(ws)
            self.receive_answer(ws, 2)
            self.assertEqual(self.history(), [])
            for number in (1, 1, 2, 1):
                ws.send_json({"type": "played", "turn": number})
            ws.send_json({"type": "stop"})
            self.assertEqual(ws.receive_json(), {
                "type": "exchange", "turn": 1, "user": "我喜欢喝热茶", "reply": "好呀。",
            })
            self.assertEqual(ws.receive_json(), {
                "type": "exchange", "turn": 2, "user": "还有呢", "reply": "慢慢来。",
            })
            self.assertEqual(ws.receive()["type"], "websocket.close")
        self.assertEqual([m["content"] for m in reversed(self.history())],
                         ["我喜欢喝热茶", "好呀。", "还有呢", "慢慢来。"])
        self.assertEqual([n["text"] for n in self.client.get(self.notes).json()], ["我喜欢喝热茶"])

    def test_late_interrupt_discards_only_its_own_pending_exchange(self):
        with self.call() as ws:
            ws.receive_json()
            self.model.on_audio = answer() + answer("第二句", "第二答", "2") + answer("第三句", "第三答", "3")
            ws.send_bytes(MIC)
            for number in (1, 2, 3):
                self.receive_answer(ws, number)
            ws.send_json({"type": "interrupt", "turn": 1})
            for number in (1, 2, 3):
                ws.send_json({"type": "played", "turn": number})
            ws.send_json({"type": "stop"})
            self.assertEqual(ws.receive_json()["turn"], 2)
            self.assertEqual(ws.receive_json()["turn"], 3)
            self.assertEqual(ws.receive()["type"], "websocket.close")
        self.assertNotIn({"type": "response.cancel"}, self.model.sent)
        self.assertEqual([m["content"] for m in reversed(self.history())],
                         ["第二句", "第二答", "第三句", "第三答"])
        self.assertEqual(self.client.get(self.notes).json(), [])

    def test_bounded_playback_backlog_and_invalid_receipts(self):
        last = seeduplex.MAX_PENDING_PLAYBACK + 2
        with self.call() as ws:
            ws.receive_json()
            for number in range(1, last + 1):
                self.model.on_audio = answer(str(number), "收到", str(number))
                ws.send_bytes(MIC)
                self.receive_answer(ws, number)
            # The oldest receipt has expired. Malformed numbers must not
            # consume a real receipt (e.g. Python treats 3.0 and 3 as equal).
            for number in (None, [], 3.0, "3", last + 1, 1, *range(2, last + 1)):
                ws.send_json({"type": "played", "turn": number})
            ws.send_json({"type": "stop"})
            for number in range(2, last + 1):
                self.assertEqual(ws.receive_json(), {
                    "type": "exchange", "turn": number, "user": str(number), "reply": "收到",
                })
            self.assertEqual(ws.receive()["type"], "websocket.close")

    def test_disconnect_during_notification_drains_acknowledged_turns(self):
        with self.call() as ws:
            ws.receive_json()
            self.model.on_audio = answer() + answer("下一句", "收到", "2") + answer("未确认", "跳过", "3")
            ws.send_bytes(MIC)
            for number in (1, 2, 3):
                self.receive_answer(ws, number)
            with patch.object(seeduplex.WebSocket, "send_json", side_effect=WebSocketDisconnect()):
                ws.send_json({"type": "played", "turn": 1})
                ws.send_json({"type": "played", "turn": 2})
                ws.send_json({"type": "stop"})
                self.assertEqual(ws.receive()["type"], "websocket.close")
        self.assertEqual([m["content"] for m in reversed(self.history())],
                         ["我喜欢喝热茶", "好呀。", "下一句", "收到"])

    def test_manual_interrupt_and_hangup_never_store_a_partial_reply(self):
        with self.call() as ws:
            ws.receive_json()
            self.model.on_audio = answer()[:-1]
            ws.send_bytes(MIC)
            for _ in range(6):
                ws.receive()
            ws.send_json({"type": "interrupt", "turn": 1})
            self.model.on_audio = answer()[-2:] + [{"type": "session.closed"}]
            ws.send_bytes(MIC)
            self.assertEqual(ws.receive_json()["type"], "closed")
            ws.receive()
        self.assertIn({"type": "response.cancel"}, self.model.sent)
        self.assertEqual(self.history(), [])

    def test_missing_key_and_unknown_profile_fail_before_dialing(self):
        with self.call("/ws/s2s?persona_id=missing&conversation_id=test") as ws:
            self.assertEqual(ws.receive_json()["type"], "error")
        with patch.object(settings, "doubao_api_key", ""):
            self.assertFalse(self.client.get("/health").json()["s2s_configured"])
            with self.call() as ws:
                self.assertIn("DOUBAO_API_KEY", ws.receive_json()["message"])
        self.connect.assert_not_called()

    def test_block_cross_origin_and_invalid_frames(self):
        with self.assertRaises(WebSocketDisconnect), self.call(origin="https://untrusted.example"):
            self.fail("origin must be rejected")
        self.connect.assert_not_called()
        for bad in [b"invalid", '{"type":"session.update","instructions":"test"}']:
            with self.call() as ws:
                ws.receive_json()
                if isinstance(bad, bytes):
                    ws.send_bytes(bad)
                else:
                    ws.send_text(bad)
                self.assertEqual(ws.receive_json()["type"], "error")
        self.assertEqual(self.history(), [])

    def test_call_address_and_clone_dialect_on_next_session(self):
        with self.call() as ws:
            ws.receive_json()
            self.model.on_audio = answer(user="以后请叫我小禾。")
            ws.send_bytes(MIC)
            self.receive_answer(ws)
            ws.send_json({"type": "played", "turn": 1})
            self.assertEqual(ws.receive_json()["type"], "exchange")
            ws.send_json({"type": "stop"})
            self.assertEqual(ws.receive()["type"], "websocket.close")
        p = main.persona_service.get_persona(self.persona).model_copy(update={"dialect": "changsha"})
        payload = seeduplex.session_create(main.persona_service, main.memory_service, p, "other")
        self.assertNotIn("小禾", payload["session"]["instructions"])
        self.assertIn("以后叫我小禾", payload["extension"]["dialog"]["dialog_context"][0]["text"])
        self.assertEqual(payload["extension"]["tts"]["extra"], {
            "explicit_dialect": "changsha", "model_id": "doubao-seed-tts-3.0",
        })

    def test_default_voice_and_every_dialect(self):
        from services.dialects import DIALECTS

        persona = main.persona_service.get_active_persona()
        self.assertEqual(persona.call_voice, "tuanzi")
        for dialect in DIALECTS:
            profile = persona.model_copy(update={"dialect": dialect})
            payload = seeduplex.session_create(main.persona_service, main.memory_service, profile, "new")
            audio = payload["session"]["audio"]
            self.assertEqual(audio["input"]["format"], {"type": "pcm", "rate": 16000})
            self.assertEqual(audio["output"]["format"], {"type": "pcm_s16le", "rate": 24000})
            self.assertEqual(audio["output"]["voice"], seeduplex.VOICES["tuanzi"])
            extra = payload["extension"]["tts"]["extra"]
            expected = {"mandarin": None, "wu": "wuyu"}.get(dialect, dialect)
            self.assertEqual(extra.get("explicit_dialect"), expected)

    def test_missing_final_text_does_not_save_partial_captions(self):
        with self.call() as ws:
            ws.receive_json()
            self.model.on_audio = [e for e in answer() if e["type"] != "response.output_text.done"]
            ws.send_bytes(MIC)
            for _ in range(6):
                ws.receive()
            ws.send_json({"type": "played", "turn": 1})
            ws.send_json({"type": "stop"})
            self.assertEqual(ws.receive()["type"], "websocket.close")
        self.assertEqual(self.history(), [])

    def test_disabled_auto_memory_keeps_history_only(self):
        result = self.client.put("/api/persona/" + self.persona, json={
            "auto_memory": False, "call_voice": "xiaotian",
        })
        self.assertEqual(result.status_code, 200)
        with self.call() as ws:
            ws.receive_json()
            voice = self.model.sent[0]["session"]["audio"]["output"]["voice"]
            self.assertEqual(voice, seeduplex.VOICES["xiaotian"])
            self.model.on_audio = answer()
            ws.send_bytes(MIC)
            self.receive_answer(ws)
            ws.send_json({"type": "played", "turn": 1})
            self.assertEqual(ws.receive_json()["type"], "exchange")
        self.assertEqual(len(self.history()), 2)
        self.assertEqual(self.client.get(self.notes).json(), [])

    def test_resource_denial_during_upgrade_or_session_creation(self):
        denial = {"type": "error", "error": {"code": "45000030", "message": "test-secret"}}
        self.connect.side_effect = InvalidStatus(Response(403, "Forbidden", Headers(), json.dumps(denial).encode()))
        with self.call() as ws:
            result = ws.receive_json()
            self.assertEqual(result["type"], "error")
            self.assertIn("45000030", result["message"])
            self.assertIn("开通管理", result["message"])
            self.assertNotIn("test-secret", str(result))
        self.connect.side_effect = self.provider
        self.model.ack = denial
        with self.call() as ws:
            self.assertEqual(ws.receive_json(), result)
        self.assertEqual(self.history(), [])

    def test_non_json_handshake_errors_are_redacted(self):
        self.connect.side_effect = InvalidStatus(Response(403, "Forbidden", Headers(), b"<html>test-secret</html>"))
        with self.call() as ws:
            message = ws.receive_json()["message"]
            self.assertIn("拒绝连接", message)
            self.assertNotIn("test-secret", message)
            self.assertNotIn("45000030", message)

    def test_upstream_errors_are_redacted(self):
        self.model.ack = {"type": "error", "message": "test-secret"}
        with self.call() as ws:
            result = ws.receive_json()
            self.assertEqual(result["type"], "error")
            self.assertNotIn("test-secret", str(result))
        self.assertTrue(self.model.closed)

import base64
import tempfile
from starlette.websockets import WebSocketDisconnect
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from config import settings
from services.persona_service import PersonaService


class PrivatePlatformTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch("services.backup.CLONE_DIR", self.root / "voices"))
        self.enterContext(patch.object(settings, "memory_db", str(self.root / "memory.sqlite3")))
        self.enterContext(patch.object(settings, "vector_memory", False))
        self.enterContext(patch.object(settings, "access_token", "secret-for-tests"))
        self.enterContext(patch.object(main, "PersonaService", lambda: PersonaService(self.root / "personas.json")))

    def test_private_routes_audio_and_websockets_require_token(self):
        with TestClient(main.app) as client:
            self.assertTrue(client.get("/health").json()["auth_required"])
            self.assertEqual(client.get("/api/persona").status_code, 401)
            self.assertEqual(client.get("/audio/no-file.mp3").status_code, 401)
            self.assertEqual(client.get("/api/persona", headers={"Authorization": "Bearer bad"}).status_code, 401)
            self.assertEqual(client.get("/api/persona", headers={"Authorization": "Bearer secret-for-tests"}).status_code, 200)
            for route in ("/ws/conversation", "/ws/s2s", "/stream/conversation"):
                with self.assertRaises(WebSocketDisconnect) as caught:
                    with client.websocket_connect(route):
                        self.fail("Missing credentials")
                self.assertEqual(caught.exception.code, 1008)
            protocol = "companion-token." + base64.urlsafe_b64encode(b"secret-for-tests").decode().rstrip("=")
            with client.websocket_connect("/ws/conversation", subprotocols=["xiaoban", protocol]) as ws:
                self.assertEqual(ws.accepted_subprotocol, "xiaoban")
                self.assertEqual(client.post("/api/backup/export", headers={
                    "Authorization": "Bearer secret-for-tests"
                }, json={"passphrase": "long-private-password"}).status_code, 409)

    def test_cross_device_avatar_and_session(self):
        headers = {"Authorization": "Bearer secret-for-tests"}
        with TestClient(main.app) as client:
            id = client.get("/api/persona", headers=headers).json()["personas"][0]["id"]
            result = client.put(f"/api/persona/{id}", json={"avatar": "3", "active_session_id": "my-session"}, headers=headers)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["avatar"], "3")
        with TestClient(main.app) as client:
            profile = client.get(f"/api/persona/{id}", headers=headers).json()
            self.assertEqual(profile["active_session_id"], "my-session")
            self.assertEqual(profile["avatar"], "3")
            self.assertEqual(client.get(f"/api/persona/{id}/sessions", headers=headers).status_code, 200)

    def test_backup_requires_password_and_import_restores_notes(self):
        headers = {"Authorization": "Bearer secret-for-tests"}
        with TestClient(main.app) as client:
            id = client.get("/api/persona", headers=headers).json()["personas"][0]["id"]
            client.post(f"/api/persona/{id}/notes", json={"text": "我喜欢喝热茶"}, headers=headers)
            exported = client.post("/api/backup/export", json={"passphrase": "long-private-password"}, headers=headers)
            self.assertEqual(exported.status_code, 200, exported.text)
            self.assertNotIn("热茶", exported.text)
            client.delete(f"/api/persona/{id}/memory", headers=headers)
            wrong = client.post("/api/backup/import", json={"passphrase": "wrong-password-123", "archive": exported.json()["archive"], "confirm_replace": True}, headers=headers)
            self.assertEqual(wrong.status_code, 400)
            ok = client.post("/api/backup/import", json={"passphrase": "long-private-password", "archive": exported.json()["archive"], "confirm_replace": True}, headers=headers)
            self.assertEqual(ok.status_code, 200, ok.text)
            self.assertEqual(client.get(f"/api/persona/{id}/notes", headers=headers).json()[0]["text"], "我喜欢喝热茶")

    def test_corpus_and_reminders_are_isolated_by_persona(self):
        headers = {"Authorization": "Bearer secret-for-tests"}
        with TestClient(main.app) as client:
            profiles = client.get("/api/persona", headers=headers).json()["personas"]
            id, other = profiles[0]["id"], profiles[1]["id"]
            corpus = client.post(f"/api/persona/{id}/corpus", headers=headers, json={
                "target_speaker": "阿禾",
                "raw_text": "我: 今天有点累\n阿禾: 先歇会儿，我听你说。\n我: 晚饭吃什么\n阿禾: 煮点热汤吧。",
            })
            self.assertEqual(corpus.status_code, 200, corpus.text)
            self.assertEqual(corpus.json()["imported"], 2)
            self.assertEqual(len(client.get(f"/api/persona/{id}/corpus", headers=headers).json()), 2)
            self.assertEqual(client.get(f"/api/persona/{other}/corpus", headers=headers).json(), [])
            reminder = client.post("/api/reminders", headers=headers, json={
                "persona_id": id, "title": "去散步", "message": "出门走走", "due_at": "2020-01-01T00:00:00Z",
            })
            self.assertEqual(reminder.status_code, 200, reminder.text)
            pending = client.get("/api/reminders/due", headers=headers).json()
            self.assertEqual(len(pending), 1)
            client.post(f"/api/reminders/{pending[0]['id']}/dismiss", headers=headers)
            self.assertEqual(client.get("/api/reminders/due", headers=headers).json(), [])

    def test_consolidation_only_reads_own_history(self):
        headers = {"Authorization": "Bearer secret-for-tests"}
        with TestClient(main.app) as client:
            id = client.get("/api/persona", headers=headers).json()["personas"][0]["id"]
            result = client.post(f"/api/persona/{id}/memory/consolidate", headers=headers, json={
                "conversation_id": "unknown",
            })
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["saved_notes"], [])

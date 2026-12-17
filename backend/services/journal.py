"""Durable per-persona notes. Only direct user statements can become notes."""

import re
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

from models.schemas import NoteRequest, utc_now


def extract_note(message: str) -> NoteRequest | None:
    text = message.strip().rstrip("。！!")
    if (
        not text
        or len(text) > 400
        or re.search(
            r"[?？\n]|别记|不要记|唔好記|密码|密碼|验证码|驗證碼|身份证|銀行卡|银行卡|API.?KEY", text, re.I
        )
    ):
        return None
    explicit = re.match(r"^(?:请|請|幫我|帮我)?(?:记住|記住|記低|记低)[：:，, ]*(.+)", text)
    if explicit and explicit[1].strip("：:，, "):
        return NoteRequest(text=explicit[1].strip())
    if re.fullmatch(r"我叫(?!了|人|你|他|她|过|過)[\w·]{1,24}", text):
        return NoteRequest(text=text)
    if re.match(
        r"^我(?:最|很|好)?(?:喜欢|喜歡|鍾意|钟意|唔鍾意|不喜欢|住在|住喺|的生日是|嘅生日係|對.+過敏|对.+过敏).+",
        text,
    ):
        return NoteRequest(text=text)
    if re.fullmatch(
        r"(?:以后|以後|下次)(?:你|请|請|可唔可以)?(?:说话|說話|講嘢|回复|回覆|回答|跟我聊天|同我傾偈)?"
        r"(?:温柔|溫柔|简短|簡短|幽默|直接|轻松|輕鬆|随意|耐心|慢|短|详细|詳細|正式|严肃|嚴肅)"
        r"(?:一?点|一?點|啲|一些)?(?:吧|啦)?",
        text,
    ):
        return NoteRequest(text=text, kind="style")
    return None


class Journal:
    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(self.connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS notes(
                    id TEXT PRIMARY KEY, persona TEXT NOT NULL, kind TEXT NOT NULL,
                    text TEXT NOT NULL, source TEXT NOT NULL, updated TEXT NOT NULL,
                    UNIQUE(persona, text)
                );
                CREATE TABLE IF NOT EXISTS messages(
                    id INTEGER PRIMARY KEY, persona TEXT NOT NULL, session TEXT NOT NULL,
                    role TEXT NOT NULL, content TEXT NOT NULL, timestamp TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS session_idx ON messages(persona,session,id);
            """)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def list_notes(self, persona: str):
        with closing(self.connect()) as db:
            return [
                dict(row)
                for row in db.execute(
                    "SELECT id,kind,text,source,updated FROM notes WHERE persona=? ORDER BY updated DESC",
                    (persona,),
                )
            ]

    def save(self, persona: str, note: NoteRequest, source="manual", note_id=None):
        with closing(self.connect()) as db, db:
            now = utc_now().isoformat()
            text = note.text.strip()
            if note_id:
                return db.execute(
                    "UPDATE notes SET text=?,kind=?,updated=?,source='manual' WHERE id=? AND persona=?",
                    (text, note.kind, now, note_id, persona),
                ).rowcount
            if source == "chat" and text.startswith(("我叫", "我的生日是", "我嘅生日係")):
                prefix = next(s for s in ("我叫", "我的生日是", "我嘅生日係") if text.startswith(s))
                db.execute(
                    "DELETE FROM notes WHERE persona=? AND source='chat' AND text LIKE ? AND text<>?",
                    (persona, prefix + "%", text),
                )
            return db.execute(
                "INSERT INTO notes VALUES(?,?,?,?,?,?) ON CONFLICT(persona,text) DO NOTHING",
                (uuid.uuid4().hex, persona, note.kind, text, source, now),
            ).rowcount

    def remove(self, persona: str, note_id: str | None = None):
        with closing(self.connect()) as db, db:
            if note_id:
                return db.execute("DELETE FROM notes WHERE persona=? AND id=?", (persona, note_id)).rowcount
            return db.execute("DELETE FROM notes WHERE persona=?", (persona,)).rowcount

    def recall(self, persona: str, query: str):
        # Prefer specific matches, retain recent preferences for short follow-ups.
        def grams(s):
            s = re.sub(r"\s+", "", s.lower())
            return set(zip(s, s[1:]))

        terms = grams(query)
        notes = self.list_notes(persona)
        styles = [n for n in notes if n["kind"] == "style"][:3]
        facts = [n for n in notes if n["kind"] != "style"]
        facts.sort(key=lambda n: len(terms & grams(n["text"])), reverse=True)
        return [{"kind": n["kind"], "text": n["text"]} for n in styles + facts[:6]]

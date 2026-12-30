"""Single-owner encrypted backups. Import only data into the current schema."""
import base64
import json
import re
import secrets
import sqlite3
from contextlib import closing, ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from models.schemas import PersonaSkill
from services.journal import Journal

MAX_ARCHIVE = 64 * 1024 * 1024
AAD = b"xiaoban-backup-v1"
CLONE_DIR = Path("./voice_clones/voxcpm")
TABLES = ("notes", "messages", "style_examples", "reminders", "consolidated_turns")


def _key(passphrase: str, salt: bytes) -> bytes:
    return Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(passphrase.encode())


def export_backup(personas, journal, passphrase: str) -> str:
    with closing(journal.connect()) as db:
        db.execute("BEGIN")
        tables = {name: [list(row) for row in db.execute(f"SELECT * FROM {name}")] for name in TABLES}
    registry = CLONE_DIR / "clones.json"
    clones = json.loads(registry.read_text())["clones"] if registry.exists() else {}
    samples = {}
    for key in clones:
        if not re.fullmatch("[a-f0-9]{12}", key):
            raise ValueError("音色编号无效")
        samples[key] = base64.b64encode((CLONE_DIR / f"{key}.wav").read_bytes()).decode()
    content = json.dumps({
        "profiles": json.loads(personas.storage_path.read_text()),
        "tables": tables, "clones": clones, "samples": samples,
    }, ensure_ascii=False).encode()
    if len(content) > MAX_ARCHIVE:
        raise ValueError("备份超过 64 MB，请先精简本地音色文件。")
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    ciphertext = AESGCM(_key(passphrase, salt)).encrypt(nonce, content, AAD)
    return base64.b64encode(salt + nonce + ciphertext).decode()


def _stage(data, folder):
    payload = data["profiles"]
    profiles = [PersonaSkill.model_validate(item) for item in payload["personas"]]
    ids = {p.id for p in profiles}
    if len(ids) != len(profiles) or payload["active_persona_id"] not in ids:
        raise ValueError("伴侣资料无效")
    if any(not re.fullmatch(r"[A-Za-z0-9_-]+", key) for key in ids):
        raise ValueError("伴侣编号无效")
    (folder / "profiles").write_text(json.dumps(payload, ensure_ascii=False))
    staged = Journal(str(folder / "memory"))
    with closing(staged.connect()) as db, db:
        for table in TABLES:
            fields = db.execute(f"PRAGMA table_info({table})").fetchall()
            placeholders = ",".join("?" for _ in fields)
            db.executemany(f"INSERT INTO {table} VALUES({placeholders})", data["tables"][table])
    voices = folder / "voices"
    voices.mkdir()
    for key, entry in data["clones"].items():
        if not re.fullmatch("[a-f0-9]{12}", key) or entry["clone_id"] != key:
            raise ValueError("音色编号无效")
        entry["audio_file"] = str(CLONE_DIR / f"{key}.wav")
        (voices / f"{key}.wav").write_bytes(base64.b64decode(data["samples"][key], validate=True))
    (voices / "clones.json").write_text(json.dumps({"clones": data["clones"]}))
    return profiles, payload["active_persona_id"]


def import_backup(personas, journal, passphrase: str, archive: str):
    try:
        raw = base64.b64decode(archive, validate=True)
        content = AESGCM(_key(passphrase, raw[:16])).decrypt(raw[16:28], raw[28:], AAD)
        if len(content) > MAX_ARCHIVE:
            raise ValueError("备份过大")
        with TemporaryDirectory(dir=Path(journal.path).parent) as tmp:
            folder = Path(tmp)
            profiles, active = _stage(json.loads(content), folder)
            # Stage each rename on the same filesystem as its destination.
            targets = {"memory": Path(journal.path), "profiles": personas.storage_path, "voices": CLONE_DIR}
            with ExitStack() as staging, ExitStack() as rollback:
                for name, target in targets.items():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    local = Path(staging.enter_context(TemporaryDirectory(dir=target.parent)))
                    source = folder / name
                    if source.stat().st_dev != local.stat().st_dev:
                        import shutil
                        source = Path(shutil.move(source, local / name))
                    previous = local / "previous"
                    if target.exists():
                        target.rename(previous)
                        rollback.callback(previous.rename, target)
                    source.rename(target)
                    rollback.callback(target.rename, source)
                personas.personas = {p.id: p for p in profiles}
                personas.active_persona_id = active
                rollback.pop_all()
    except (InvalidTag, ValueError, OSError, sqlite3.Error, KeyError, TypeError,
            AttributeError, OverflowError, RecursionError) as exc:
        raise ValueError("备份口令错误、数据不兼容或存储不可用") from exc

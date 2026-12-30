import uuid
from contextlib import closing
from datetime import timezone

from fastapi import APIRouter, HTTPException
from models.schemas import ConsolidateRequest, CorpusImportRequest, ReminderCreateRequest, utc_now
from services.companion_memory import consolidate, import_corpus

router = APIRouter(prefix="/api", tags=["companion"])

_personas = None
_memory = None


def configure_companion(personas, memory):
    global _personas, _memory
    _personas, _memory = personas, memory


def check_persona(persona_id):
    if _personas is None or _memory is None:
        raise HTTPException(503, "服务未就绪")
    if not _personas.get_persona(persona_id):
        raise HTTPException(404, "伴侣不存在")
    return _memory.journal


@router.post("/persona/{persona_id}/corpus")
def upload_corpus(persona_id: str, request: CorpusImportRequest):
    journal = check_persona(persona_id)
    try:
        return import_corpus(journal, persona_id, request.raw_text, request.target_speaker or "", request.source)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.get("/persona/{persona_id}/corpus")
def list_corpus(persona_id: str):
    journal = check_persona(persona_id)
    with closing(journal.connect()) as db:
        return [dict(row) for row in db.execute(
            "SELECT id,context,reply,source,updated FROM style_examples WHERE persona=? ORDER BY updated DESC LIMIT 300",
            (persona_id,),
        )]


@router.delete("/persona/{persona_id}/corpus/{example_id}")
def delete_example(persona_id: str, example_id: str):
    journal = check_persona(persona_id)
    with closing(journal.connect()) as db, db:
        deleted = db.execute(
            "DELETE FROM style_examples WHERE persona=? AND id=?", (persona_id, example_id),
        ).rowcount
    if not deleted:
        raise HTTPException(404, "示例不存在")
    return {"success": True}


@router.post("/persona/{persona_id}/memory/consolidate")
async def consolidate_history(persona_id: str, request: ConsolidateRequest):
    journal = check_persona(persona_id)
    try:
        return await consolidate(journal, persona_id, request.conversation_id, request.limit)
    except ValueError as exc:
        raise HTTPException(503, str(exc)) from None


def list_reminders(journal, status="pending", due_only=False):
    sql = "SELECT id,persona AS persona_id,title,message,due_at,status,created_at FROM reminders WHERE status=?"
    if due_only:
        sql += " AND due_at<=?"
    sql += " ORDER BY due_at ASC LIMIT 100"
    with closing(journal.connect()) as db:
        args = (status, utc_now().isoformat()) if due_only else (status,)
        return [dict(row) for row in db.execute(sql, args)]


@router.get("/reminders")
def reminders():
    if _memory is None:
        raise HTTPException(503, "服务未就绪")
    return list_reminders(_memory.journal)


@router.get("/reminders/due")
def due_reminders():
    if _memory is None:
        raise HTTPException(503, "服务未就绪")
    return list_reminders(_memory.journal, due_only=True)


@router.post("/reminders")
def create_reminder(request: ReminderCreateRequest):
    journal = check_persona(request.persona_id)
    if request.due_at.tzinfo is None:
        raise HTTPException(422, "提醒时间必须带时区")
    reminder = {
        "id": uuid.uuid4().hex, "persona_id": request.persona_id,
        "title": request.title.strip(), "message": request.message.strip(),
        "due_at": request.due_at.astimezone(timezone.utc).isoformat(),
        "status": "pending", "created_at": utc_now().isoformat(),
    }
    with closing(journal.connect()) as db, db:
        db.execute(
            "INSERT INTO reminders VALUES(?,?,?,?,?,?,?)",
            (reminder["id"], request.persona_id, reminder["title"], reminder["message"],
             reminder["due_at"], reminder["status"], reminder["created_at"]),
        )
    return reminder


@router.post("/reminders/{reminder_id}/dismiss")
def dismiss_reminder(reminder_id: str):
    if _memory is None:
        raise HTTPException(503, "服务未就绪")
    with closing(_memory.journal.connect()) as db, db:
        updated = db.execute(
            "UPDATE reminders SET status='dismissed' WHERE id=? AND status='pending'", (reminder_id,),
        ).rowcount
    if not updated:
        raise HTTPException(404, "提醒不存在")
    return {"success": True}

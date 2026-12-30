from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StrictBool

from services.backup import export_backup, import_backup

router = APIRouter(prefix="/api/backup", tags=["private backup"])

_personas = None
_memory = None


def configure_backup(personas, memory):
    global _personas, _memory
    _personas, _memory = personas, memory


class ExportRequest(BaseModel):
    passphrase: str = Field(min_length=12, max_length=256)


class ImportRequest(ExportRequest):
    archive: str = Field(min_length=40, max_length=90_000_000)
    confirm_replace: StrictBool


@router.post("/export")
def export_data(request: ExportRequest):
    if _personas is None or _memory is None:
        raise HTTPException(503, "服务未就绪")
    try:
        return {"archive": export_backup(_personas, _memory.journal, request.passphrase)}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@router.post("/import")
def import_data(request: ImportRequest):
    if _memory and _memory.embedding_enabled:
        raise HTTPException(409, "先停用并移走旧的向量索引，再恢复备份")
    if not request.confirm_replace:
        raise HTTPException(400, "需要确认覆盖本机数据")
    if _personas is None or _memory is None:
        raise HTTPException(503, "服务未就绪")
    try:
        import_backup(_personas, _memory.journal, request.passphrase, request.archive)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    return {"success": True}

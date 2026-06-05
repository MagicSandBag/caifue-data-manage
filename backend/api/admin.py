import os
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse

from database import DB_PATH, engine

router = APIRouter(prefix="/api/admin", tags=["运维备份"])


def _require_admin_token(x_admin_token: str | None = Header(default=None, alias="X-Admin-Token")) -> None:
    expected = os.getenv("CAISHANG_ADMIN_TOKEN")
    if not expected:
        raise HTTPException(503, "未配置 CAISHANG_ADMIN_TOKEN，备份接口不可用")
    if x_admin_token != expected:
        raise HTTPException(403, "管理令牌无效")


def _upload_dir() -> Path:
    path = Path(os.getenv("CAISHANG_UPLOAD_DIR", Path(__file__).resolve().parents[2] / "uploads"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def _backup_dir() -> Path:
    root = Path(os.getenv("CAISHANG_BACKUP_DIR", Path(DB_PATH).parent / "backups"))
    root.mkdir(parents=True, exist_ok=True)
    return root


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def _validate_sqlite(path: Path) -> None:
    try:
        with sqlite3.connect(path) as conn:
            result = conn.execute("PRAGMA integrity_check").fetchone()
    except sqlite3.Error as exc:
        raise HTTPException(400, f"上传的数据库无法打开：{exc}") from exc
    if not result or result[0] != "ok":
        raise HTTPException(400, f"上传的数据库完整性检查失败：{result[0] if result else 'unknown'}")


@router.get("/backup/db", dependencies=[Depends(_require_admin_token)])
def download_database():
    db_path = Path(DB_PATH)
    if not db_path.exists():
        raise HTTPException(404, "数据库文件不存在")
    return FileResponse(
        db_path,
        media_type="application/vnd.sqlite3",
        filename=f"caishang-{_timestamp()}.db",
    )


@router.post("/restore/db", dependencies=[Depends(_require_admin_token)])
async def restore_database(file: UploadFile = File(...)):
    suffix = Path(file.filename or "caishang.db").suffix or ".db"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        temp_path = Path(tmp.name)
        while chunk := await file.read(1024 * 1024):
            tmp.write(chunk)

    try:
        _validate_sqlite(temp_path)
        db_path = Path(DB_PATH)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        if db_path.exists():
            shutil.copy2(db_path, _backup_dir() / f"before-restore-{_timestamp()}.db")

        engine.dispose()
        shutil.copy2(temp_path, db_path)
        engine.dispose()
    finally:
        temp_path.unlink(missing_ok=True)

    return {"ok": True, "message": "数据库已恢复，建议重启 Space 让所有连接重新加载"}


@router.get("/backup/uploads", dependencies=[Depends(_require_admin_token)])
def download_uploads():
    upload_dir = _upload_dir()
    archive_base = Path(tempfile.gettempdir()) / f"caishang-uploads-{_timestamp()}"
    archive_path = shutil.make_archive(str(archive_base), "zip", upload_dir)
    return FileResponse(
        archive_path,
        media_type="application/zip",
        filename=f"caishang-uploads-{_timestamp()}.zip",
    )


@router.post("/restore/uploads", dependencies=[Depends(_require_admin_token)])
async def restore_uploads(file: UploadFile = File(...)):
    upload_dir = _upload_dir()
    with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp:
        temp_path = Path(tmp.name)
        while chunk := await file.read(1024 * 1024):
            tmp.write(chunk)

    backup_path = _backup_dir() / f"uploads-before-restore-{_timestamp()}.zip"
    shutil.make_archive(str(backup_path.with_suffix("")), "zip", upload_dir)

    try:
        with zipfile.ZipFile(temp_path) as archive:
            for member in archive.infolist():
                target = (upload_dir / member.filename).resolve()
                if not str(target).startswith(str(upload_dir.resolve())):
                    raise HTTPException(400, "上传压缩包包含非法路径")
            archive.extractall(upload_dir)
    except zipfile.BadZipFile as exc:
        raise HTTPException(400, "上传的 uploads 备份不是有效 zip 文件") from exc
    finally:
        temp_path.unlink(missing_ok=True)

    return {"ok": True, "message": "uploads 已恢复"}

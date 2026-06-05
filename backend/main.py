from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import os

app = FastAPI(title="少儿财商课程管理后台", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = os.getenv("CAISHANG_UPLOAD_DIR", os.path.join(os.path.dirname(__file__), '..', 'uploads'))
os.makedirs(UPLOAD_DIR, exist_ok=True)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


from api.channels import router as channels_router
app.include_router(channels_router)

from api.courses import router as courses_router
app.include_router(courses_router)

from api.students import router as students_router
app.include_router(students_router)

from api.data_import import router as data_import_router
app.include_router(data_import_router)

from api.dashboard import router as dashboard_router
app.include_router(dashboard_router)

from api.settings import router as settings_router
app.include_router(settings_router)

from api.reports import router as reports_router
app.include_router(reports_router)

from api.admin import router as admin_router
app.include_router(admin_router)

from database import engine, Base
from models import *  # noqa: F401, F403

Base.metadata.create_all(bind=engine)

# ─── SQLite 迁移：为已有表添加新列 ───
from sqlalchemy import text
with engine.connect() as conn:
    cols = {row[1] for row in conn.execute(text("PRAGMA table_info(student_records)"))}
    if "progress" not in cols:
        conn.execute(text("ALTER TABLE student_records ADD COLUMN progress INTEGER DEFAULT 0"))
    if "last_play_time" not in cols:
        conn.execute(text("ALTER TABLE student_records ADD COLUMN last_play_time VARCHAR(50)"))

    feishu_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(feishu_settings)"))}
    feishu_migrations = {
        "auth_mode": "ALTER TABLE feishu_settings ADD COLUMN auth_mode VARCHAR(20) NOT NULL DEFAULT 'user'",
        "redirect_uri": "ALTER TABLE feishu_settings ADD COLUMN redirect_uri VARCHAR(500) NOT NULL DEFAULT ''",
        "oauth_scope": "ALTER TABLE feishu_settings ADD COLUMN oauth_scope VARCHAR(500) NOT NULL DEFAULT 'offline_access docx:document:create docx:document:write_only'",
        "user_access_token": "ALTER TABLE feishu_settings ADD COLUMN user_access_token VARCHAR(2000) NOT NULL DEFAULT ''",
        "refresh_token": "ALTER TABLE feishu_settings ADD COLUMN refresh_token VARCHAR(2000) NOT NULL DEFAULT ''",
        "token_expires_at": "ALTER TABLE feishu_settings ADD COLUMN token_expires_at DATETIME",
        "refresh_expires_at": "ALTER TABLE feishu_settings ADD COLUMN refresh_expires_at DATETIME",
        "token_owner": "ALTER TABLE feishu_settings ADD COLUMN token_owner VARCHAR(255) NOT NULL DEFAULT ''",
    }
    for column, statement in feishu_migrations.items():
        if column not in feishu_cols:
            conn.execute(text(statement))

    report_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(reports)"))}
    report_migrations = {
        "channel_id": "ALTER TABLE reports ADD COLUMN channel_id INTEGER",
        "report_type": "ALTER TABLE reports ADD COLUMN report_type VARCHAR(50)",
        "course_type": "ALTER TABLE reports ADD COLUMN course_type VARCHAR(20)",
    }
    for column, statement in report_migrations.items():
        if column not in report_cols:
            conn.execute(text(statement))
    conn.commit()


from database import SessionLocal
from models.prompt_template import PromptTemplate
from services.default_prompts import DEFAULT_OVERALL_REPORT_PROMPT

with SessionLocal() as db:
    default_overall_prompt = db.query(PromptTemplate).filter(
        PromptTemplate.type == "overall",
        PromptTemplate.is_default == True,
    ).first()
    if not default_overall_prompt:
        db.add(PromptTemplate(
            name="综合数据报告默认提示词",
            type="overall",
            content=DEFAULT_OVERALL_REPORT_PROMPT,
            is_default=True,
        ))
        db.commit()


FRONTEND_DIST = os.getenv(
    "CAISHANG_FRONTEND_DIST",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")),
)

if os.path.isdir(FRONTEND_DIST):
    assets_dir = os.path.join(FRONTEND_DIST, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        if full_path.startswith("api/"):
            from fastapi import HTTPException
            raise HTTPException(404, "API endpoint not found")

        requested = os.path.abspath(os.path.join(FRONTEND_DIST, full_path))
        if requested.startswith(os.path.abspath(FRONTEND_DIST)) and os.path.isfile(requested):
            return FileResponse(requested)

        return FileResponse(os.path.join(FRONTEND_DIST, "index.html"))

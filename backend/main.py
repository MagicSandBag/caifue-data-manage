from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os

app = FastAPI(title="少儿财商课程管理后台", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), '..', 'uploads')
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
    conn.commit()

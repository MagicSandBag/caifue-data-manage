from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models.ai_settings import AISettings
from models.feishu_settings import FeishuSettings
from models.prompt_template import PromptTemplate
from schemas.settings import (
    AISettingsUpdate, AISettingsOut, AITestResponse,
    FeishuSettingsUpdate, FeishuSettingsOut, FeishuTestResponse,
    PromptTemplateCreate, PromptTemplateUpdate, PromptTemplateOut,
)
from ai.client import test_connection  # noqa: F401 — AI 连接测试仍需要

from services.feishu import test_feishu_connection

router = APIRouter(prefix="/api/settings", tags=["系统设置"])


# --- AI Settings ---

@router.get("/ai", response_model=AISettingsOut)
def get_ai_settings(db: Session = Depends(get_db)):
    settings = db.query(AISettings).filter(AISettings.is_active == True).first()
    if not settings:
        return AISettingsOut(id=0, provider="openai", base_url="", api_key_preview="", model="", is_active=True, updated_at=None)
    return AISettingsOut(
        id=settings.id, provider=settings.provider, base_url=settings.base_url,
        api_key_preview=settings.api_key[:8] + "****" if len(settings.api_key) > 8 else "****",
        model=settings.model, is_active=settings.is_active, updated_at=settings.updated_at,
    )


@router.put("/ai", response_model=AISettingsOut)
def update_ai_settings(data: AISettingsUpdate, db: Session = Depends(get_db)):
    # 如果 api_key 为空，沿用上一次保存的值
    values = data.model_dump()
    if not values.get("api_key"):
        prev = db.query(AISettings).filter(AISettings.is_active == True).first()
        if prev:
            values["api_key"] = prev.api_key

    db.query(AISettings).update({"is_active": False})
    settings = AISettings(**values, is_active=True)
    db.add(settings)
    db.commit()
    db.refresh(settings)
    return AISettingsOut(
        id=settings.id, provider=settings.provider, base_url=settings.base_url,
        api_key_preview=settings.api_key[:8] + "****" if len(settings.api_key) > 8 else "****",
        model=settings.model, is_active=True, updated_at=settings.updated_at,
    )


@router.post("/ai/test", response_model=AITestResponse)
async def test_ai_settings(db: Session = Depends(get_db)):
    settings = db.query(AISettings).filter(AISettings.is_active == True).first()
    if not settings:
        return AITestResponse(success=False, message="未配置 AI 接口")
    success, message = await test_connection(settings.base_url, settings.api_key, settings.model)
    return AITestResponse(success=success, message=message)


# --- Feishu Settings ---

def _feishu_out(settings: FeishuSettings | None) -> FeishuSettingsOut:
    if not settings:
        return FeishuSettingsOut(
            id=0,
            app_id="",
            app_secret_preview="",
            folder_token="",
            is_active=True,
            updated_at=None,
        )
    return FeishuSettingsOut(
        id=settings.id,
        app_id=settings.app_id,
        app_secret_preview=settings.app_secret[:8] + "****" if settings.app_secret else "",
        folder_token=settings.folder_token,
        is_active=settings.is_active,
        updated_at=settings.updated_at,
    )


@router.get("/feishu", response_model=FeishuSettingsOut)
def get_feishu_settings(db: Session = Depends(get_db)):
    settings = db.query(FeishuSettings).filter(FeishuSettings.is_active == True).first()
    return _feishu_out(settings)


@router.put("/feishu", response_model=FeishuSettingsOut)
def update_feishu_settings(data: FeishuSettingsUpdate, db: Session = Depends(get_db)):
    values = data.model_dump()
    prev = db.query(FeishuSettings).filter(FeishuSettings.is_active == True).first()
    if not values.get("app_secret") and prev:
        values["app_secret"] = prev.app_secret

    db.query(FeishuSettings).update({"is_active": False})
    settings = FeishuSettings(**values, is_active=True)
    db.add(settings)
    db.commit()
    db.refresh(settings)
    return _feishu_out(settings)


@router.post("/feishu/test", response_model=FeishuTestResponse)
def test_feishu_settings(db: Session = Depends(get_db)):
    settings = db.query(FeishuSettings).filter(FeishuSettings.is_active == True).first()
    if not settings:
        return FeishuTestResponse(success=False, message="未配置飞书应用")
    success, message = test_feishu_connection(settings.app_id, settings.app_secret)
    return FeishuTestResponse(success=success, message=message)


# --- Prompt Templates ---

@router.get("/prompts", response_model=list[PromptTemplateOut])
def list_prompts(type: str = None, db: Session = Depends(get_db)):
    query = db.query(PromptTemplate)
    if type:
        query = query.filter(PromptTemplate.type == type)
    return query.order_by(PromptTemplate.created_at.desc()).all()


@router.post("/prompts", response_model=PromptTemplateOut)
def create_prompt(data: PromptTemplateCreate, db: Session = Depends(get_db)):
    template = PromptTemplate(**data.model_dump())
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


@router.put("/prompts/{template_id}", response_model=PromptTemplateOut)
def update_prompt(template_id: int, data: PromptTemplateUpdate, db: Session = Depends(get_db)):
    template = db.query(PromptTemplate).filter(PromptTemplate.id == template_id).first()
    if not template:
        raise HTTPException(404, "模板不存在")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(template, key, value)
    db.commit()
    db.refresh(template)
    return template


@router.delete("/prompts/{template_id}")
def delete_prompt(template_id: int, db: Session = Depends(get_db)):
    template = db.query(PromptTemplate).filter(PromptTemplate.id == template_id).first()
    if not template:
        raise HTTPException(404, "模板不存在")
    db.delete(template)
    db.commit()
    return {"ok": True}

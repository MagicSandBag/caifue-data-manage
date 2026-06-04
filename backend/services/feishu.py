import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import unquote

import httpx


FEISHU_API_BASE = "https://open.feishu.cn/open-apis"
MAX_TEXT_CHARS = 1800
MAX_BLOCKS_PER_REQUEST = 40


@dataclass
class FeishuPushResult:
    document_id: str
    url: str = ""


@dataclass
class FeishuUserTokenResult:
    user_access_token: str
    refresh_token: str
    token_expires_at: datetime | None = None
    refresh_expires_at: datetime | None = None
    token_owner: str = ""


class FeishuError(RuntimeError):
    pass


def normalize_folder_token(value: str | None) -> str:
    raw = unquote((value or "").strip())
    if not raw:
        return ""
    for pattern in (
        r"[?&]folder_token=([A-Za-z0-9_-]+)",
        r"/folder/([A-Za-z0-9_-]+)",
        r"(fld[A-Za-z0-9_-]+)",
    ):
        match = re.search(pattern, raw)
        if match:
            return match.group(1)
    match = re.search(r"(fld[A-Za-z0-9_-]+)", raw)
    if match:
        return match.group(1)
    if "/" in raw or "?" in raw:
        raise FeishuError("目标文件夹 Token 无法识别，请填写飞书文件夹 URL 或 folder_token")
    return raw


def _post_json(url: str, payload: dict, headers: dict | None = None, params: dict | None = None) -> dict:
    try:
        with httpx.Client(timeout=30) as client:
            response = client.post(url, json=payload, headers=headers, params=params)
            data = response.json()
    except httpx.HTTPError as exc:
        raise FeishuError(f"飞书接口请求失败：{exc}") from exc
    except ValueError as exc:
        raise FeishuError("飞书接口返回了无法解析的响应") from exc

    if data.get("code", 0) != 0:
        message = data.get("msg") or "飞书接口调用失败"
        helps = data.get("error", {}).get("helps") or []
        help_text = "；".join(item.get("description", "") for item in helps if item.get("description"))
        if data.get("code") == 1770040 or "folder permission" in message:
            detail = help_text or "无权限在此文件夹下创建文档"
            raise FeishuError(
                f"飞书目标文件夹无权限：{detail}。请在飞书中把该自建应用添加为目标文件夹协作者，"
                "或更换为应用有权限的文件夹；如果不需要指定目录，可以清空目标文件夹 Token。"
            )
        raise FeishuError(help_text or message)
    try:
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise FeishuError(f"飞书接口请求失败：{exc}") from exc
    return data


def get_tenant_access_token(app_id: str, app_secret: str) -> str:
    if not app_id or not app_secret:
        raise FeishuError("请先填写飞书 App ID 和 App Secret")

    data = _post_json(
        f"{FEISHU_API_BASE}/auth/v3/tenant_access_token/internal",
        {"app_id": app_id, "app_secret": app_secret},
    )
    token = data.get("tenant_access_token")
    if not token:
        raise FeishuError("飞书未返回 tenant_access_token")
    return token


def get_app_access_token(app_id: str, app_secret: str) -> str:
    if not app_id or not app_secret:
        raise FeishuError("请先填写飞书 App ID 和 App Secret")

    data = _post_json(
        f"{FEISHU_API_BASE}/auth/v3/app_access_token/internal",
        {"app_id": app_id, "app_secret": app_secret},
    )
    token = data.get("app_access_token")
    if not token:
        raise FeishuError("飞书未返回 app_access_token")
    return token


def _token_expire_time(seconds: int | str | None) -> datetime | None:
    try:
        value = int(seconds or 0)
    except (TypeError, ValueError):
        return None
    if value <= 0:
        return None
    return datetime.utcnow() + timedelta(seconds=max(value - 60, 0))


def _parse_user_token_response(data: dict) -> FeishuUserTokenResult:
    payload = data.get("data") or data
    access_token = payload.get("access_token") or payload.get("user_access_token")
    refresh_token = payload.get("refresh_token")
    if not access_token:
        raise FeishuError("飞书未返回 user_access_token")
    if not refresh_token:
        raise FeishuError("飞书未返回 refresh_token，无法长期使用用户身份同步")

    user_info = payload.get("user_info") or payload.get("user") or {}
    token_owner = (
        user_info.get("name")
        or user_info.get("en_name")
        or user_info.get("open_id")
        or payload.get("open_id")
        or ""
    )

    return FeishuUserTokenResult(
        user_access_token=access_token,
        refresh_token=refresh_token,
        token_expires_at=_token_expire_time(payload.get("expires_in") or payload.get("expire")),
        refresh_expires_at=_token_expire_time(payload.get("refresh_expires_in") or payload.get("refresh_expire")),
        token_owner=token_owner,
    )


def exchange_user_authorization_code(
    app_id: str,
    app_secret: str,
    code: str,
    redirect_uri: str = "",
    code_verifier: str = "",
) -> FeishuUserTokenResult:
    if not code:
        raise FeishuError("请先填写飞书用户授权码")

    payload = {
        "grant_type": "authorization_code",
        "client_id": app_id,
        "client_secret": app_secret,
        "code": code.strip(),
    }
    if redirect_uri:
        payload["redirect_uri"] = redirect_uri.strip()
    if code_verifier:
        payload["code_verifier"] = code_verifier.strip()

    data = _post_json(f"{FEISHU_API_BASE}/authen/v2/oauth/token", payload)
    return _parse_user_token_response(data)


def refresh_user_access_token(app_id: str, app_secret: str, refresh_token: str) -> FeishuUserTokenResult:
    if not refresh_token:
        raise FeishuError("飞书用户授权已失效，请重新授权")

    payload = {
        "grant_type": "refresh_token",
        "client_id": app_id,
        "client_secret": app_secret,
        "refresh_token": refresh_token,
    }
    data = _post_json(f"{FEISHU_API_BASE}/authen/v2/oauth/token", payload)
    return _parse_user_token_response(data)


def test_feishu_connection(app_id: str, app_secret: str) -> tuple[bool, str]:
    try:
        get_tenant_access_token(app_id, app_secret)
    except Exception as exc:
        return False, str(exc)
    return True, "飞书连接成功"


def _extract_document_id(data: dict) -> str:
    document = data.get("data", {}).get("document") or {}
    document_id = (
        document.get("document_id")
        or document.get("documentId")
        or data.get("data", {}).get("document_id")
        or data.get("data", {}).get("documentId")
    )
    if not document_id:
        raise FeishuError("飞书创建文档成功但未返回 document_id")
    return document_id


def _extract_document_url(data: dict, _document_id: str) -> str:
    document = data.get("data", {}).get("document") or {}
    return (
        document.get("url")
        or document.get("document_url")
        or data.get("data", {}).get("url")
        or data.get("data", {}).get("document_url")
        or ""
    )


def _sanitize_title(title: str) -> str:
    safe_title = re.sub(r"[\\/:*?\"<>|]+", " ", (title or "学情报告")).strip()
    return safe_title[:120] or "学情报告"


def _split_text(text: str, limit: int = MAX_TEXT_CHARS) -> list[str]:
    chunks: list[str] = []
    current = ""
    for paragraph in (text or "").splitlines():
        line = paragraph.rstrip()
        if not line:
            if current:
                chunks.append(current.strip())
                current = ""
            continue

        while len(line) > limit:
            if current:
                chunks.append(current.strip())
                current = ""
            chunks.append(line[:limit])
            line = line[limit:]

        next_text = f"{current}\n{line}" if current else line
        if len(next_text) > limit:
            if current:
                chunks.append(current.strip())
            current = line
        else:
            current = next_text
    if current:
        chunks.append(current.strip())
    return chunks or ["报告内容为空"]


def _text_block(content: str) -> dict:
    return {
        "block_type": 2,
        "text": {
            "elements": [
                {
                    "text_run": {
                        "content": content,
                        "text_element_style": {},
                    }
                }
            ],
            "style": {},
        },
    }


def create_report_document_with_access_token(
    access_token: str,
    folder_token: str,
    title: str,
    content: str,
) -> FeishuPushResult:
    if not access_token:
        raise FeishuError("飞书用户 access token 为空，请先完成用户授权")
    headers = {"Authorization": f"Bearer {access_token}"}

    target_folder_token = normalize_folder_token(folder_token)
    payload = {"title": _sanitize_title(title)}
    if target_folder_token:
        payload["folder_token"] = target_folder_token

    create_data = _post_json(
        f"{FEISHU_API_BASE}/docx/v1/documents",
        payload,
        headers=headers,
    )
    document_id = _extract_document_id(create_data)
    document_url = _extract_document_url(create_data, document_id)

    blocks = [_text_block(chunk) for chunk in _split_text(content)]
    for start in range(0, len(blocks), MAX_BLOCKS_PER_REQUEST):
        batch = blocks[start:start + MAX_BLOCKS_PER_REQUEST]
        _post_json(
            f"{FEISHU_API_BASE}/docx/v1/documents/{document_id}/blocks/{document_id}/children",
            {"index": -1, "children": batch},
            headers=headers,
        )
        if start + MAX_BLOCKS_PER_REQUEST < len(blocks):
            time.sleep(0.4)

    return FeishuPushResult(document_id=document_id, url=document_url)


def create_report_document(
    app_id: str,
    app_secret: str,
    folder_token: str,
    title: str,
    content: str,
) -> FeishuPushResult:
    token = get_tenant_access_token(app_id, app_secret)
    return create_report_document_with_access_token(token, folder_token, title, content)

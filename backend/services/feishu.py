import re
import time
from dataclasses import dataclass

import httpx


FEISHU_API_BASE = "https://open.feishu.cn/open-apis"
MAX_TEXT_CHARS = 1800
MAX_BLOCKS_PER_REQUEST = 40


@dataclass
class FeishuPushResult:
    document_id: str
    url: str = ""


class FeishuError(RuntimeError):
    pass


def _post_json(url: str, payload: dict, headers: dict | None = None) -> dict:
    try:
        with httpx.Client(timeout=30) as client:
            response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as exc:
        raise FeishuError(f"飞书接口请求失败：{exc}") from exc
    except ValueError as exc:
        raise FeishuError("飞书接口返回了无法解析的响应") from exc

    if data.get("code", 0) != 0:
        raise FeishuError(data.get("msg") or "飞书接口调用失败")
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


def create_report_document(
    app_id: str,
    app_secret: str,
    folder_token: str,
    title: str,
    content: str,
) -> FeishuPushResult:
    token = get_tenant_access_token(app_id, app_secret)
    headers = {"Authorization": f"Bearer {token}"}

    payload = {"title": _sanitize_title(title)}
    if folder_token:
        payload["folder_token"] = folder_token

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

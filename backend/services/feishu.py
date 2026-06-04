import re
import time
import uuid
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
    return _rich_text_block(2, "text", content)


def _new_block_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


def _rich_text_block(block_type: int, field: str, content: str) -> dict:
    return {
        "block_type": block_type,
        field: {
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


def _strip_inline_markdown(text: str) -> str:
    value = (text or "").strip()
    value = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", value)
    value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
    value = re.sub(r"(`+)(.*?)\1", r"\2", value)
    value = re.sub(r"(\*\*|__)(.*?)\1", r"\2", value)
    value = re.sub(r"(\*|_)(.*?)\1", r"\2", value)
    value = re.sub(r"~~(.*?)~~", r"\1", value)
    return value.strip()


def _parse_markdown_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if not stripped.startswith("|") or not stripped.endswith("|"):
        return []
    cells = [cell.strip() for cell in stripped.strip("|").split("|")]
    return [_strip_inline_markdown(cell) for cell in cells]


def _is_markdown_table_row(line: str) -> bool:
    return len(_parse_markdown_table_row(line)) >= 2


def _is_markdown_table_separator(line: str) -> bool:
    cells = _parse_markdown_table_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells)


def _table_cell_block(content: str) -> tuple[dict, dict]:
    cell_id = _new_block_id("cell")
    text_id = _new_block_id("text")
    text_block = _text_block(content)
    text_block["block_id"] = text_id
    cell_block = {
        "block_id": cell_id,
        "block_type": 32,
        "table_cell": {},
        "children": [text_id],
    }
    return cell_block, text_block


def _markdown_table_block(rows: list[list[str]]) -> dict:
    column_size = max((len(row) for row in rows), default=0)
    normalized_rows = [row + [""] * (column_size - len(row)) for row in rows]
    children: list[str] = []
    descendants: list[dict] = []
    for row in normalized_rows:
        for cell in row:
            cell_block, text_block = _table_cell_block(cell)
            children.append(cell_block["block_id"])
            descendants.extend([cell_block, text_block])
    return {
        "block_id": _new_block_id("table"),
        "block_type": 31,
        "table": {
            "property": {
                "row_size": len(normalized_rows),
                "column_size": column_size,
            }
        },
        "children": children,
        "_descendants": descendants,
    }


def _block_for_markdown_line(line: str) -> dict | None:
    stripped = line.strip()
    if not stripped:
        return None

    heading = re.match(r"^(#{1,6})\s+(.+)$", stripped)
    if heading:
        level = len(heading.group(1))
        return _rich_text_block(2 + level, f"heading{level}", _strip_inline_markdown(heading.group(2)))

    unordered = re.match(r"^[-*+]\s+(.+)$", stripped)
    if unordered:
        return _rich_text_block(12, "bullet", _strip_inline_markdown(unordered.group(1)))

    ordered = re.match(r"^\d+[.)]\s+(.+)$", stripped)
    if ordered:
        return _rich_text_block(13, "ordered", _strip_inline_markdown(ordered.group(1)))

    quote = re.match(r"^>\s?(.+)$", stripped)
    if quote:
        return _rich_text_block(15, "quote", _strip_inline_markdown(quote.group(1)))

    if re.fullmatch(r"[-*_]{3,}", stripped):
        return {"block_type": 22, "divider": {}}

    cells = _parse_markdown_table_row(stripped)
    if cells:
        return _text_block("    ".join(cells))

    return _text_block(_strip_inline_markdown(stripped))


def _render_markdown_blocks(content: str) -> list[dict]:
    blocks: list[dict] = []
    in_code_block = False
    code_lines: list[str] = []
    lines = (content or "").splitlines()
    index = 0

    def flush_code_block():
        if code_lines:
            blocks.append(_text_block("\n".join(code_lines).strip()))
            code_lines.clear()

    while index < len(lines):
        raw_line = lines[index]
        stripped = raw_line.strip()
        if stripped.startswith("```"):
            if in_code_block:
                flush_code_block()
            in_code_block = not in_code_block
            index += 1
            continue
        if in_code_block:
            code_lines.append(raw_line.rstrip())
            index += 1
            continue
        if (
            _is_markdown_table_row(stripped)
            and index + 1 < len(lines)
            and _is_markdown_table_separator(lines[index + 1].strip())
        ):
            table_rows = [_parse_markdown_table_row(stripped)]
            index += 2
            while index < len(lines) and _is_markdown_table_row(lines[index].strip()):
                table_rows.append(_parse_markdown_table_row(lines[index].strip()))
                index += 1
            blocks.append(_markdown_table_block(table_rows))
            continue
        if _is_markdown_table_separator(stripped):
            index += 1
            continue
        block = _block_for_markdown_line(stripped)
        if block:
            blocks.append(block)
        index += 1

    flush_code_block()
    return blocks or [_text_block("报告内容为空")]


def _public_block(block: dict) -> dict:
    return {key: value for key, value in block.items() if key != "_descendants"}


def _append_plain_blocks(document_id: str, blocks: list[dict], headers: dict) -> None:
    if not blocks:
        return
    for start in range(0, len(blocks), MAX_BLOCKS_PER_REQUEST):
        batch = [_public_block(block) for block in blocks[start:start + MAX_BLOCKS_PER_REQUEST]]
        _post_json(
            f"{FEISHU_API_BASE}/docx/v1/documents/{document_id}/blocks/{document_id}/children",
            {"index": -1, "children": batch},
            headers=headers,
        )
        if start + MAX_BLOCKS_PER_REQUEST < len(blocks):
            time.sleep(0.4)


def _append_nested_block(document_id: str, block: dict, headers: dict) -> None:
    root_block = _public_block(block)
    _post_json(
        f"{FEISHU_API_BASE}/docx/v1/documents/{document_id}/blocks/{document_id}/descendant",
        {
            "children_id": [root_block["block_id"]],
            "descendants": [root_block, *block.get("_descendants", [])],
        },
        headers=headers,
    )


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

    pending_plain_blocks: list[dict] = []
    for block in _render_markdown_blocks(content):
        if "_descendants" in block:
            _append_plain_blocks(document_id, pending_plain_blocks, headers)
            pending_plain_blocks = []
            _append_nested_block(document_id, block, headers)
            continue
        pending_plain_blocks.append(block)
    _append_plain_blocks(document_id, pending_plain_blocks, headers)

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

# Feishu Integration AI Playbook

This document is written for AI coding agents working on this repository.

Use it when modifying Feishu authorization, report document creation, or Markdown-to-Feishu rendering. It is intentionally procedural and implementation-focused.

## Repository Context

Project: `caishang-data`

Purpose: Operations dashboard for children's financial literacy courses.

Feishu responsibilities:

- Store Feishu app configuration.
- Complete user OAuth authorization.
- Refresh user access tokens.
- Create Feishu docx documents.
- Push generated AI learning reports into Feishu as readable native documents.

Important files:

```text
backend/services/feishu.py
backend/api/settings.py
backend/api/reports.py
backend/models/feishu_settings.py
backend/schemas/settings.py
backend/tests/test_feishu_service.py
frontend/src/pages/Settings/Feishu.tsx
frontend/src/pages/Reports/index.tsx
docs/feishu-user-auth-design.md
docs/feishu-markdown-rendering-notes.md
```

## High-Level Rules

Follow these rules before touching code:

1. Do not push raw Markdown into Feishu text blocks.
2. Do not rely on frontend-rendered DOM/CSS for Feishu sync.
3. Do not rely on Feishu Markdown conversion as the only path.
4. Convert Markdown semantics into Feishu docx block semantics in the backend.
5. Use user access tokens for report sync, not tenant access tokens.
6. Use `/children` for flat blocks.
7. Use `/descendant` for nested blocks such as tables.
8. After changing backend Feishu logic, run backend unit tests.
9. Tell the user to restart the backend if runtime behavior still reflects old code.

## Current Feishu Auth Model

The report sync path uses Feishu user identity.

Do not switch it back to tenant identity unless explicitly requested.

### Why User Token

Tenant token creates documents as the app. If creating inside a specific folder, that folder must grant permission to the app.

User token creates documents as the authorized user. If the user has edit permission on the target folder, sync behaves as operations staff expect.

### Required OAuth Scopes

Default scope:

```text
offline_access docx:document:create docx:document:write_only
```

Meanings:

- `offline_access`: required to get and use refresh tokens.
- `docx:document:create`: required to create docx documents.
- `docx:document:write_only`: required to write document blocks.

### Auth Flow

Frontend:

```text
frontend/src/pages/Settings/Feishu.tsx
```

Backend:

```text
backend/api/settings.py
backend/services/feishu.py
```

Flow:

1. Save `app_id`, `app_secret`, `folder_token`, `redirect_uri`, `oauth_scope`.
2. Frontend builds Feishu OAuth URL:

```text
https://accounts.feishu.cn/open-apis/authen/v1/authorize
```

3. Feishu redirects back to `redirect_uri?code=...`.
4. Frontend sends code to:

```http
POST /api/settings/feishu/user-authorize
```

5. Backend calls:

```http
POST https://open.feishu.cn/open-apis/authen/v2/oauth/token
```

6. Backend stores:

```text
user_access_token
refresh_token
token_expires_at
refresh_expires_at
token_owner
```

7. Report sync refreshes token if needed before creating the document.

### Token Refresh Rule

In `backend/api/reports.py`, `_get_valid_feishu_user_access_token` refreshes the token when:

- `user_access_token` is empty.
- `token_expires_at` is empty.
- token expires within 5 minutes.

If auth fails, return a user-readable HTTP 400 asking for re-authorization.

## Feishu Document Creation

Main entry:

```python
create_report_document_with_access_token(
    access_token,
    folder_token,
    title,
    content,
)
```

Location:

```text
backend/services/feishu.py
```

Document creation API:

```http
POST https://open.feishu.cn/open-apis/docx/v1/documents
Authorization: Bearer {user_access_token}
```

Payload:

```json
{
  "title": "Report title",
  "folder_token": "optional_folder_token"
}
```

Important:

- `folder_token` belongs in JSON body, not query params.
- `normalize_folder_token` accepts a folder URL or raw folder token.
- `_sanitize_title` strips invalid filesystem-like characters and truncates long titles.

## Markdown Rendering Strategy

Current strategy:

```text
Markdown text -> backend parser -> Feishu native blocks -> Feishu docx API
```

Core function:

```python
_render_markdown_blocks(content: str) -> list[dict]
```

Do not replace this with direct text splitting.

Legacy code `_split_text` may exist from the old raw-text implementation. Do not use it for report sync.

## Markdown-To-Block Mapping

Use these mappings:

| Markdown | Feishu block_type | Field |
| --- | --- | --- |
| Paragraph | `2` | `text` |
| `# H1` | `3` | `heading1` |
| `## H2` | `4` | `heading2` |
| `### H3` | `5` | `heading3` |
| `#### H4` | `6` | `heading4` |
| `##### H5` | `7` | `heading5` |
| `###### H6` | `8` | `heading6` |
| `- item` / `* item` | `12` | `bullet` |
| `1. item` | `13` | `ordered` |
| `> quote` | `15` | `quote` |
| `---` | `22` | `divider` |
| GFM table | `31` | `table` |
| Table cell | `32` | `table_cell` |

Text block template:

```python
{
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
```

Heading/list/quote blocks use the same rich text shape but a different `block_type` and field name.

## Inline Markdown Handling

Current implementation strips inline Markdown markers and keeps readable text.

Expected behavior:

| Input | Output |
| --- | --- |
| `**bold**` | `bold` |
| `*italic*` | `italic` |
| `` `code` `` | `code` |
| `[label](url)` | `label` |
| `![alt](url)` | `alt` |
| `~~deleted~~` | `deleted` |

Do not add rich text styling casually. If adding bold/link support, add tests first.

## Table Implementation

Tables are the most important trap.

Do not render Markdown tables as aligned text.

Do not write table blocks with `/children` only.

Feishu table requires nested blocks:

```text
table block
  table_cell block
    text block
```

### Markdown Table Recognition

Recognize standard GFM tables:

```markdown
| Metric | Value |
| --- | --- |
| Completion | 80% |
```

Rules:

1. Current line must parse as a pipe table row with at least 2 cells.
2. Next line must be a separator row like `| --- | --- |`.
3. First row becomes the first table row.
4. Separator row is skipped.
5. Following pipe rows become data rows.
6. Pad shorter rows to the maximum column count with empty strings.

### Table Block Shape

Root table block:

```python
{
    "block_id": "table_xxx",
    "block_type": 31,
    "table": {
        "property": {
            "row_size": row_count,
            "column_size": column_count,
        }
    },
    "children": ["cell_1", "cell_2"],
    "_descendants": [...]
}
```

Cell block:

```python
{
    "block_id": "cell_1",
    "block_type": 32,
    "table_cell": {},
    "children": ["text_1"]
}
```

Text child:

```python
{
    "block_id": "text_1",
    "block_type": 2,
    "text": {...}
}
```

Internal field:

```text
_descendants
```

This is local-only. Strip it before sending root blocks to Feishu.

## Write APIs

### Flat Blocks

Use:

```http
POST /open-apis/docx/v1/documents/{document_id}/blocks/{document_id}/children
```

Payload:

```json
{
  "index": -1,
  "children": [...]
}
```

Use this for:

- text
- headings
- bullet lists
- ordered lists
- quote
- divider

### Nested Blocks

Use:

```http
POST /open-apis/docx/v1/documents/{document_id}/blocks/{document_id}/descendant
```

Payload:

```json
{
  "children_id": ["table_xxx"],
  "descendants": [
    {"block_id": "table_xxx", "...": "..."},
    {"block_id": "cell_1", "...": "..."},
    {"block_id": "text_1", "...": "..."}
  ]
}
```

Use this for:

- tables
- future nested structures

### Preserve Document Order

Current logic:

1. Iterate blocks from `_render_markdown_blocks`.
2. Accumulate flat blocks in `pending_plain_blocks`.
3. When a nested block appears:
   - flush pending flat blocks with `/children`
   - write nested block with `/descendant`
   - clear pending list
4. Flush remaining flat blocks at the end.

This preserves source order.

Do not batch all flat blocks first and tables later. That will move tables to the wrong position.

## Error Handling

All Feishu POSTs go through:

```python
_post_json(url, payload, headers=None, params=None)
```

Expected behavior:

- Parse JSON.
- If Feishu `code != 0`, raise `FeishuError`.
- Special-case folder permission errors with actionable message.
- Call `response.raise_for_status()`.

Common errors:

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| raw Markdown appears in Feishu | backend still running old code or sync path bypasses `_render_markdown_blocks` | restart backend, inspect `create_report_document_with_access_token` |
| document created but empty | write API failed after create | inspect backend exception/logs |
| no folder permission | user lacks target folder edit permission or wrong identity mode | verify user auth and folder permissions |
| OAuth callback fails | redirect URI mismatch | match frontend setting and Feishu console exactly |
| token refresh fails | refresh token expired or app secret changed | re-authorize user |
| table not table | table written through `/children` or Markdown parser did not identify GFM table | add/adjust test |

## Testing Requirements

Always update tests when changing Feishu rendering.

Run:

```bash
python -m unittest backend.tests.test_feishu_service
python -m unittest discover backend\tests
```

Current service tests should cover:

- folder token extraction
- folder token sent in document create body
- Markdown heading/list rendered as Feishu blocks
- Markdown syntax removed from text content
- table rendered as Feishu table block
- table sync uses `/descendant`

Test samples should prefer ASCII strings.

Reason: Some historical Python files in this repo displayed Chinese text with encoding issues in Windows terminals. Business code still handles Chinese report content, but tests are more stable with ASCII samples.

## Implementation Checklist For Future AI Agents

When asked to modify Feishu sync:

1. Read `backend/services/feishu.py`.
2. Read `backend/tests/test_feishu_service.py`.
3. If the request touches OAuth/settings, read:

```text
backend/api/settings.py
frontend/src/pages/Settings/Feishu.tsx
docs/feishu-user-auth-design.md
```

4. If the request touches document formatting, read:

```text
docs/feishu-markdown-rendering-notes.md
```

5. Write or update failing tests first.
6. Implement the smallest behavior change.
7. Run service tests.
8. Run backend test discovery.
9. In final response, mention backend restart if user needs to manually verify in browser.

## Do Not Do These Things

Do not:

- Send `report.content` directly as a single text block.
- Reintroduce `_split_text(content)` as the report sync renderer.
- Convert Markdown on the frontend and send HTML/DOM to backend.
- Store Feishu tokens in frontend state only.
- Put `folder_token` in query params for document creation.
- Use app/tenant token for normal report sync unless the user explicitly asks.
- Write tables through `/children` only.
- Leave `_descendants` inside flat `/children` payloads.
- Assume `localhost` and `127.0.0.1` are interchangeable in OAuth redirect URIs.
- Claim success without running tests.

## Known Good Runtime Path

Report sync endpoint:

```text
POST /api/reports/{report_id}/push-feishu
```

Path through backend:

```text
api/reports.py
  push_report_to_feishu
  _get_valid_feishu_user_access_token
services/feishu.py
  create_report_document_with_access_token
  _render_markdown_blocks
  _append_plain_blocks
  _append_nested_block
```

If a new Feishu document still shows raw Markdown, inspect this path first.

## Minimal Debugging Script Idea

If behavior is unclear, monkeypatch `_post_json` in a unit test and capture outgoing payloads.

Pattern:

```python
calls = []
original_post_json = feishu._post_json

def fake_post_json(url, payload, headers=None, params=None):
    calls.append({"url": url, "payload": payload})
    if url.endswith("/docx/v1/documents"):
        return {"data": {"document": {"document_id": "doc_token", "url": "https://example/doc"}}}
    return {"data": {}}

feishu._post_json = fake_post_json
try:
    feishu.create_report_document_with_access_token("token", "", "Report", markdown)
finally:
    feishu._post_json = original_post_json
```

Assert against:

- URLs called.
- Whether `/children` or `/descendant` is used.
- `block_type`.
- no raw Markdown markers in text content.

## Current Success Definition

A successful Feishu report sync means:

- Document is created using user token.
- Document is placed in target folder when folder token is configured.
- Headings appear as Feishu headings.
- Lists appear as Feishu lists.
- Quotes appear as Feishu quotes.
- Tables appear as Feishu native tables.
- Raw Markdown syntax is not visible in ordinary report content.

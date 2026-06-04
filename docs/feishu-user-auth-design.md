# 飞书用户身份授权与学情报告同步设计

## 背景

学情报告生成后，需要一键同步为飞书云文档，并创建到运营指定的飞书文件夹中。

飞书创建新版文档接口支持两种身份：

- `tenant_access_token`：应用身份。
- `user_access_token`：用户身份。

项目最初使用 `tenant_access_token`。这种方式可以拿到应用 token，也能在应用有权限的位置创建文档，但存在一个核心限制：如果要创建到指定文件夹，目标文件夹必须显式授权给该应用。实际使用中，运营更自然的预期是“我有这个文件夹编辑权限，就能把报告同步进去”。因此最终设计改为使用 `user_access_token`，让授权用户作为文档所有者创建文档。

参考文档：

- [飞书创建新版文档接口](https://open.feishu.cn/document/server-docs/docs/docs/docx-v1/document/create)

## 关键结论

最终同步方案：

- App ID / App Secret 仍用于 OAuth 应用配置。
- 用户通过飞书 OAuth 完成授权。
- 后端保存 `user_access_token` 和 `refresh_token`。
- 同步报告时，后端自动刷新用户 token。
- 创建文档时使用 `Authorization: Bearer {user_access_token}`。
- 文档创建到目标文件夹时，权限按“授权用户”的文件夹编辑权限判断。

这样文档所有者是授权用户，不再依赖“目标文件夹是否给应用授权”。

## 权限要求

飞书开发者后台需要配置：

- 机器人能力：用于应用具备飞书交互基础能力。
- 权限：
  - `docx:document:create`：创建新版文档。
  - `docx:document:write_only`：向文档写入内容。
  - `offline_access`：获取 refresh token，支持长期刷新用户身份 token。
- 重定向 URL：
  - 必须与系统设置中的“用户授权回调地址”完全一致。
  - 本地开发常用：`http://localhost:5173/settings/feishu`
  - `localhost` 和 `127.0.0.1` 在飞书看来不是同一个地址，必须保持一致。

## 飞书后台配置步骤

用户身份授权依赖飞书后台的 OAuth 重定向地址配置。仅开通权限不够，还必须把系统里的回调地址登记到飞书应用后台。

推荐配置流程：

1. 打开飞书开放平台，进入当前项目使用的应用。
2. 确认应用的 App ID 与系统设置中填写的 App ID 完全一致。
3. 在权限管理中开通：
   - `docx:document:create`
   - `docx:document:write_only`
   - `offline_access`
4. 在安全设置 / OAuth / 重定向 URL 配置中添加：

```text
http://localhost:5173/settings/feishu
```

如果本地前端实际访问的是 `http://127.0.0.1:5173`，则需要配置：

```text
http://127.0.0.1:5173/settings/feishu
```

两者不能混用。系统设置页里的“用户授权回调地址”和飞书后台配置必须逐字一致，包括协议、域名、端口、路径。

配置完成后，回到系统设置页保存同一个回调地址，再打开用户授权链接。

目标文件夹要求：

- 授权用户必须对目标文件夹有编辑权限。
- 系统可以填写文件夹 URL，也可以填写 folder token。
- 从飞书文件夹 URL 中提取 token，例如：

```text
https://sample.feishu.cn/drive/folder/{folder_token}
```

## 为什么不用应用身份

应用身份调用创建文档：

```http
POST https://open.feishu.cn/open-apis/docx/v1/documents
Authorization: Bearer {tenant_access_token}
Content-Type: application/json; charset=utf-8
```

请求体：

```json
{
  "title": "文档标题",
  "folder_token": "{folder_token}"
}
```

如果目标文件夹没有授权给应用，飞书会返回类似错误：

```json
{
  "code": 1770040,
  "msg": "no folder permission"
}
```

这说明 App ID / App Secret 是正确的，但应用身份没有目标文件夹权限。对运营用户来说，这个授权模型不直观，所以改为用户身份。

## 用户身份授权流程

### 1. 保存飞书应用配置

系统设置页保存：

- `app_id`
- `app_secret`
- `folder_token`
- `redirect_uri`
- `oauth_scope`

默认 scope：

```text
offline_access docx:document:create docx:document:write_only
```

### 2. 打开用户授权链接

前端根据配置生成授权链接：

```text
https://accounts.feishu.cn/open-apis/authen/v1/authorize
  ?response_type=code
  &client_id={app_id}
  &redirect_uri={redirect_uri}
  &scope=offline_access docx:document:create docx:document:write_only
  &state=caifue_feishu_user_auth
```

用户在飞书页面完成授权后，飞书会跳回：

```text
{redirect_uri}?code={authorization_code}&state=caifue_feishu_user_auth
```

前端会读取 URL 中的 `code`，并自动填入“飞书授权码 code”输入框。正常情况下用户不需要手动寻找或复制授权码；只有飞书没有正常跳回系统页面，或者浏览器没有保留 URL 参数时，才需要从回调 URL 中手动复制 `code`。

### 3. 后端用 code 换用户 token

前端调用：

```http
POST /api/settings/feishu/user-authorize
```

请求体：

```json
{
  "code": "{authorization_code}",
  "redirect_uri": "http://localhost:5173/settings/feishu"
}
```

后端调用飞书 OAuth token 接口，换取：

- `user_access_token`
- `refresh_token`
- `expires_in`
- `refresh_expires_in`
- 授权用户信息

这些信息保存到 `feishu_settings` 表。

### 4. 同步报告时自动刷新 token

报告同步接口：

```http
POST /api/reports/{report_id}/push-feishu
```

后端逻辑：

1. 查询报告，要求报告状态为 `completed`。
2. 查询当前激活的飞书配置。
3. 检查是否已完成用户授权。
4. 如果 `user_access_token` 缺失或即将过期，使用 `refresh_token` 刷新。
5. 使用有效的 `user_access_token` 创建飞书文档。
6. 将报告 Markdown 内容拆分为多个文本块写入文档。

### 5. 创建文档

使用用户身份：

```http
POST https://open.feishu.cn/open-apis/docx/v1/documents
Authorization: Bearer {user_access_token}
Content-Type: application/json; charset=utf-8
```

请求体：

```json
{
  "title": "学情报告标题",
  "folder_token": "{folder_token}"
}
```

成功后飞书返回：

```json
{
  "code": 0,
  "data": {
    "document_id": "xxxx",
    "url": "https://feishu.cn/docx/xxxx"
  },
  "msg": "success"
}
```

## 系统实现设计

### 数据模型

`feishu_settings` 增加用户授权相关字段：

```text
auth_mode
redirect_uri
oauth_scope
user_access_token
refresh_token
token_expires_at
refresh_expires_at
token_owner
```

SQLite 项目没有独立迁移工具，因此在 `backend/main.py` 中通过 `ALTER TABLE` 做兼容迁移。

### 后端服务层

核心文件：

```text
backend/services/feishu.py
```

主要能力：

- `normalize_folder_token`：从 URL 或原始输入中提取 folder token。
- `exchange_user_authorization_code`：用授权码换用户 token。
- `refresh_user_access_token`：用 refresh token 刷新用户 token。
- `create_report_document_with_access_token`：使用传入的 access token 创建文档。
- `_post_json`：统一处理飞书错误码，将常见权限错误转为可读提示。

### 后端 API

配置相关：

```text
GET  /api/settings/feishu
PUT  /api/settings/feishu
POST /api/settings/feishu/test
POST /api/settings/feishu/user-authorize
```

报告同步：

```text
POST /api/reports/{report_id}/push-feishu
```

### 前端配置页

核心文件：

```text
frontend/src/pages/Settings/Feishu.tsx
```

页面提供：

- 保存飞书配置。
- 测试 App ID / App Secret 是否可用。
- 打开用户授权链接。
- 自动读取回调 URL 中的授权码，并完成授权。
- 在自动读取失败时，允许手动粘贴授权码。
- 显示用户授权状态。

### 前端报告页

核心文件：

```text
frontend/src/pages/Reports/index.tsx
```

同步飞书时：

- 显示“正在同步到飞书...”。
- 成功后提示同步成功。
- 失败后展示后端返回的具体原因。

## 时序图

```mermaid
sequenceDiagram
  participant U as 运营用户
  participant F as 前端
  participant B as 后端
  participant L as 飞书 OAuth
  participant D as 飞书文档 API

  U->>F: 保存 App ID / Secret / folder_token / redirect_uri
  F->>B: PUT /api/settings/feishu
  B-->>F: 保存成功

  U->>F: 打开用户授权链接
  F->>L: 跳转授权页
  L-->>F: redirect_uri?code=xxx

  U->>F: 点击完成用户授权
  F->>B: POST /api/settings/feishu/user-authorize
  B->>L: 用 code 换 user_access_token 和 refresh_token
  L-->>B: token 信息
  B-->>F: 用户授权成功

  U->>F: 同步飞书
  F->>B: POST /api/reports/{id}/push-feishu
  B->>B: 检查/刷新 user_access_token
  B->>D: 用 user_access_token 创建文档
  D-->>B: document_id / url
  B->>D: 写入报告内容块
  D-->>B: 写入成功
  B-->>F: 同步成功
```

## 常见问题

### 授权链接打开报错

优先检查：

- 系统保存的 App ID 是否就是你在飞书后台开权限的应用。
- `redirect_uri` 是否和飞书后台配置完全一致。
- 飞书后台是否已经登记该 `redirect_uri`。
- scope 是否为：

```text
offline_access docx:document:create docx:document:write_only
```

### 同步提示“请先完成飞书用户授权”

说明系统还没有保存 `user_access_token` / `refresh_token`。

处理方式：

1. 在飞书配置页点击“打开用户授权链接”。
2. 完成授权。
3. 正常情况下系统会自动读取回调 URL 中的 `code`。
4. 如果输入框没有自动出现 code，再从回调 URL 中手动复制 `code` 到“飞书授权码 code”。
5. 点击“完成用户授权”。

### 同步提示目标文件夹无权限

使用用户身份时，说明授权用户对该文件夹没有编辑权限。

处理方式：

- 给授权用户添加目标文件夹编辑权限。
- 或换一个授权用户重新授权。
- 或清空目标文件夹 Token，让文档创建到默认位置。

### App ID 不一致

飞书后台开权限的应用和系统里保存的 App ID 必须一致。

例如系统里保存：

```text
cli_saved_in_system
```

但官方文档链接或后台当前应用是：

```text
cli_current_in_feishu_console
```

这种情况下授权一定会失败或权限不匹配，需要在系统设置中改成同一个应用的 App ID / App Secret。

## 安全注意事项

- `app_secret`、`user_access_token`、`refresh_token` 都只保存在本地 SQLite 数据库中。
- `data/caishang.db` 不应提交到 GitHub。
- 前端只显示 `app_secret_preview` 和授权状态，不返回完整密钥。
- 若怀疑 token 泄露，应在飞书后台重置 App Secret，并重新完成用户授权。

## 验证清单

后端：

```bash
python -m unittest discover backend\tests
```

前端：

```bash
cd frontend
npm run build
```

手工验证：

1. 系统设置中保存飞书配置。
2. 打开用户授权链接。
3. 完成飞书授权，确认系统自动识别回调 URL 中的 code。
4. 点击“完成用户授权”，直到页面显示已授权。
5. 生成一份学情报告。
6. 点击“同步飞书”。
7. 在目标文件夹确认文档创建成功。

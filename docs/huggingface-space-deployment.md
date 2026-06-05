# Hugging Face Space 部署与数据同步

本项目的 Hugging Face Space 部署目录：

`C:\Users\28412\Desktop\claude-project\codex\caishang`

线上地址：

`https://hanskk-caishang.hf.space`

## 部署架构

Space 使用 `sdk: docker`，只暴露一个端口 `7860`。

Dockerfile 使用两阶段构建：

1. Node 阶段构建 `frontend/dist`。
2. Python 阶段运行 FastAPI。
3. FastAPI 同时提供 `/api/*` 接口和 React 静态页面。

## 线上持久化路径

必须在 Hugging Face Space Settings 中启用 Persistent Storage。

运行时路径：

- SQLite 数据库：`/data/caishang.db`
- 上传文件：`/data/uploads`
- 自动备份：`/data/backups`

代码镜像更新不会覆盖 `/data`，所以不要把真实数据库提交进 Space Git 仓库。

## 必需 Secret

在 Space Settings -> Variables and secrets 中配置：

- `CAISHANG_ADMIN_TOKEN`

这个 token 用于本地同步数据库和 uploads，不能提交到代码仓库。

## 飞书配置

飞书 OAuth 回调地址使用线上地址：

`https://hanskk-caishang.hf.space/settings/feishu`

飞书 App 后台也要把这个 URL 加入重定向地址白名单。

## 数据同步

本地脚本：

`scripts/sync_space_data.py`

从 Space 下载线上数据到本地备份目录：

```bash
python scripts/sync_space_data.py download --space-url https://hanskk-caishang.hf.space --token <CAISHANG_ADMIN_TOKEN>
```

把本地数据上传到 Space：

```bash
python scripts/sync_space_data.py upload --space-url https://hanskk-caishang.hf.space --token <CAISHANG_ADMIN_TOKEN>
```

默认上传：

- `data/caishang.db`
- `uploads/`

默认下载到：

- `space-backups/`

## 推荐升级流程

每次更新 Space 代码前：

1. 先下载线上数据备份。
2. 提交并推送 Space 代码。
3. 等 Space 自动重建完成。
4. 打开页面检查数据是否仍在。
5. 如果数据异常，用本地备份执行 `upload` 恢复。

## 当前策略

真实数据不进 Git。

首次上线时，先推送代码到 Space，设置 `CAISHANG_ADMIN_TOKEN` 并启用 Persistent Storage，然后执行：

```bash
python scripts/sync_space_data.py upload --space-url https://hanskk-caishang.hf.space --token <CAISHANG_ADMIN_TOKEN>
```

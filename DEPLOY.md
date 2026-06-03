# caishang-data 部署说明

> 最后更新：2026-06-02

---

## 一、环境要求

| 依赖 | 版本 |
|------|------|
| Python | ≥ 3.10 |
| Node.js | ≥ 18 |
| npm | ≥ 9 |
| SQLite | 随 Python 自带 |

---

## 二、本地开发环境启动

### 后端

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

后端运行在 `http://localhost:8000`，API 文档访问 `http://localhost:8000/docs`。

### 前端

```bash
cd frontend
npm install
npm run dev
```

前端运行在 `http://localhost:5173`，自动代理 `/api` 请求到后端。

### 启动顺序

1. 先启动后端（端口 8000）
2. 再启动前端（端口 5173）
3. 浏览器访问 `http://localhost:5173`

---

## 三、生产构建

### 前端构建

```bash
cd frontend
npm run build
```

输出到 `frontend/dist/` 目录，生成静态 HTML/JS/CSS 文件。

### 后端托管前端（推荐）

将 `frontend/dist/` 目录由 FastAPI 直接托管：

在 `backend/main.py` 中添加：

```python
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# 挂载静态资源
app.mount("/assets", StaticFiles(directory="../frontend/dist/assets"), name="assets")

@app.get("/{full_path:path}")
async def serve_frontend(full_path: str):
    return FileResponse("../frontend/dist/index.html")
```

然后只需启动后端即可：

```bash
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000
```

### Nginx 反向代理（可选）

```nginx
server {
    listen 80;
    server_name your-domain.com;

    # 前端静态文件
    location / {
        root /path/to/caishang-data/frontend/dist;
        try_files $uri $uri/ /index.html;
    }

    # API 代理到后端
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

---

## 四、数据目录

| 目录 | 用途 | 备份建议 |
|------|------|----------|
| `data/caishang.db` | SQLite 数据库 | **必须定期备份** |
| `uploads/` | 上传的 xlsx/csv 临时文件 | 可选 |
| `直播/` | 原始直播 xlsx 数据归档 | 可选 |
| `用户名单/` | 学员名册归档 | 可选 |

### 数据库备份

```bash
# 手动备份（SQLite 在线备份）
sqlite3 data/caishang.db ".backup data/caishang_backup.db"

# 或直接复制（需先停止服务）
cp data/caishang.db data/caishang_$(date +%Y%m%d).db
```

---

## 五、AI 配置

系统支持 OpenAI 兼容协议，可对接以下服务：

- **DeepSeek** — `https://api.deepseek.com/v1`
- **通义千问** — `https://dashscope.aliyuncs.com/compatible-mode/v1`
- **OpenAI** — `https://api.openai.com/v1`

在系统设置 → AI 配置页面中填入 API Key 和 Base URL 即可。

---

## 六、常见问题

### Q: 前端启动后接口返回 404？
**A:** 确保后端已启动且运行在 8000 端口。检查 `vite.config.ts` 中 proxy 配置是否正确。

### Q: 数据库迁移怎么处理？
**A:** 项目使用 SQLAlchemy `create_all`，模型变更后重启后端会自动创建新表/新列。**注意**：SQLite 不支持 DROP COLUMN，已有列不会被删除。

### Q: xlsx 导入失败？
**A:** 确认 xlsx 文件来自小鹅通导出，格式为标准直播/录播数据表。查看后端日志获取详细错误信息。

### Q: AI 报告生成不了？
**A:** 检查：1）系统设置中 AI 配置是否已填写；2）API Key 是否有效；3）后端日志中是否有调用失败信息。

# caifue-data-manage

皂富鹅财商运营后台。项目面向少儿财商课程运营团队，覆盖渠道学员管理、排课、日常数据导入、运营数据看板、学情报告生成，以及报告推送到飞书文档。

## 功能模块

- 数据看板：按渠道查看学员规模、到课、完课、风险渠道和运营待办。
- 渠道学员：维护渠道学员、查看单渠道学员状态和课程学习数据。
- 排课管理：按渠道管理直播课、录播课和课程日期。
- 日常数据：先选择渠道，再选择直播/录播课程并导入小鹅通导出数据。
- 学情报告：先约束渠道，再生成大综合、直播汇总、录播汇总或单课报告。
- 系统设置：配置 AI 接口、飞书应用和报告提示词模板。

## 技术栈

- 前端：React 19、TypeScript 6、Vite 8、Ant Design 5、ECharts
- 后端：FastAPI、SQLAlchemy、SQLite
- 数据导入：openpyxl
- AI 接口：OpenAI 兼容协议，支持 DeepSeek、通义千问、OpenAI 或自定义兼容服务
- 报告渲染：react-markdown、remark-gfm

## 项目结构

```text
backend/              FastAPI 后端服务
  ai/                 AI 接口调用
  api/                API 路由
  importers/          xlsx/csv 解析
  models/             SQLAlchemy 模型
  schemas/            Pydantic schema
  services/           统计、报告、飞书推送等业务逻辑
frontend/             React + Ant Design 前端
  src/components/     通用组件
  src/layouts/        后台布局
  src/pages/          业务页面
  src/services/       API 请求封装
docs/                 设计和实施文档
```

## 本地启动

### 后端

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

后端会自动创建 `data/caishang.db`。该数据库只用于本地运行，不会提交到仓库。

### 前端

```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`。前端通过 Vite 代理访问 `http://localhost:8000/api`。

## 生产构建

```bash
cd frontend
npm run build
```

构建产物位于 `frontend/dist/`，可由 Nginx 或 FastAPI 静态托管。

## 本地数据和敏感配置

以下内容不会提交到 GitHub：

- `data/`：SQLite 数据库，包括 AI Key、飞书 App Secret、业务数据和导入记录。
- `uploads/`：用户上传的 xlsx/csv 临时文件。
- `测试数据/`、`直播/`、`录播/`、`用户名单/`：本地样本数据和原始导出文件。
- `output/`：本地生成的临时报告。
- `.env*`、`AGENTS.md`、截图和其他本地运行产物。

AI 配置和飞书配置都通过“系统设置”页面写入本地 SQLite 数据库。首次启动新环境后，需要在页面中重新配置。

## 飞书推送

在“系统设置 / 飞书配置”中填写飞书自建应用的 `App ID`、`App Secret` 和可选的目标文件夹 token。应用需要具备云文档创建和编辑权限。报告生成完成后，可在“学情报告”列表中点击“飞书”将报告创建为飞书云文档。

## 数据导入原则

系统使用小鹅通直播/录播导出的 xlsx/csv 和手工录入的学员名册。导入流程以渠道为第一层约束，避免在大量渠道和课程中误选：

1. 选择渠道。
2. 选择直播数据或录播数据。
3. 选择该渠道下对应类型的课程。
4. 上传并解析文件。
5. 预览匹配结果并确认导入。

学员匹配策略为：手机号精确匹配、昵称精确匹配、昵称模糊匹配，最后创建新学员。

## 常用命令

```bash
# 后端语法检查
python -m compileall backend

# 前端构建检查
cd frontend
npm run build
```

# Web 后台（CLI 同源）

基于当前主线 `sau_commands` / `uploader` 的管理后台，与 `sau` CLI 共用 cookie 路径：

```text
cookies/{platform}_{account}.json
```

已接入平台：抖音、快手、小红书、视频号、B 站（B 站登录需本机 CLI）。历史 Flask `sau_backend.py` 不再作为入口。

前端目录：`sau_frontend/`（Vue 3 + Element Plus，**Vben 风格布局**：侧栏 / 顶栏 / 页签 / 工作台）。官方完整 `vue-vben-admin` 单体仓库过重且脚手架易失败，因此采用同等信息架构与交互，而不是整仓嵌入。

## 启动

```bash
# 后端依赖（含 FastAPI）
uv pip install -e ".[web]"
# 若 uv 改写 console script 失败，可：.venv/bin/python -m pip install "fastapi" "uvicorn[standard]" "python-multipart"

# API（默认仅监听 127.0.0.1:5409）
python -m web_api
# 如需局域网访问（自行做好防火墙/鉴权）：python -m web_api --host 0.0.0.0

# 前端
cd sau_frontend
npm install
npm run dev
```

或使用 `./start-web.sh`。浏览器打开 Vite 提示的地址（默认 `http://localhost:5173`）。

安全说明：当前为本地可信用户 MVP，默认只绑定本机；账号名禁止空格与路径分隔符；上传单文件上限 512MB。未加登录鉴权，勿直接暴露公网。

## 页面

| 页面 | 说明 |
| --- | --- |
| 工作台 | 平台健康度、任务漏斗、快捷入口 |
| 账号管理 | 平台筛选、SSE 扫码登录（B 站走 CLI）、校验/删除 |
| 素材库 | 拖拽上传进度、卡片/列表、批量删除、选用到发布 |
| 发布中心 | 平台卡片、动态扩展字段、入队前校验、跳转任务详情 |
| 任务队列 | SQLite 持久化、状态筛选、详情时间线、复制 CLI |
| 设置 | 路径 / 文档 / 平台能力一览 |

任务库文件：`db/web_jobs.db`。

## 主要 API

- `GET /api/health`
- `GET /api/accounts/platforms`
- `GET /api/accounts?validate=false`
- `POST /api/accounts/check`
- `DELETE /api/accounts/{platform}/{account}`
- `GET /api/accounts/login/stream?platform=&account=&headless=`
- `GET|POST /api/media`
- `DELETE /api/media/{id}`
- `POST /api/jobs/publish`（入队前校验 cookie / 素材；失败不入队）
- `GET /api/jobs` / `GET /api/jobs/{id}`（SQLite 持久化，含 `cli_hint`）
- `GET /api/settings`

登录二维码通过 SSE 事件 `qrcode` 推送 `image_data_url`；客户端断开或超时时会取消 Playwright 登录任务。

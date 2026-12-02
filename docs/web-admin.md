# Web 后台（CLI 同源）

基于当前主线 `sau_commands` / `uploader` 的管理后台，与 `sau` CLI 共用 cookie 路径：

```text
cookies/{platform}_{account}.json
```

已接入平台：抖音、快手、小红书、视频号、B 站、微博、百家号、支付宝生活号、虎扑。
B 站登录需本机 CLI；其余支持网页扫码。发布中心可多选账号批量入队。历史 Flask `sau_backend.py` 不再作为入口。

前端目录：`sau_frontend/`（Vue 3 + Element Plus，**Vben 风格布局**：侧栏 / 顶栏 / 页签 / 工作台）。官方完整 `vue-vben-admin` 单体仓库过重且脚手架易失败，因此采用同等信息架构与交互，而不是整仓嵌入。

## 启动

```bash
# 后端依赖（含 FastAPI）
uv pip install -e ".[web]"
# 若 uv 改写 console script 失败，可：.venv/bin/python -m pip install "fastapi" "uvicorn[standard]" "python-multipart"

# API（默认仅监听 127.0.0.1:5409）
python -m web_api
# 局域网 / Docker 务必加 Token：
#   export SAU_WEB_TOKEN=your-secret
#   python -m web_api --host 0.0.0.0 --token "$SAU_WEB_TOKEN"

# 前端
cd sau_frontend
npm install
npm run dev
```

或使用 `./start-web.sh`。浏览器打开 Vite 提示的地址（默认 `http://localhost:5173`）。

安全说明：默认只绑定本机。设置 `SAU_WEB_TOKEN` / `--token` 后，`/api/*`（除 `/api/health`）需要
`Authorization: Bearer <token>`；登录 SSE 可用 `?token=`。前端在「设置」页保存 Token 到
`localStorage`。账号名禁止空格与路径分隔符；上传单文件上限 512MB。Docker 映射端口前务必开启 Token，
并为 `cookies/`、`db/`、`media/web_uploads/` 挂数据卷。

## 页面

| 页面 | 说明 |
| --- | --- |
| 工作台 | 平台健康度、任务漏斗、快捷入口 |
| 账号管理 | 平台筛选、SSE 扫码登录（B 站走 CLI）、校验/删除 |
| 素材库 | 拖拽上传进度、卡片/列表、批量删除、选用到发布 |
| 发布中心 | 平台卡片、多账号批量入队、动态扩展字段、入队前校验 |
| 互动中心 | 本账号评论 / 私信只读同步与统一查看（Cookie + 浏览器拦截） |
| 任务队列 | SQLite 持久化、状态筛选、详情时间线、复制 CLI |
| 设置 | 路径 / 文档 / 平台能力一览 |

任务库文件：`db/web_jobs.db`。互动库：`db/web_inbox.db`。

互动中心能力对齐开源运营台（如 CreatorHub）的「本账号评论/私信聚合」模型，实现为本仓库独立代码：用已登录 Cookie 打开创作者后台，拦截评论/私信列表接口入库。抖音、小红书、视频号支持评论+私信；快手暂仅评论。当前只读，回复能力后续迭代。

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
- `POST /api/jobs/{id}/cancel` / `POST /api/jobs/{id}/retry`
- `GET /api/inbox/capabilities` / `GET /api/inbox/stats`
- `GET /api/inbox/comments` / `GET /api/inbox/conversations` / `GET /api/inbox/messages`
- `POST /api/inbox/sync/comments` / `POST /api/inbox/sync/dms`
- `GET /api/inbox/sync-runs` / `GET /api/inbox/sync-runs/{id}`
- `GET /api/settings`

登录二维码通过 SSE 事件 `qrcode` 推送 `image_data_url`；客户端断开或超时时会取消 Playwright 登录任务。

小红书扫码登录失败排查：错误里出现 `小红书风控拦截了扫码登录（300012 当前网络存在风险…）` 时，说明
`/api/sns/web/v1/login/qrcode/create` 被小红书风控拒绝（HTTP 461），二维码 `<img>` 拿不到 `src`。
无头模式已统一改写 UA（去掉 `HeadlessChrome`），若仍被拦截，先确认不是代理/VPN/机房出口，再关闭页面上的「无头模式」
用可见浏览器登录一次。

登录页会自己 reload，导航会打断正在执行的 locator 调用（`Execution context was destroyed`）。
切换扫码面板、等待二维码、cookie 校验、轮询扫码结果都按瞬时错误自动重试，这类报错不需要手动处理。

任务：`queued` 在 API 重启后会自动恢复执行；`running` 中断标为失败。发布页支持无头/Debug、抖音商品链接与横竖封面、视频号双封面。

Docker：`Dockerfile` 构建前端并以 `python -m web_api --host 0.0.0.0` 同进程提供 `/` + `/api`。
务必设置 `SAU_WEB_TOKEN`，并挂载 `cookies` / `db` / `media/web_uploads`。

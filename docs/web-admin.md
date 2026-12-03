# Web 后台（CLI 同源）

基于当前主线 `sau_commands` / `uploader` 的管理后台，与 `sau` CLI 共用 cookie 路径：

```text
cookies/{platform}_{account}.json
```

已接入平台：抖音、快手、小红书、视频号、B 站、微博、百家号、支付宝生活号、虎扑。
B 站登录需本机 CLI；其余支持网页扫码。发布中心可多选账号批量入队。历史 Flask `sau_backend.py` 不再作为入口。

前端目录：`sau_frontend/`（Vue 3 + Element Plus，**Vben 风格布局**：侧栏 / 顶栏 / 页签 / 工作台）。官方完整 `vue-vben-admin` 单体仓库过重、且其 `@vben/*` 包未发布到 npm（只能整仓采用），因此本项目保留轻量栈，按同等信息架构与观感自行实现。

### 前端设计规范

视觉统一由 `src/styles/` 三件套决定，业务页面不再自定义颜色：

| 文件 | 作用 |
| --- | --- |
| `tokens.scss` | 设计令牌（品牌色 / 语义色 / 中性色 / 圆角 / 阴影 / 间距 / 字号 / 层级） |
| `element.scss` | 把 Element Plus CSS 变量映射到令牌（按钮、输入、表格、标签、弹窗、分页等） |
| `index.scss` | 基础排版 + 页面骨架（`.page` / `.page-header` / `.panel` / `.stat-grid`）+ 工具类 |

通用组件在 `src/components/`：`PageHeader.vue`（页头 + 操作区）、`SectionCard.vue`（带标题/图标的卡片）、`StatCard.vue`（指标卡）、`EmptyState.vue`（空状态）、`PageState.vue`（加载/错误/空/内容四态）。

约定：页面用 `.page` 包裹 → `PageHeader` → `SectionCard`；新代码取色一律用 `var(--sau-*)`，禁止硬编码十六进制色值；交互元素 `<1024px` 自动收起侧栏。

列表页能力：
- **列设置**：`components/ColumnSettings.vue` + `composables/useColumns.js`，按 `storageKey` 持久化到 localStorage，`locked` 列不可隐藏（如「计划」「操作」）。已接入推广计划列表、任务队列。
- **导出**：`utils/csv.js`（BOM，Excel 中文不乱码），计划列表 / 计划明细 / 任务队列均支持。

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

## 页面（模块 → 渠道 → 维度）

顶栏拆成推广、素材、互动、采集、任务队列、定时任务、管理。左侧跟着当前模块切换，推广、互动、采集、任务队列在左侧选平台，素材在左侧选类型，管理在左侧选账号、平台能力、操作日志和设置。定时任务按间隔拉取已登录账号的作品数据和互动。推广内容区再分「已发布 / 发布任务」。推广首页只看已发布帖子。

| 模块 | 路由 | 说明 |
| --- | --- | --- |
| 推广 · 汇总概览 | `/#/promotion/summary/overview` | 全渠道账号健康度、任务漏斗、快捷入口 |
| 推广 · 渠道概览 | `/#/promotion/{channel}/overview` | 单渠道指标与最近任务 |
| 推广 · 发布任务 | `/#/promotion/{channel}/campaign` | 该渠道的**推广计划**列表（进度条 / 状态筛选 / 取消 / 重试） |
| 推广 · 计划详情 | `/#/promotion/{channel}/campaign/{id}` | 计划下的账号执行明细、失败原因、逐条重试 |
| 推广 · 新建发布 | `/#/promotion/{channel}/campaign/create` | 渠道已锁定；多账号批量入队、扩展字段、入队前校验 |
| 推广 · 已发布 | `/#/promotion/{channel}/post` | 已发布帖子的标题、点赞、评论，可打开评论 |
| 推广 · 账号 | `/#/promotion/{channel}/account` | 该渠道账号登录状态、扫码登录、校验/删除 |
| 素材 · 媒体 | `/#/creatives/{all\|video\|image\|file}` | 拖拽上传、卡片/列表、批量删除、选用到发布 |
| 素材 · 帖子库 | `/#/creatives/posts` | 待发表内容本地草稿；配置多平台目标后一键发布入队 |
| 管理 · 账号授权 | `/#/management/accounts` | 全渠道账号总表、批量校验、重新授权 |
| 任务队列 | `/#/management/jobs` | 跨渠道发布任务总表，左侧按平台筛选 |
| 定时任务 | `/#/schedules` | 定时拉取已登录账号的点赞、评论数、转发数、评论详情和私信 |
| 管理 · 平台能力 | `/#/management/platforms` | 9 个渠道的登录方式/内容类型/扩展字段矩阵 |
| 管理 · 操作日志 | `/#/management/logs` | 写操作审计（发布/取消/重试/账号/素材），按动作与结果筛选 |
| 管理 · 设置 | `/#/management/settings` | API Token、路径与运行信息、每日邮件汇总 |
| 工具 · 互动中心 | `/#/tools/inbox` | 本账号评论 / 私信只读同步与统一查看 |
| 工具 · 数据采集 | `/#/tools/capture/{platform}` | 按平台抓取作品列表。小红书可填主页；其余平台抓当前登录账号在创作者后台的作品 |
| 关于 | `/#/about` | 目录结构、入口与文档 |

`channel` 取值：`summary | douyin | xiaohongshu | tencent | kuaishou | bilibili | weibo | baijiahao | alipay | hupu`。
推广、互动、采集和任务队列在左侧切换平台；素材在左侧切换全部、视频、图片、其他和帖子库；管理在左侧切换账号、平台能力、操作日志和设置。

旧路径（`/#/jobs`、`/#/publish`、`/#/accounts`、`/#/materials`、`/#/inbox`、`/#/settings`）保留重定向，历史书签不会失效。

任务库文件：`db/web_jobs.db`（含 `campaigns` 计划表与 `jobs.campaign_id` 关联）。互动库：`db/web_inbox.db`。帖子库：`db/web_posts.db`。小红书笔记库：`db/web_xhs_notes.db`。数据采集库：`db/web_capture.db`。定时任务库：`db/web_schedule.db`。

计划状态由子任务推导：`queued → running → success | partial | failed | cancelled`；
全失败时不落库（避免留下空计划），成功入队则返回计划 id，前端直接跳到计划详情。

互动中心能力对齐开源运营台（如 CreatorHub）的「本账号评论/私信聚合」模型，实现为本仓库独立代码：用已登录 Cookie 打开创作者后台，拦截评论/私信列表接口入库。抖音、小红书、视频号支持评论+私信；快手暂仅评论。当前只读，回复能力后续迭代。

数据采集在工具里按平台切换。小红书可填写小红书号、昵称、用户 ID 或主页链接，点「开始抓取」后用已登录 Cookie 打开该主页，拦截 `GET /api/sns/web/v1/user_posted` 的第一页（参照 [ReaJason/xhs](https://github.com/ReaJason/xhs) 的 `get_user_notes`）。留空则打开笔记管理页，抓当前登录账号的笔记。页面可按最低点赞和创建时间筛选已抓到的作品。抖音、快手、视频号、B站、微博、百家号、支付宝生活号、虎扑打开各自创作者后台的作品页，拦截列表接口的第一页。只保存标题、简介、封面和互动数，不下载图片或视频。页面没有解析到列表时记为「空」，不会编造数据。旧地址 `/#/tools/xhs-notes` 会跳到小红书采集页。

## 主要 API

- `GET /api/health`
- `GET /api/accounts/platforms`（渠道能力矩阵）
- `GET /api/jobs?platform=&status=&limit=&offset=`（渠道化过滤）
- `GET /api/jobs/stats?platform=`（按渠道聚合任务统计）
- `POST /api/campaigns`（一次推广 = 多账号执行同一模板，自动逐账号入队）
- `GET /api/campaigns?platform=&status=&limit=&offset=`（计划列表，含进度与各状态计数）
- `GET /api/campaigns/{id}`（计划详情 + 子任务明细）
- `POST /api/campaigns/{id}/cancel` · `POST /api/campaigns/{id}/retry`
- `GET|POST /api/posts` · `GET|PUT|DELETE /api/posts/{id}` · `POST /api/posts/{id}/publish`（帖子库草稿；发布时按目标平台创建推广计划）
- `GET /api/logs?limit=&offset=&action=&ok=`（写操作审计，自动记录，仅保留最近 5000 条）
- `GET /api/media?kind=&q=&limit=&offset=`（素材按类型/文件名过滤与分页，`msg` 里带 `total`）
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
- `GET /api/xhs/notes` · `GET /api/xhs/notes/sources` · `POST /api/xhs/notes/sync` · `DELETE /api/xhs/notes/sources`（指定小红书主页的公开笔记）
- `GET /api/capture/platforms` · `GET /api/capture/sources` · `GET /api/capture/items` · `POST /api/capture/sync` · `DELETE /api/capture/sources`（各平台作品采集）
- `GET /api/settings`
- `GET|PUT /api/mail`（每日汇总的 SMTP 配置；密码只写不回读。环境变量 `SAU_SMTP_*` / `SAU_DIGEST_*` 优先）
- `POST /api/mail/test`（发一封测试信）
- `POST /api/mail/digest`（立即发送昨日汇总）

每日汇总随 Web 后台进程运行：到达设定时间后发送昨天 00:00–24:00 的发布、计划和互动统计。时间用的是进程时区，Docker 需要设置 `TZ`（例如 `Asia/Shanghai`）。当天已经发过则不再自动发。进程在设定时间之前没启动时，启动后会补发一次。发送失败会记下原因，15 分钟后再试。授权码保存在仅本机用户可读的 `db/web_mail.db`。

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

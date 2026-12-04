# 资源瘦身方案（服务器部署）

> 目标：在保留「网页点一下就能发」体验的前提下，把服务器占用降下来。
> 本文所有基线数字均为本机实测（Apple Silicon / Python 3.12 / 当前 main 分支）。

---

## 一、现状基线（实测）

| 指标 | 实测值 | 说明 |
| --- | --- | --- |
| API 常驻内存（打完所有读接口） | **95–98 MB** | `python -m web_api` |
| 其中：仅 fastapi+uvicorn | 44 MB | 框架本身 |
| 其中：发布栈（patchright + sau_commands + uploader） | +45 MB | **启动时就全部 import** |
| 单次发布峰值内存 | **约 0.7–1.0 GB** | 1 个 headless Chromium + 页面 + 视频上传 |
| 同时执行的发布任务数 | **1**（串行） | `JobStore._worker_loop` 单队列单 worker |
| 前端产物 | 1.9 MB（最大 chunk 1.1 MB） | Element Plus 全量引入 |
| 数据库 | 116 KB（SQLite） | 可忽略 |
| 依赖体积 | site-packages **317 MB** | cv2 120 MB + patchright 130 MB + numpy 23 MB |
| 浏览器 | chromium-headless-shell ≈ 180 MB | 只装了 chromium（9 个渠道全是 chromium，✓） |
| 镜像体积估算 | **1.6–1.9 GB** | 基于 `python:3.10` 全量镜像 |

**结论：内存的大头不是 API，而是「每次发布拉起一个 Chromium」；镜像的大头是「Python 全量基础镜像 + cv2 + 浏览器」。**

---

## 二、资源花在哪（按可优化性排序）

| # | 开销 | 占用量 | 是否必须 |
| --- | --- | --- | --- |
| 1 | 发布时 1 个 headless Chromium | 0.7–1.0 GB（峰值） | 只有「在服务器上执行发布」才需要 |
| 2 | 基础镜像 `python:3.10`（非 slim） | ~1.0 GB 磁盘 | ❌ 可换 slim |
| 3 | `opencv-python` + `numpy` | 143 MB 磁盘 | 🟡 **不能直接拆**：快手/视频号的扫码登录（`utils/login_qrcode` 解码二维码）依赖它；改用 `opencv-python-headless` 瘦身 |
| 4 | 发布栈启动即 import | ~45 MB 常驻 | ❌ 可改懒加载 |
| 5 | Element Plus 全量引入 | 1.1 MB（gzip 345 KB） | 🟡 可按需引入 |
| 6 | media 上传文件 | 无上限增长（单文件 ≤512 MB） | 🟡 需策略 |
| 7 | SQLite + cookies + logs | < 1 MB | ✅ 忽略 |

---

## 三、三个方案

### 方案 A：瘦身单体（浏览器仍跑在服务器）

**改动**
1. 基础镜像 `python:3.10` → `python:3.12-slim`（约省 700 MB 磁盘）
2. **`opencv-python` → `opencv-python-headless`**：API 完全一致，去掉 GUI 依赖（X11/Qt），镜像省几十 MB；实测 `utils/login_qrcode` 用到的 `imdecode/QRCodeDetector` 在 headless 版里都有
3. **发布栈懒加载**：`jobs.py` 里把 `from publisher import run_publish_job` 移到任务执行时 import（省 ~45 MB 常驻）
4. **浏览器瘦身**：`--disable-dev-shm-usage --disable-gpu --blink-settings=imagesEnabled=false`，并对图片/字体/媒体请求 `route.abort()`（峰值约降 30–40%）
5. media 定期清理 + logs 轮转

**预期收益**

| 指标 | 现在 | 方案 A |
| --- | --- | --- |
| 镜像 | 1.6–1.9 GB | **~600–700 MB** |
| 常驻内存 | 95 MB | **~50 MB** |
| 发布峰值 | 0.7–1.0 GB | **~0.5–0.7 GB** |
| 服务器规格 | 1C/2G | **1C/1G**（够用） |

**工作量：1–2 天。风险低**（都是局部改动，不动架构）。

---

### 方案 B：控制面 / 执行面分离（省得最多，推荐）

**核心思路**：服务器只做「UI + API + 任务队列」，**不装浏览器**；发布由一台「执行节点」（你本机 Mac / 小主机）连过来取任务执行。

```
┌───────────── 服务器 (1C/256-512MB, 镜像 ~250MB) ─────────────┐
│  FastAPI + 静态前端 + SQLite（campaigns / jobs / logs）        │
│  任务队列：状态机 + 租约(lease) + 心跳，不再自己执行            │
└──────────────────────────▲───────────────────────────────────┘
                           │  HTTP 长轮询 / SSE（带 token）
┌──────────────────────────┴───────────────────────────────────┐
│  执行节点（本地 Mac，本来就有 Chromium + cookie + 干净住宅 IP）  │
│  sau worker --server https://xxx --token ***                   │
│  取任务 → 本地执行 → 回传结果                                   │
└──────────────────────────────────────────────────────────────┘
```

**为什么推荐**
- 服务器内存从「峰值 1 GB」降到「**稳定 50–80 MB**」，镜像从 1.9 GB → **~250 MB**
- **顺带解决风控问题**：发布用你本地住宅 IP + 本地已有 cookie，比机房 IP 稳得多（本来就要面对的问题）
- 视频素材不必上传服务器（本地直接读），媒体磁盘占用归零
- 队列天然支持多执行节点（以后要多并发，加机器即可）

**需要新增**
1. 任务协议：`POST /api/worker/register`、`GET /api/worker/claim`（带租约）、`POST /api/worker/{id}/result`、心跳
2. 任务状态机加 `leased` / `lease_expires_at`，过期自动回队列
3. 本地执行器：`sau worker --server --token`（复用现有 `run_publish_job`）
4. 前端：计划详情页显示「等待执行节点 / 执行中 / 节点离线」

**工作量：3–5 天。风险中**（要保证幂等、租约过期回收、节点断线重试）。

### 方案 B 落地状态（已可用 MVP）

- `SAU_EXECUTION_MODE=remote` + `Dockerfile.control` / `docker-compose.control.yml`
- Worker API 与 `sau worker` 已支持发布任务领取、心跳、结果回传、素材下载
- 任务列表展示远程模式横幅与「等待执行节点」
- 采集 / 互动 / 定时拉取 / 扫码登录在 remote 下返回 503（后续可再做成 worker 任务类型）

---

### 方案 C：纯控制台（最省，牺牲体验）

服务器只存任务、展示状态；发布完全靠本地 `sau` CLI（手动或 cron）。

- 服务器：**1C / 256 MB / 5 GB**，镜像 ~200 MB
- 缺点：没有「点一下就发」，本地机器必须在线且手动跑命令

**工作量：1 天**（基本是现有 CLI 加个 `sau jobs pull`）。

---

## 四、方案对比

| 维度 | 现状 | A 瘦身单体 | B 控制面/执行面 | C 纯控制台 |
| --- | --- | --- | --- | --- |
| 服务器内存 | 峰值 1 GB | 峰值 0.7 GB | **稳定 80 MB** | **稳定 60 MB** |
| 镜像体积 | 1.9 GB | 700 MB | **250 MB** | 200 MB |
| 服务器磁盘 | 含素材 | 含素材 | **~2 GB**（素材在本地） | ~2 GB |
| 网页一键发布 | ✅ | ✅ | ✅ | ❌ |
| 机房 IP 风控 | 有问题 | 有问题 | **规避** | 规避 |
| 多账号并发 | 串行 | 串行 | **可扩节点** | 手动 |
| 工作量 | — | 1–2 天 | 3–5 天 | 1 天 |

---

## 五、推荐路线

**先做 A（1–2 天，纯收益、零风险），再评估 B。**

原因：
1. A 的每一条都是「减法」，不改架构、不动业务逻辑，风险极低，立刻把服务器从 2 GB 内存降到 1 GB 可用；
2. 如果你日常就在本机发布（大概率是），**B 才是终极解**：服务器变成纯管理台，内存 80 MB 级别，还顺手解决了「机房 IP 被风控」这个更麻烦的问题；
3. C 只在你完全不介意手动跑命令时选。

**最小可用配置（做完 A）**：`1 vCPU / 1 GB / 20 GB SSD`，够个人或 2–3 人小团队用。
**做完 B**：`1 vCPU / 512 MB / 10 GB`，且素材不占服务器磁盘。

---

## 六、顺带发现的两个坑（部署前要知道）

1. **`playwright` 与 `patchright` 混用**：9 个渠道都用 `patchright`（✓），但 `uploader/tk_uploader`、`uploader/xhs_uploader` 里仍写着 `from playwright.async_api`。这两个模块当前不在 9 渠道路径上，但**如果以后要接 TikTok / 旧小红书路径，容器里会 `ModuleNotFoundError`**（项目依赖里没有 `playwright` 包）。建议统一到 `patchright` 或补依赖。
2. ~~`cv2` 可以拆 extra~~ —— **此判断已修正**：`utils/login_qrcode.py`（二维码解码）被**快手、视频号**的登录流程使用，而它 `import cv2`。所以 cv2 必须留在基础依赖里，只能换 headless 变体瘦身。

---

## 七、如果只做一件事

**把发布栈改成懒加载 + 基础镜像换 slim**：两处改动（不到 20 行 diff），服务器常驻内存 95 MB → 50 MB，镜像 1.9 GB → 1.0 GB 左右，零业务风险。


---

## 八、方案 A 实施结果（已完成）

| 改动 | 文件 | 效果 |
| --- | --- | --- |
| 基础镜像 `python:3.10` → `python:3.12-slim` | `Dockerfile` | 镜像文本层大幅变小（约 −700 MB 量级） |
| 补齐 slim 缺失的 Chromium 运行库 | `Dockerfile` | 保持浏览器可启动（libnss3 / libgbm1 / libcairo 等） |
| **修正浏览器安装命令** `playwright install` → `patchright install` | `Dockerfile` | 原命令在镜像里根本不存在（依赖只有 patchright），**旧 Dockerfile 会在这一步失败** |
| `opencv-python` → `opencv-python-headless` | `pyproject.toml` | 去掉 GUI 依赖，扫码解码能力不变 |
| 发布栈懒加载（publisher） | `web_api/services/jobs.py`、`web_api/routers/jobs.py` | 控制面不再加载 patchright/cv2 |
| 校验/登录函数懒加载 | `web_api/services/accounts.py`、`web_api/services/login.py` | 列表/统计接口不再拉起浏览器栈 |
| Chromium `--disable-dev-shm-usage` | 6 个 uploader + compose `shm_size` | 避免容器内共享内存不足崩溃 |
| 新增 `docker-compose.yml` | 仓库根 | 一键起服务，含内存/CPU 上限、健康检查、日志轮转 |

**实测（同一台机器，改造前 → 改造后）**

| 指标 | 改造前 | 改造后 |
| --- | --- | --- |
| `import web_api.app` 峰值 RSS | 89–96 MB | **49 MB** |
| API 启动后 RSS | 95 MB | **57 MB** |
| 打完所有读接口后 | 98 MB | **62 MB** |
| 控制面加载的重依赖 | patchright + cv2 + numpy + uploader | **无**（首次校验/登录/发布时才加载） |

浏览器峰值内存（0.7–1 GB）不变——那是 Chromium 本身的成本，只有方案 B（执行面分离）能消掉。


---

## 九、轻量部署（docker compose）

```bash
export SAU_WEB_TOKEN=<强口令>
docker compose up -d --build
docker compose logs -f web
```

- 只监听 `127.0.0.1:5409`，公网请加 Nginx/HTTPS 反代
- 4 个卷：`cookies/`、`media/`、`db/`、`logs/`
- `shm_size: 1gb` 给 Chromium 用；内存上限 1500M，发布峰值通常 0.7–1 GB
- 推荐规格：1 vCPU / 1 GB / 20 GB（素材多按 50–100 GB）
- 首次登录建议本地完成再上传 `cookies/*.json`，规避服务器 IP 风控；B 站仍需本地 `sau bilibili login`

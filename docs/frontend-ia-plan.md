# 前端信息架构改造方案（按渠道拆分 · 推广 / 素材 / 管理）

> 对标参考：`https://mkt-beta.joybuy.com/m/ads-manager/...`（Joywin 广告投放台）
> 本文档只做规划，不含代码改动。

---

## 1. 参考站解构

登录后实际结构（已抓取验证）：

```
顶部模块： Promotion | Creatives | Management | Tools | Smart Assistant
左侧渠道： Summary · Meta · Google · TikTok · Apple       （可 Collapse 收起）
渠道内页签：Ad Account | Campaign | Ad Group | Creative | Post | Landing Page | Feed
```

URL 规律（三种模块各自一套前缀）：

| 模块 | URL 形态 | 示例 |
| --- | --- | --- |
| 推广 Promotion | `/m/ads-manager/{channel}/{dimension}` | `/m/ads-manager/google/campaign`、`/m/ads-manager/summary/account` |
| 素材 Creatives | `/m/material/{lib}` | `/m/material/xmp-lib`、`/m/material/media-lib`、`/m/material/post-lib` |
| 管理 Management | `/m/manage/{area}[/{channel}/{asset}]` | `/m/manage/asset/google/keywords-group`、`/m/manage/ad-template`、`/m/manage/team-and-user` |
| 工具 Tools | `/m/tools/{tool}` | `/m/tools/operation-log` |

页面骨架（每个列表页都一样）：

```
┌───────────────────────────────────────────────────────────────┐
│ 顶部模块 Tab                                                    │
├──────────┬────────────────────────────────────────────────────┤
│ 渠道 rail │  维度页签 Ad Account | Campaign | ...    日期 | Create│
│ Summary   ├────────────────────────────────────────────────────┤
│ Meta      │  工具条：Filter · Bulk Operation · Breakdown          │
│ Google    │        Refresh · Export · Columns                   │
│ TikTok    ├────────────────────────────────────────────────────┤
│ Apple     │  表格：名称 / 渠道图标 / 操作 / 指标列 ...            │
│           │                                                    │
│ Collapse  │  Total N  · 分页                                    │
└──────────┴────────────────────────────────────────────────────┘
```

要点：渠道是第一维度，模块决定「看什么」，页签决定「看到哪一层」。

---

## 2. 映射到本项目

我们的「渠道」= 已接入的 9 个内容平台，我们的「维度」= 发布链路上的层级。

| 参考站 | 本项目 | 说明 |
| --- | --- | --- |
| Promotion | **推广** | 渠道 × 发布任务/作品/账号/概览 |
| Creatives | **素材** | 跨渠道素材库（视频/图片/封面），不按渠道分 |
| Management | **管理** | 账号授权、任务队列、平台能力、操作日志、设置 |
| Tools | **工具**（可选） | 互动中心、登录诊断 |
| Smart Assistant | — | 本期不做，路由占位 |

### 2.1 三个模块的内容

**模块一：推广（Promotion）** —— 左侧渠道 rail + 渠道内页签

| 页签 | 内容 | 复用的现有代码 |
| --- | --- | --- |
| 概览 Overview | 该渠道的任务漏斗、成功率、最近发布、账号健康 | `Dashboard.vue` |
| 发布任务 Campaign | 该渠道的任务列表 + **Create** 新建发布 | `Jobs.vue` + `Publish.vue` |
| 作品 Post | 已发布内容（按平台回传/本地记录） | 新增，先读 `jobs` 成功记录 |
| 账号 Account | 该渠道的账号与登录状态 | `Accounts.vue`（按渠道过滤） |

> 左侧渠道第一项固定为 **汇总 Summary**，等价于「全渠道」视图，复用当前工作台。

**模块二：素材（Creatives）**

| 页签 | 内容 | 复用 |
| --- | --- | --- |
| 全部 / 视频 / 图片 / 封面 | 素材列表（卡片/列表双视图） | `Materials.vue` |
| 素材详情 | 预览、体积、引用次数、被哪些任务用过 | 新增抽屉 |
| 上传 | 拖拽上传 + 进度 | 已有 |

**模块三：管理（Management）**

| 子页 | 内容 | 复用 |
| --- | --- | --- |
| 账号授权 Ad Account | 全渠道账号总表、批量校验、失效重登 | `Accounts.vue` 的汇总版 |
| 任务队列 Jobs | 全渠道任务（跨渠道排障用） | `Jobs.vue` |
| 平台能力 Platforms | 9 个平台的能力矩阵（图文/定时/扩展字段） | `Settings.vue` 下半部分 |
| 操作日志 Logs | 同步/发布/删除等动作审计 | 新增 |
| 设置 Settings | Token、路径、无头模式默认值 | `Settings.vue` |

### 2.2 路由表（hash 路由，兼容现有部署）

```
/#/promotion/summary/overview          全渠道概览（现工作台）
/#/promotion/summary/campaign          全渠道任务
/#/promotion/{channel}/overview        单渠道概览
/#/promotion/{channel}/campaign        单渠道任务
/#/promotion/{channel}/campaign/create 新建发布（现发布中心表单）
/#/promotion/{channel}/post            该渠道作品
/#/promotion/{channel}/account         该渠道账号

/#/creatives/all                       素材库（视频/图片/封面 用 tab 切换）
/#/creatives/{mediaId}                 素材详情（抽屉，不单独路由亦可）

/#/management/accounts                 账号授权总表
/#/management/jobs                     全渠道任务
/#/management/platforms                平台能力
/#/management/logs                     操作日志
/#/management/settings                 设置

/#/tools/inbox                         互动中心（原 /inbox）
/#/about                               关于
```

`channel` 枚举：`summary | douyin | kuaishou | xiaohongshu | tencent | bilibili | weibo | baijiahao | alipay | hupu`

---

## 3. 页面骨架与组件

### 3.1 布局

```
BasicLayout（保留，改造）
├── TopModules.vue     顶部模块 tab：推广 / 素材 / 管理 / 工具   ← 新增
├── ChannelRail.vue    左侧渠道栏：汇总 + 9 平台 + Collapse     ← 新增
├── ChannelTabs.vue    渠道内维度页签                           ← 新增
└── ContentArea        现有内容区（保留滚动、过渡、页签）
```

现有 `BasicLayout` 的分组菜单（概览/内容生产/运营/系统）将被 **TopModules + ChannelRail** 取代；侧栏底部保留 API 状态。

### 3.2 复用与新增组件

| 组件 | 状态 | 说明 |
| --- | --- | --- |
| `PageHeader` / `SectionCard` / `StatCard` / `EmptyState` / `PageState` | 保留 | 上轮已建立 |
| `ChannelIcon.vue` | 新增 | 平台图标/色点统一（可用 dot + 首字，后续换 SVG logo） |
| `DataToolbar.vue` | 新增 | 列表页统一工具条：筛选 + 批量 + 刷新 + 导出 + 列设置 |
| `MetricCell.vue` | 新增（可选） | 表格内指标列（数字 + 环比） |
| `StatusTag.vue` | 新增 | 任务/账号/同步统一状态与配色 |
| 设计令牌 `tokens.scss` | 保留 | 不改，新页面继续用 `var(--sau-*)` |

---

## 4. 后端改造清单

现有 API 大多「全量返回」，渠道化之后需要按渠道查询与聚合。

### 4.1 需要新增/调整的接口

| 接口 | 现状 | 目标 |
| --- | --- | --- |
| `GET /api/jobs` | 全量最近 100 | 支持 `platform`、`status`、`campaign_id`、分页 |
| `GET /api/jobs/stats` | 无 | 按渠道聚合：总数/成功/失败/进行中 |
| `GET /api/accounts` | 全量 | 支持 `platform` 过滤（前端已能过滤，接口补参数更好） |
| `GET /api/platforms` | `/api/accounts/platforms` | 抽象为 `GET /api/platforms`（含能力矩阵、图标色、是否支持图文/定时） |
| `POST /api/campaigns` | 无 | 新建推广计划（平台 + 多账号 + 素材 + 内容） |
| `GET /api/campaigns` | 无 | 计划列表（按渠道/状态/时间） |
| `GET /api/campaigns/{id}` | 无 | 计划详情（含子任务执行明细） |
| `GET /api/media` | 全量 | 支持 `kind`、`q`、分页、引用计数 |
| `GET /api/logs` | 无 | 操作日志（谁在何时做了什么） |

### 4.2 数据模型：引入 Campaign（关键决策）

现状是「一次提交 = N 个 job」，没有「一次推广」这个实体。UI 上要像参考站那样按 campaign 聚合，建议加一层：

```
campaigns                # 一次推广计划
  id, platform, action(video|note), title, desc, status,
  scheduled_at, created_at, created_by
campaign_accounts        # 计划包含的账号（多对多）
  campaign_id, platform, account, status
jobs                     # 执行明细，新增 campaign_id 外键
  id, campaign_id, platform, account, payload, status, error, created_at
```

- 兼容：`jobs.campaign_id` 可为空，历史任务显示为「单条任务」。
- 迁移：`db/web_jobs.db` 加表 + 加列，`ALTER TABLE jobs ADD COLUMN campaign_id TEXT`。

### 4.3 建议顺带做的两件事

1. `accounts?validate=true` 串行校验（现在 1 个账号 6.2s）→ 改成并发 + 结果缓存（TTL 5 分钟）。
2. 覆盖 9 个平台的图标与品牌色常量做成共享配置，前后端各一份会漂移。

---

## 5. 实施进度

| 阶段 | 状态 | 说明 |
| --- | --- | --- |
| P0 骨架 | ✅ 已完成 | 顶部模块 + 渠道 rail（4 主力 + 更多渠道）+ 维度页签；旧路径全部重定向 |
| P1 推广模块 | ✅ 已完成 | 概览 / 发布任务 / 作品 / 账号 四视图按渠道过滤；新建发布锁定渠道 |
| P2 后端渠道化 | ✅ 已完成 | `jobs` 支持 `platform/status/offset` + `/jobs/stats`；`media` 支持 `kind/q/limit/offset` |
| P3 Campaign 模型 | ✅ 已完成 | `campaigns` 表 + `jobs.campaign_id`；计划列表/详情页；新建发布走 `/api/campaigns` |
| P4 素材模块 | 🟡 基本可用 | 左栏按 全部/视频/图片/其他 过滤，详情抽屉与引用计数待做 |
| P5 管理模块 | ✅ 已完成 | 账号授权、任务队列、平台能力、设置 |
| P6 打磨 | ✅ 基本完成 | CSV 导出、操作日志、列设置（持久化）已上线；剩余：骨架屏细化、看板图表 |

## 6. 分阶段实施

| 阶段 | 内容 | 产出 | 预估 |
| --- | --- | --- | --- |
| **P0 骨架** | 路由重构 + TopModules + ChannelRail + ChannelTabs；现有页面挂到新路由（不删旧逻辑） | 三级导航可跑，页面可切换 | 2–3 天 |
| **P1 推广模块** | 概览/任务/作品/账号 四个页签按渠道过滤；新建发布改为 `campaign/create` 向导弹层 | 渠道视角完整 | 3–4 天 |
| **P2 后端渠道化** | jobs 过滤+统计、platforms 抽象、media 过滤分页 | 接口支撑 P1/P3 | 3–4 天 |
| **P3 Campaign 模型** | campaigns 表 + API + 列表/详情页；jobs 关联 | 推广计划一层落地 | 4–5 天 |
| **P4 素材模块** | 素材库拆分视图、详情抽屉、引用计数 | 素材中心 | 2–3 天 |
| **P5 管理模块** | 账号总表、任务总表、平台能力、操作日志、设置 | 管理闭环 | 3–4 天 |
| **P6 打磨** | 空态/骨架屏/骨架、批量操作、导出 CSV、列设置、快捷键 | 可交付 | 2–3 天 |

合计约 **19–26 人日**。若只求「按渠道拆开 + 三个模块可用」，做到 **P0 + P1**（5–7 天）即可看到效果，Campaign 模型可以后置。

**建议切法**：先做 P0（纯前端、风险最低、立刻能评审信息架构），确认后再进 P1/P2。

---

## 6. 需要你确认的点

1. **渠道优先级**：9 个平台全上 rail，还是先上「抖音/小红书/视频号/快手」四个主力，其余收进「更多」？
2. **Campaign 概念**：是否要「一次推广 = 一个计划（多账号 + 多素材）」这层？要的话 P3 必须做，工作量 +4~5 天。
3. **指标列**：作品页要展示平台回传数据（播放/点赞/评论）吗？这需要额外抓取通道，属于新能力，不是纯 UI。
4. **工具模块**：互动中心是放「工具」还是并进「推广」下的渠道页签？
5. **多语言**：参考站是英文 UI，我们是否保持中文（当前）？若未来要出海，P0 就要留 i18n 结构。
6. **权限**：参考站有 Teams & Users，我们本期是否需要登录/多角色？现在只有可选 API Token。

---

## 7. 落地顺序示意（P0 完成后的样子）

```
顶部： [推广]  素材   管理   工具
左侧： 汇总  抖音  快手  小红书  视频号  B站  微博  百家号  支付宝  虎扑   ⇤Collapse
页签： 概览 | 发布任务 | 作品 | 账号                    ← 选中「小红书」时
内容： 指标卡 ×4 → 任务表格（Create 主按钮在右上）
```

这样任何人打开就能回答三个问题：**在哪个渠道 → 看哪一层 → 现在什么状态**。

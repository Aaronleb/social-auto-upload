# 红人账号（KOL）设计

日期：2026-12-03

## 目标

在 Web 采集模块下，为已支持「填主页抓取」的平台维护红人名单，并与现有数据采集双向打通。本阶段不抓文章正文。

## 已确认决策

- 独立红人名单 + 采集页可选用（非扩展 `capture_sources`）
- 入口：`/#/tools/kol/{platform}`，与数据采集同属采集模块
- 第一期仅 `supports_profile=true` 的平台（当前小红书）
- 字段：主页/平台号、显示名、头像 URL、标签、备注、启用/停用
- 采集页可选红人；红人列表可「去采集 / 立即同步」

## 数据模型

表 `kol_accounts`（`db/web_kol.db`）：

| 字段 | 说明 |
| --- | --- |
| id | 自增主键 |
| platform | 平台 id |
| profile_key | 规范化唯一键 |
| profile_url | 供 `capture.sync` 的 profile 入参（URL / user_id / 号 / 昵称） |
| display_name | 显示名 |
| avatar_url | 可空 |
| tags | 逗号分隔 |
| notes | 可空 |
| enabled | 0/1 |
| created_at / updated_at | 本地时间字符串 |

`UNIQUE(platform, profile_key)`。

## API

- `GET /api/kol/platforms` — 支持红人的平台目录
- `GET /api/kol?platform=&enabled=` — 列表
- `POST /api/kol` — 新增
- `PUT /api/kol/{id}` — 更新
- `DELETE /api/kol/{id}` — 删除
- `POST /api/kol/{id}/sync` — 复用 `sync_capture`

## 前端

- `Kol.vue`：名单 CRUD + 立即同步 + 跳转采集
- `Capture.vue`：支持 profile 时增加「从红人选择」
- 顶栏「采集」同时覆盖 `/tools/capture` 与 `/tools/kol`；侧栏在二者间切换并按平台筛选

## 非目标

- 文章正文抓取、定时按红人拉取、CLI/Skill、非 profile 平台入口

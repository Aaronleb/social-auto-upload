---
name: douyin-upload
description: 当 agent 需要通过已安装的 `sau` CLI 完成抖音登录、cookie 校验、视频上传或图文发布时使用这个 skill。该 skill 适用于已经安装 `social-auto-upload` 且可调用 `sau` 命令的环境。优先使用这个 skill 进行稳定的命令式抖音工作流，而不是一开始就阅读 uploader 源码。
license: MIT-0
slug: social-auto-upload-douyin-upload
displayName: 抖音视频与图文发布
version: 1.0.0
summary: 使用 sau 登录抖音并发布视频或图文。
---

# 抖音上传 Skill

优先把 `sau` 作为主接口。

不要假设当前环境一定能读取仓库源码。
不要一开始就去读 `uploader/`。
只有在命令不可用或 CLI 执行失败时，才回退到故障排查说明。

## 功能概览

| 功能 | 命令入口 | 说明 |
| --- | --- | --- |
| 抖音登录 | `sau douyin login --account <name>` | 生成或刷新指定账号的 cookie（发布通道） |
| cookie 校验 | `sau douyin check --account <name>` | 检查指定账号 cookie 是否有效 |
| 视频上传 | `sau douyin upload-video ...` | 上传并发布抖音视频（浏览器 / 创作者中心） |
| 图文上传 | `sau douyin upload-note ...` | 上传并发布抖音图文（浏览器 / 创作者中心） |
| 开放 CLI 状态 | `sau douyin open-status` | 检测本机 `douyin-open-cli` 是否安装并已授权 |
| 作品列表（读） | `sau douyin list-videos` | 走官方 `douyin-open-cli video list`，不用于发布 |
| 作品文本（读） | `sau douyin video-text --video-id <id>` | 走官方 `douyin-open-cli video text` |

## 双通道约定（重要）

抖音官方 `douyin-open-cli`（约 2026-12 开放）与本仓库 `sau` **分工不同，不要混用**：

| 通道 | 用途 | 不要用它做 |
| --- | --- | --- |
| `sau douyin upload-*` / cookie | 发视频、发图文、定时、创作者中心能力 | 替代官方 OpenAPI 读接口 |
| `douyin-open-cli` / `sau douyin list-videos` 等 | 查自己的作品列表与文本（需单独扫码，约 1 天） | 发视频（上传接口已下线 / 不可用） |

- Web 数据采集**默认只走浏览器 Cookie**；仅当设置 `SAU_DOUYIN_OPEN_CLI=1` 时，抖音本账号列表才优先尝试 `douyin-open-cli`。
- `sau douyin list-videos` / `video-text` / `open-status` 可直接调用，不依赖该开关。
- 评论 / 私信同步仍走浏览器；当前官方 CLI 1.0.x 无稳定评论命令。
- 官方 CLI 登录是本机个人号 OAuth，与 `sau` 的 `--account` cookie **不是同一套会话**；多账号矩阵仍以 cookie 为准。
- `SAU_DOUYIN_OPEN_CLI_BIN` 可指定二进制路径。
- 安装指南：https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md

元数据约定：

- 视频使用 `title + desc + tags`
- 图文使用 `title + note + tags`

## 默认工作流

1. 先确认 `references/runtime-requirements.md` 里的运行前提。
2. 再确认 `references/cli-contract.md` 里的命令契约。
3. 执行匹配的 `sau douyin ...` 命令。
4. 如果命令失败，再看 `references/troubleshooting.md`。

## 支持动作

- 使用 `sau douyin login --account <name>` 登录抖音
- 使用 `sau douyin check --account <name>` 校验 cookie 是否有效
- 使用 `sau douyin upload-video ...` 上传抖音视频
- 使用 `sau douyin upload-note ...` 上传抖音图文

## 命令选择建议

- 当用户需要新的 cookie，或现有 cookie 已失效时，使用 `login`
- 当用户只需要确认 cookie 状态时，使用 `check`
- 当用户要发布视频时，使用 `upload-video`
- 当用户要发布图文时，使用 `upload-note`

## 仅填写、不发布

`sau douyin upload-video` 和 `sau douyin upload-note` 会立即发布或定时发布，不提供“只填写表单”模式。

- 用户明确要求发布时，继续使用上述 `sau` 命令。
- 用户只要求准备发布表单、停在最终发布前供人工检查时，不要执行上述发布命令；可选择独立第三方项目 [douyin-fill](https://github.com/huiguyy/douyin-fill)。
- 用户意图不明确时，先确认目标是“仅填写”还是“发布”。

该替代项目不随本仓库安装，也不是 `sau douyin` 子命令。支持的内容类型、安装方式和限制以其文档为准。仅填写完成后只能报告“已填写，待人工确认”，不能报告“已发布”。

## 执行前检查

- 先确认当前 shell 里是否可以调用 `sau`
- 如果 `sau` 不可用，按 `references/runtime-requirements.md` 里的回退方式处理
- 当用户明确指定无头或有头模式时，显式传 `--headless` 或 `--headed`
- 只有用户明确要求定时发布时，才使用 `--schedule`
- 如果登录流程生成了本地二维码图片，不要只把图片路径告诉用户
- 二维码图片本身就是给用户扫码的，优先直接把本地图片展示/发送给用户

## 参考文档

- 运行前提：`references/runtime-requirements.md`
- CLI 契约：`references/cli-contract.md`
- 故障排查：`references/troubleshooting.md`

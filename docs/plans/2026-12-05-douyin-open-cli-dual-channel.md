# 抖音官方 open-cli 双通道

日期：2026-12-05

## 边界（以本机 CLI 1.0.12 为准）

- 可读：`auth`、`video list`、`video text`、`user favorites`
- 不可用：视频上传、评论命令（早期文章里的能力与当前发行版不一致）
- 发布继续：`sau douyin upload-*` + 创作者中心 Cookie

## 落地

1. `utils/douyin_open_cli.py` 适配层
2. `sau douyin open-status|list-videos|video-text`
3. `capture_sync` 默认浏览器；仅 `SAU_DOUYIN_OPEN_CLI=1` 时抖音本账号优先 open-cli
4. Skill / CLI 文档标明双通道；评论/私信仍浏览器

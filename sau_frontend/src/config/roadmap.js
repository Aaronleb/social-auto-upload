/**
 * 系统能力地图 —— 说明书式「现状 / 下一步」
 * 数据为前端静态配置，改规划时只改本文件。
 */

export const ROADMAP_VISION =
  '本地可调用的运营执行面：助手负责想和决策，本系统负责登录、发、采、存与结构化回执。'

export const ROADMAP_MODULES = [
  {
    id: 'publish',
    title: '发布',
    summary: '多平台账号登录与内容分发，是当前主线能力。',
    items: [
      {
        name: '浏览器登录与 Cookie',
        status: 'ready',
        now: 'Web / CLI 扫码登录，cookie 落盘并与发布共用；非本机需 Token。',
        next: '保持原子写入与账号级互斥；继续收敛结果未知时的重复点击。'
      },
      {
        name: '视频 / 图文发布批次',
        status: 'ready',
        now: '发布中心支持多账号入队、扩展字段、取消与重试；远程 worker 可选。',
        next: '统一任务回执字段（作品 URL/ID、可重试标记），方便助手消费。'
      },
      {
        name: '平台定时发布',
        status: 'partial',
        now: '部分渠道支持；能力以平台能力矩阵为准。',
        next: '在助手契约中暴露「是否支持定时」查询，避免误调。'
      },
      {
        name: '官方 OpenAPI 发布（如抖音 open-cli 上传）',
        status: 'wont',
        now: '当前官方 CLI 上传不可用；发布仍走创作者中心浏览器通道。',
        next: '不作为主路径；仅保留可选只读增强。'
      }
    ]
  },
  {
    id: 'capture',
    title: '采集',
    summary: '抓取本账号或目标主页的作品列表与互动数，服务选题与复盘。',
    items: [
      {
        name: '本账号作品列表',
        status: 'ready',
        now: '运营中心按平台抓创作者后台列表；定时同步计划可拉取指标。',
        next: '回执标准化；抖音可选 SAU_DOUYIN_OPEN_CLI=1 优先官方只读列表。'
      },
      {
        name: '红人名单',
        status: 'partial',
        now: '小红书可维护红人并挂到采集；其它平台名单模型可扩展。',
        next: '按 supports_profile 逐步放开其它渠道；与选题草稿打通。'
      },
      {
        name: '他人主页深度抓取',
        status: 'planned',
        now: '小红书支持填主页拉一页列表；多数平台仅本账号。',
        next: '补齐可公开主页的平台；正文/文章抓取另立项。'
      }
    ]
  },
  {
    id: 'inbox',
    title: '互动',
    summary: '本账号评论与私信的只读同步与统一查看。',
    items: [
      {
        name: '评论 / 私信同步',
        status: 'partial',
        now: '抖音、小红书、视频号等可浏览器拦截入库；快手暂偏评论。',
        next: '稳定选择器与空结果提示；先不做批量自动回复。'
      },
      {
        name: '回复评论 / 私信',
        status: 'planned',
        now: '未提供自动写入。',
        next: '人工确认后的单条回复；禁止刷评类能力。'
      }
    ]
  },
  {
    id: 'agent',
    title: '助手调用',
    summary: '给 Codex / Claude Code 等本地助手调用的稳定入口，而不是点 UI。',
    items: [
      {
        name: 'sau CLI + Agent Skills',
        status: 'ready',
        now: '按平台提供 login / upload / check 等 Skill；与 Web 同源 uploader。',
        next: 'Skill 强制先查能力矩阵；失败码与产物路径写进契约。'
      },
      {
        name: '统一 JSON 回执 / ops 查询面',
        status: 'planned',
        now: '命令多打印文本；Web 有 jobs/campaigns，助手侧尚未统一。',
        next: '提供稳定 schema 的成功/失败回执与 platforms 能力查询。'
      },
      {
        name: 'HTTP Agent API',
        status: 'partial',
        now: '已有 /api/*（发布、采集、账号等），需 Token 保护。',
        next: '整理 /api/agent 或文档化「助手常用子集」，避免页面接口即契约。'
      }
    ]
  },
  {
    id: 'content',
    title: '内容生产',
    summary: '草稿与素材在本地沉淀，再进入发布；AI 写文案作为可选增强。',
    items: [
      {
        name: '内容库（帖子草稿）',
        status: 'ready',
        now: '内容中心可建视频/图文草稿，配置多平台目标后入队发布。',
        next: '草稿与采集/红人结果关联，支持「从选题生成草稿」。'
      },
      {
        name: '素材库',
        status: 'ready',
        now: '上传视频/图片/文件，发布表单可选用。',
        next: '保持轻量；不做云端媒资中台。'
      },
      {
        name: 'AI 写小红书文案',
        status: 'planned',
        now: '未内置 LLM；需手填 title / note / tags。',
        next: '生成 → 写入内容库 → 确认后再发布；Key 走环境变量/聚合网关。'
      }
    ]
  }
]

export const STATUS_META = {
  ready: { label: '已有', type: 'success' },
  partial: { label: '部分', type: 'warning' },
  planned: { label: '规划中', type: 'info' },
  wont: { label: '不做', type: '' }
}

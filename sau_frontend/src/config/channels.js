/**
 * 渠道（内容平台）配置 —— 全站唯一来源
 * primary: 常驻左侧渠道栏；其余收进「更多渠道」
 */
export const CHANNELS = [
  { id: 'douyin', name: '抖音', short: '抖', color: '#161823', primary: true },
  { id: 'xiaohongshu', name: '小红书', short: '红', color: '#fe2c55', primary: true },
  { id: 'tencent', name: '视频号', short: '视', color: '#07c160', primary: true },
  { id: 'kuaishou', name: '快手', short: '快', color: '#ff4906', primary: true },
  { id: 'bilibili', name: 'B站', short: 'B', color: '#00a1d6' },
  { id: 'weibo', name: '微博', short: '微', color: '#e6162d' },
  { id: 'baijiahao', name: '百家号', short: '百', color: '#2932e1' },
  { id: 'alipay', name: '支付宝生活号', short: '支', color: '#1677ff' },
  { id: 'hupu', name: '虎扑', short: '虎', color: '#d6001c' }
]

export const SUMMARY_CHANNEL = { id: 'summary', name: '汇总', short: '总', color: '#0f766e' }

export const CHANNEL_MAP = Object.fromEntries(CHANNELS.map((c) => [c.id, c]))

export const primaryChannels = CHANNELS.filter((c) => c.primary)
export const moreChannels = CHANNELS.filter((c) => !c.primary)

export const isSummary = (id) => !id || id === SUMMARY_CHANNEL.id

export const channelName = (id) =>
  isSummary(id) ? SUMMARY_CHANNEL.name : CHANNEL_MAP[id]?.name || id || '-'

export const channelColor = (id) =>
  isSummary(id) ? SUMMARY_CHANNEL.color : CHANNEL_MAP[id]?.color || 'var(--sau-text-muted)'

export const channelShort = (id) =>
  isSummary(id) ? SUMMARY_CHANNEL.short : CHANNEL_MAP[id]?.short || String(id || '?').slice(0, 1)

/** 渠道内维度页签 */
export const PROMOTION_TABS = [
  { key: 'overview', title: '概览' },
  { key: 'campaign', title: '发布批次' },
  { key: 'post', title: '作品' },
  { key: 'account', title: '账号' }
]

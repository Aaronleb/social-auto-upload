/** 计划与子任务状态字典（列表、详情、看板共用） */
export const CAMPAIGN_STATUS = {
  queued: { label: '排队中', type: 'info' },
  running: { label: '进行中', type: 'warning' },
  success: { label: '已完成', type: 'success' },
  partial: { label: '部分失败', type: 'warning' },
  failed: { label: '失败', type: 'danger' },
  cancelled: { label: '已取消', type: 'info' },
  empty: { label: '空计划', type: 'info' },
  unknown: { label: '未知', type: 'info' }
}

export const JOB_STATUS = {
  queued: { label: '排队中', type: 'info' },
  running: { label: '执行中', type: 'warning' },
  success: { label: '成功', type: 'success' },
  failed: { label: '失败', type: 'danger' },
  cancelled: { label: '已取消', type: 'info' }
}

export const ACTIONS = {
  'upload-video': '视频发布',
  'upload-note': '图文发布'
}

export const campaignStatus = (s) => CAMPAIGN_STATUS[s] || CAMPAIGN_STATUS.unknown
export const jobStatus = (s) => JOB_STATUS[s] || { label: s || '-', type: 'info' }
export const actionLabel = (a) => ACTIONS[a] || a || '-'

export const shortId = (id) => String(id || '').slice(0, 8)

export const shortTime = (t) => {
  if (!t) return '-'
  const d = new Date(t)
  if (Number.isNaN(d.getTime())) return String(t)
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export const fullTime = (t) => {
  if (!t) return '-'
  const d = new Date(t)
  if (Number.isNaN(d.getTime())) return String(t)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

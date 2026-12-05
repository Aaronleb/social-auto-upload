export const DEFAULT_ROUTE = '/promotion/summary/overview'

export function buildModules({
  path,
  lastChannel = 'summary',
  capturePlatform = 'xiaohongshu'
}) {
  const onWorkbench = path.startsWith('/promotion/') && path.endsWith('/overview')
  const onContent = path.startsWith('/creatives')
  const onPublishing = path.startsWith('/promotion') && !onWorkbench
  const onCapture = path.startsWith('/tools/capture') || path.startsWith('/tools/kol')
  const onOperations = path.startsWith('/tools/inbox') || onCapture
  const onJobs = path.startsWith('/management/jobs')
  const onExecution = onJobs || path.startsWith('/schedules')
  const onSystem = path.startsWith('/management') && !onJobs
  const contentPath = onContent ? path : '/creatives/posts'
  const managePath = onSystem ? path : '/management/accounts'

  return [
    {
      id: 'workbench',
      title: '工作台',
      to: `/promotion/${lastChannel || 'summary'}/overview`,
      active: onWorkbench
    },
    { id: 'content', title: '内容中心', to: contentPath, active: onContent },
    {
      id: 'publishing',
      title: '发布中心',
      to: `/promotion/${lastChannel || 'summary'}/campaign`,
      active: onPublishing
    },
    {
      id: 'operations',
      title: '运营中心',
      to: onCapture ? `/tools/capture/${capturePlatform}` : '/tools/inbox',
      active: onOperations
    },
    { id: 'execution', title: '执行与自动化', to: '/management/jobs', active: onExecution },
    { id: 'system', title: '系统管理', to: managePath, active: onSystem }
  ]
}

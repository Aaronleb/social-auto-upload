import { createRouter, createWebHashHistory } from 'vue-router'
import BasicLayout from '@/layout/BasicLayout.vue'

/**
 * 一级入口按用户目标划分，旧路径保留以兼容已有书签。
 * 工作台与发布中心暂共用 /promotion，内容与素材暂共用 /creatives。
 * 运营中心含互动、数据采集与红人名单（/tools/kol/{platform}）。
 */
const routes = [
  {
    path: '/',
    component: BasicLayout,
    redirect: '/promotion/summary/overview',
    children: [
      {
        path: 'promotion/:channel',
        component: () => import('@/views/promotion/PromotionLayout.vue'),
        children: [
          {
            path: '',
            redirect: (to) => `/promotion/${to.params.channel || 'summary'}/post`
          },
          {
            path: 'overview',
            name: 'PromotionOverview',
            component: () => import('@/views/promotion/Overview.vue'),
            meta: { title: '工作台' },
            // 工作台只保留汇总页，旧渠道 overview 书签统一落到这里
            beforeEnter: (to) => {
              if (String(to.params.channel || '') !== 'summary') {
                return { path: '/promotion/summary/overview', replace: true }
              }
            }
          },
          {
            path: 'campaign',
            name: 'PromotionCampaign',
            component: () => import('@/views/promotion/Campaign.vue'),
            meta: { title: '发布批次' }
          },
          {
            path: 'campaign/create',
            name: 'PromotionCampaignCreate',
            component: () => import('@/views/promotion/CampaignCreate.vue'),
            meta: { title: '新建发布' }
          },
          {
            path: 'campaign/:id',
            name: 'PromotionCampaignDetail',
            component: () => import('@/views/promotion/CampaignDetail.vue'),
            meta: { title: '批次详情' }
          },
          {
            path: 'post',
            name: 'PromotionPost',
            component: () => import('@/views/promotion/Post.vue'),
            meta: { title: '作品' }
          },
          {
            path: 'account',
            name: 'PromotionAccount',
            component: () => import('@/views/promotion/Account.vue'),
            meta: { title: '账号' }
          }
        ]
      },
      {
        path: 'creatives/:lib?',
        name: 'Creatives',
        component: () => import('@/views/creatives/Index.vue'),
        meta: { title: '内容中心' }
      },
      {
        path: 'management/accounts',
        name: 'ManagementAccounts',
        component: () => import('@/views/management/Accounts.vue'),
        meta: { title: '账号授权' }
      },
      {
        path: 'management/jobs',
        name: 'ManagementJobs',
        component: () => import('@/views/management/Jobs.vue'),
        meta: { title: '执行任务' }
      },
      {
        path: 'management/platforms',
        name: 'ManagementPlatforms',
        component: () => import('@/views/management/Platforms.vue'),
        meta: { title: '平台能力' }
      },
      {
        path: 'management/roadmap',
        name: 'ManagementRoadmap',
        component: () => import('@/views/management/Roadmap.vue'),
        meta: { title: '功能规划' }
      },
      {
        path: 'management/logs',
        name: 'ManagementLogs',
        component: () => import('@/views/management/Logs.vue'),
        meta: { title: '操作日志' }
      },
      {
        path: 'management/settings',
        name: 'ManagementSettings',
        component: () => import('@/views/management/Settings.vue'),
        meta: { title: '设置' }
      },
      {
        path: 'schedules',
        name: 'Schedules',
        component: () => import('@/views/tools/Schedules.vue'),
        meta: { title: '同步计划' }
      },
      {
        path: 'tools/inbox',
        name: 'ToolsInbox',
        component: () => import('@/views/tools/Inbox.vue'),
        meta: { title: '评论私信' }
      },
      {
        path: 'tools/capture/:platform?',
        name: 'ToolsCapture',
        component: () => import('@/views/tools/Capture.vue'),
        meta: { title: '数据采集' }
      },
      {
        path: 'tools/kol/:platform?',
        name: 'ToolsKol',
        component: () => import('@/views/tools/Kol.vue'),
        meta: { title: '红人名单' }
      },
      { path: 'tools/xhs-notes', redirect: '/tools/capture/xiaohongshu' },
      {
        path: 'about',
        name: 'About',
        component: () => import('@/views/About.vue'),
        meta: { title: '关于' }
      },

      /* ---------- 旧路径兼容 ---------- */
      { path: 'accounts', redirect: '/management/accounts' },
      { path: 'materials', redirect: '/creatives/all' },
      { path: 'publish', redirect: '/promotion/summary/campaign/create' },
      { path: 'jobs', redirect: '/management/jobs' },
      { path: 'inbox', redirect: '/tools/inbox' },
      { path: 'settings', redirect: '/management/settings' },
      { path: 'dashboard', redirect: '/promotion/summary/overview' }
    ]
  },
  { path: '/:pathMatch(.*)*', redirect: '/promotion/summary/overview' }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

export default router

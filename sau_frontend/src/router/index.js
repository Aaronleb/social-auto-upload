import { createRouter, createWebHashHistory } from 'vue-router'
import BasicLayout from '@/layout/BasicLayout.vue'

/**
 * 侧栏是功能模块，模块内部再用页签拆子页面和平台。
 *  - 推广：/promotion/{channel}/{post|campaign}
 *  - 素材：/creatives/{all|video|image|file|posts}
 *  - 互动：/tools/inbox
 *  - 采集：/tools/capture/{platform}
 *  - 任务队列：/management/jobs
 *  - 定时任务：/schedules
 *  - 管理：/management/{accounts|platforms|logs|settings}
 */
const routes = [
  {
    path: '/',
    component: BasicLayout,
    redirect: '/promotion/summary/post',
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
            meta: { title: '概览' }
          },
          {
            path: 'campaign',
            name: 'PromotionCampaign',
            component: () => import('@/views/promotion/Campaign.vue'),
            meta: { title: '发布任务' }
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
            meta: { title: '计划详情' }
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
        meta: { title: '素材' }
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
        meta: { title: '任务队列' }
      },
      {
        path: 'management/platforms',
        name: 'ManagementPlatforms',
        component: () => import('@/views/management/Platforms.vue'),
        meta: { title: '平台能力' }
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
        meta: { title: '定时任务' }
      },
      {
        path: 'tools/inbox',
        name: 'ToolsInbox',
        component: () => import('@/views/tools/Inbox.vue'),
        meta: { title: '互动中心' }
      },
      {
        path: 'tools/capture/:platform?',
        name: 'ToolsCapture',
        component: () => import('@/views/tools/Capture.vue'),
        meta: { title: '数据采集' }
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
      { path: 'dashboard', redirect: '/promotion/summary/post' }
    ]
  },
  { path: '/:pathMatch(.*)*', redirect: '/promotion/summary/post' }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

export default router

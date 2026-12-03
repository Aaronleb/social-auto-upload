<template>
  <div class="layout" :class="{ collapsed: isCollapse }">
    <!-- ============ 侧栏：六个功能模块 ============ -->
    <aside class="sider">
      <div class="brand">
        <div class="mark">SAU</div>
        <div v-show="!isCollapse" class="brand-text">
          <strong>Social Auto Upload</strong>
          <span>多平台发布控制台</span>
        </div>
      </div>

      <nav class="rail" :aria-label="sideNav.label || '侧栏'">
        <p v-show="!isCollapse && sideNav.label" class="rail-group">{{ sideNav.label }}</p>
        <router-link
          v-for="item in sideNav.items"
          :key="item.title"
          :to="item.to"
          class="rail-item"
          :class="{ active: item.active }"
          :title="isCollapse ? item.title : undefined"
        >
          <span v-if="item.mark" class="rail-mark" :style="item.color ? { background: item.color } : undefined">
            {{ item.mark }}
          </span>
          <el-icon v-else class="rail-icon"><component :is="item.icon" /></el-icon>
          <span v-show="!isCollapse" class="rail-label">{{ item.title }}</span>
        </router-link>
      </nav>

      <div class="sider-foot">
        <div class="api-state" :class="{ ok: apiOk }">
          <i class="dot" />
          <span v-show="!isCollapse">{{ apiOk ? 'API 在线' : 'API 离线' }}</span>
        </div>
        <span v-show="!isCollapse" class="ver mono">v{{ appVersion }}</span>
      </div>
    </aside>

    <!-- ============ 主区 ============ -->
    <section class="main">
      <header class="topbar">
        <button
          class="icon-btn"
          type="button"
          :aria-label="isCollapse ? '展开侧栏' : '收起侧栏'"
          @click="isCollapse = !isCollapse"
        >
          <el-icon><Expand v-if="isCollapse" /><Fold v-else /></el-icon>
        </button>

        <nav class="modules" aria-label="功能模块">
          <router-link
            v-for="item in modules"
            :key="item.title"
            :to="item.to"
            class="module-tab"
            :class="{ active: item.active }"
          >
            {{ item.title }}
          </router-link>
        </nav>

        <div class="topbar-right">
          <span class="status-chip" :class="{ off: !apiOk }">
            <i class="dot" />
            {{ apiOk ? '服务正常' : '服务离线' }}
          </span>
          <button class="icon-btn" type="button" aria-label="接口文档" title="接口文档" @click="openDocs">
            <el-icon><Document /></el-icon>
          </button>
          <el-button type="primary" size="small" @click="goPublish">
            <el-icon class="btn-icon"><Upload /></el-icon>
            新建发布
          </el-button>
        </div>
      </header>

      <main class="content">
        <router-view v-slot="{ Component }">
          <transition name="fade-slide" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Document,
  Expand,
  Files,
  Fold,
  Notebook,
  Picture,
  Setting,
  Upload,
  VideoCamera
} from '@element-plus/icons-vue'
import { CHANNELS, SUMMARY_CHANNEL } from '@/config/channels'

const route = useRoute()
const router = useRouter()
const isCollapse = ref(false)
const apiOk = ref(false)
const lastChannel = ref('summary')
const appVersion = '0.5.0'
let timer = null

const promotionTail = (path) => {
  if (path.includes('/campaign/create')) return 'campaign/create'
  if (path.includes('/campaign')) return 'campaign'
  return 'post'
}

const platformItems = (toFor, activeFor) => [
  {
    title: '全部',
    mark: SUMMARY_CHANNEL.short,
    color: SUMMARY_CHANNEL.color,
    to: toFor('summary'),
    active: activeFor('summary')
  },
  ...CHANNELS.map((item) => ({
    title: item.name,
    mark: item.short,
    color: item.color,
    to: toFor(item.id),
    active: activeFor(item.id)
  }))
]

const modules = computed(() => {
  const path = route.path
  const channel = path.startsWith('/promotion') ? route.params.channel || lastChannel.value : lastChannel.value
  const capturePlatform = path.startsWith('/tools/capture') ? route.params.platform || 'xiaohongshu' : 'xiaohongshu'
  const creativePath = path.startsWith('/creatives') ? path : '/creatives/all'
  const onJobs = path.startsWith('/management/jobs')
  const managePath = path.startsWith('/management') && !onJobs ? path.split('?')[0] : '/management/accounts'
  return [
    { title: '推广', to: `/promotion/${channel || 'summary'}/post`, active: path.startsWith('/promotion') },
    { title: '素材', to: creativePath, active: path.startsWith('/creatives') },
    { title: '互动', to: '/tools/inbox', active: path.startsWith('/tools/inbox') },
    { title: '采集', to: `/tools/capture/${capturePlatform}`, active: path.startsWith('/tools/capture') },
    { title: '任务队列', to: '/management/jobs', active: onJobs },
    { title: '定时任务', to: '/schedules', active: path.startsWith('/schedules') },
    { title: '管理', to: managePath, active: path.startsWith('/management') && !onJobs }
  ]
})

const sideNav = computed(() => {
  const path = route.path
  if (path.startsWith('/promotion')) {
    const tail = promotionTail(path)
    const current = String(route.params.channel || 'summary')
    return {
      label: '平台',
      items: platformItems(
        (id) => `/promotion/${id}/${tail}`,
        (id) => current === id
      )
    }
  }
  if (path.startsWith('/creatives')) {
    const libs = [
      { title: '全部素材', mark: '全', to: '/creatives/all', icon: Files },
      { title: '视频', mark: '视', to: '/creatives/video', icon: VideoCamera },
      { title: '图片', mark: '图', to: '/creatives/image', icon: Picture },
      { title: '其他', mark: '其', to: '/creatives/file', icon: Files },
      { title: '帖子库', mark: '帖', to: '/creatives/posts', icon: Notebook }
    ]
    return {
      label: '素材',
      items: libs.map((item) => ({
        ...item,
        active: item.to === '/creatives/all' ? path === '/creatives/all' || path === '/creatives' : path.startsWith(item.to)
      }))
    }
  }
  if (path.startsWith('/tools/inbox')) {
    const current = String(route.query.platform || '')
    return {
      label: '平台',
      items: platformItems(
        (id) => (id === 'summary' ? '/tools/inbox' : { path: '/tools/inbox', query: { platform: id } }),
        (id) => (id === 'summary' ? !current : current === id)
      )
    }
  }
  if (path.startsWith('/tools/capture')) {
    const current = String(route.params.platform || 'xiaohongshu')
    return {
      label: '平台',
      items: CHANNELS.map((item) => ({
        title: item.name,
        mark: item.short,
        color: item.color,
        to: `/tools/capture/${item.id}`,
        active: current === item.id
      }))
    }
  }
  if (path.startsWith('/schedules')) {
    return {
      label: '定时',
      items: [{ title: '拉取计划', mark: '定', to: '/schedules', active: true, icon: Setting }]
    }
  }
  if (path.startsWith('/management/jobs')) {
    const current = String(route.query.platform || '')
    return {
      label: '平台',
      items: platformItems(
        (id) => (id === 'summary' ? '/management/jobs' : { path: '/management/jobs', query: { platform: id } }),
        (id) => (id === 'summary' ? !current : current === id)
      )
    }
  }
  if (path.startsWith('/management')) {
    const pages = [
      { title: '账号', mark: '号', to: '/management/accounts', icon: Setting },
      { title: '平台能力', mark: '能', to: '/management/platforms', icon: Setting },
      { title: '操作日志', mark: '志', to: '/management/logs', icon: Document },
      { title: '设置', mark: '设', to: '/management/settings', icon: Setting }
    ]
    return {
      label: '管理',
      items: pages.map((item) => ({ ...item, active: path.startsWith(item.to) }))
    }
  }
  return { label: '', items: [] }
})

watch(
  () => route.params.channel,
  (ch) => {
    if (ch && ch !== 'summary') lastChannel.value = String(ch)
  },
  { immediate: true }
)

const goPublish = () => router.push(`/promotion/${lastChannel.value}/campaign/create`)

const checkApi = async () => {
  try {
    const res = await fetch('/api/health')
    const data = await res.json()
    apiOk.value = res.ok && data?.code === 200
  } catch {
    apiOk.value = false
  }
}

const openDocs = () => {
  window.open(`${location.protocol}//${location.hostname}:5409/docs`, '_blank')
}

function syncCollapseWithViewport() {
  if (window.innerWidth < 1024) isCollapse.value = true
}

onMounted(() => {
  checkApi()
  timer = setInterval(checkApi, 15000)
  syncCollapseWithViewport()
  window.addEventListener('resize', syncCollapseWithViewport)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
  window.removeEventListener('resize', syncCollapseWithViewport)
})
</script>

<style scoped lang="scss">
.layout {
  display: grid;
  grid-template-columns: 224px minmax(0, 1fr);
  height: 100vh;
  overflow: hidden;
  transition: grid-template-columns 0.2s ease;

  &.collapsed {
    grid-template-columns: 64px minmax(0, 1fr);
  }
}

/* ---------------- 侧栏 ---------------- */
.sider {
  display: flex;
  flex-direction: column;
  min-width: 0;
  color: var(--sau-sider-text);
  background:
    radial-gradient(520px 180px at 8% -4%, rgba(20, 184, 166, 0.16), transparent 70%),
    linear-gradient(180deg, var(--sau-sider-bg) 0%, var(--sau-sider-bg-deep) 100%);
  border-right: 1px solid var(--sau-sider-border);
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  height: var(--sau-header-height);
  padding: 0 16px;
  flex-shrink: 0;
  border-bottom: 1px solid var(--sau-sider-border);
}

.mark {
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  border-radius: var(--sau-radius-md);
  display: grid;
  place-items: center;
  font-size: 11px;
  font-weight: 700;
  color: #062a27;
  background: linear-gradient(135deg, #5eead4, #14b8a6);
  box-shadow: 0 2px 8px rgba(20, 184, 166, 0.32);
}

.brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.3;

  strong {
    font-size: 13px;
    font-weight: 600;
    color: var(--sau-sider-text-strong);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  span {
    font-size: 10px;
    color: var(--sau-sider-group);
    white-space: nowrap;
  }
}

.rail {
  flex: 1;
  overflow-y: auto;
  padding: 10px 10px 12px;
}

.rail-group {
  margin: 6px 0 8px;
  padding: 0 8px;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.1em;
  color: var(--sau-sider-group);
}

.rail-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  height: 32px;
  padding: 0 9px;
  margin-bottom: 2px;
  border-radius: var(--sau-radius-md);
  color: var(--sau-sider-text);
  font-size: var(--sau-fs-body);
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color 0.16s ease, color 0.16s ease;

  &:hover {
    background: var(--sau-sider-hover);
    color: var(--sau-sider-text-strong);
  }

  &.active {
    background: var(--sau-sider-active-bg);
    color: var(--sau-sider-text-strong);

    .rail-mark {
      box-shadow: 0 0 0 2px rgba(45, 212, 191, 0.24);
    }

    .rail-icon {
      color: var(--sau-sider-accent);
    }

    &::before {
      content: '';
      position: absolute;
      left: 0;
      top: 50%;
      transform: translateY(-50%);
      width: 3px;
      height: 16px;
      border-radius: 0 3px 3px 0;
      background: var(--sau-sider-accent);
    }
  }

  &.is-more {
    opacity: 0.92;
  }
}

.rail-mark {
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  flex-shrink: 0;
  border-radius: var(--sau-radius-sm);
  color: #fff;
  font-size: 10px;
  font-weight: 600;
  background: #334155;
}

.rail-mark.summary {
  background: var(--sau-primary);
}

.rail-icon {
  font-size: 15px;
  color: var(--sau-sider-icon);
  flex-shrink: 0;
  transition: color 0.16s ease;
}

.rail-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  line-height: 1.2;
}

.rail-label {
  overflow: hidden;
  text-overflow: ellipsis;
}

.rail-hint {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 11px;
  font-weight: 400;
  color: var(--sau-sider-group);
}

.rail-item.active .rail-hint {
  color: var(--sau-sider-text);
}

.rail-more {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  height: 30px;
  margin: 6px 0 4px;
  padding: 0 9px;
  border: 0;
  border-radius: var(--sau-radius-md);
  background: transparent;
  color: var(--sau-sider-group);
  font-size: var(--sau-fs-sm);
  cursor: pointer;
  transition: background-color 0.16s ease, color 0.16s ease;

  &:hover {
    background: var(--sau-sider-hover);
    color: var(--sau-sider-text);
  }

  .el-icon {
    font-size: 11px;
  }
}

.rail-count {
  margin-left: auto;
  padding: 0 5px;
  border-radius: var(--sau-radius-pill);
  background: rgba(148, 190, 185, 0.16);
  font-size: 10px;
}

.sider-foot {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 16px 16px;
  border-top: 1px solid var(--sau-sider-border);
  font-size: var(--sau-fs-xs);
}

.api-state {
  display: flex;
  align-items: center;
  gap: 6px;
  color: rgba(226, 238, 236, 0.62);

  .dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #94a3b8;
  }

  &.ok {
    color: #7fe9d8;

    .dot {
      background: #2dd4bf;
      box-shadow: 0 0 0 3px rgba(45, 212, 191, 0.16);
    }
  }
}

.ver {
  color: rgba(226, 238, 236, 0.34);
  font-size: 10px;
}

/* ---------------- 主区 ---------------- */
.main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: 100vh;
  background: var(--sau-bg);
}

.topbar {
  display: flex;
  align-items: center;
  gap: 10px;
  height: var(--sau-header-height);
  padding: 0 12px 0 8px;
  flex-shrink: 0;
  background: var(--sau-surface);
  border-bottom: 1px solid var(--sau-border);
}

.icon-btn {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex-shrink: 0;
  border: 0;
  border-radius: var(--sau-radius-md);
  background: transparent;
  color: var(--sau-text-secondary);
  cursor: pointer;
  transition: background-color 0.16s ease, color 0.16s ease;

  &:hover {
    background: var(--sau-surface-sunken);
    color: var(--sau-text);
  }

  .el-icon {
    font-size: 16px;
  }
}

.top-context {
  flex: 1;
  min-width: 0;
  font-size: var(--sau-fs-body);
  font-weight: 600;
  color: var(--sau-text);
}

.modules {
  display: flex;
  align-items: center;
  gap: 2px;
  margin-left: 4px;
  min-width: 0;
  overflow-x: auto;
  scrollbar-width: none;

  &::-webkit-scrollbar {
    display: none;
  }
}

.module-tab {
  position: relative;
  padding: 6px 12px;
  border-radius: var(--sau-radius-md);
  color: var(--sau-text-secondary);
  font-size: var(--sau-fs-body);
  font-weight: 500;
  white-space: nowrap;
  transition: color 0.16s ease, background-color 0.16s ease;

  &:hover {
    color: var(--sau-text);
    background: var(--sau-surface-sunken);
  }

  &.active {
    color: var(--sau-primary);
    background: var(--sau-primary-soft);
  }
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
  flex-shrink: 0;
}

.status-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 22px;
  padding: 0 8px;
  border-radius: var(--sau-radius-pill);
  background: var(--sau-success-soft);
  color: var(--sau-success);
  font-size: var(--sau-fs-sm);
  font-weight: 500;
  white-space: nowrap;

  .dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: currentColor;
  }

  &.off {
    background: var(--sau-danger-soft);
    color: var(--sau-danger);
  }
}

.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}

/* ---------------- 内容区 ---------------- */
.content {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: var(--sau-content-pad-y) var(--sau-content-pad-x) 16px;
}

@media (max-width: 1024px) {
  .content {
    padding: 14px 14px 24px;
  }

  .status-chip {
    display: none;
  }
}
</style>

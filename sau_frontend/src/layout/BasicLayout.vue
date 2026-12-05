<template>
  <div class="layout" :class="{ collapsed: isCollapse }">
    <!-- ============ 侧栏：功能模块 ============ -->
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
          <span
            v-if="item.mark"
            class="rail-mark"
            :style="item.color ? { '--ch': item.color } : undefined"
          >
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
          <el-button type="primary" @click="goPublish">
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
import { buildModules } from '@/config/navigation'

const route = useRoute()
const router = useRouter()
const isCollapse = ref(false)
const apiOk = ref(false)
const lastChannel = ref('summary')
const appVersion = '0.5.0'
let timer = null

const promotionTail = (path) => {
  if (path.includes('/overview')) return 'overview'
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
  const capturePlatform = path.startsWith('/tools/capture') || path.startsWith('/tools/kol')
    ? route.params.platform || 'xiaohongshu'
    : 'xiaohongshu'
  return buildModules({ path, lastChannel: channel, capturePlatform })
})

const sideNav = computed(() => {
  const path = route.path
  // 工作台：单一汇总页，侧栏给跨模块入口，不再按渠道复制概览
  if (path.startsWith('/promotion/') && path.endsWith('/overview')) {
    const items = [
      { title: '总览', mark: '总', color: SUMMARY_CHANNEL.color, to: '/promotion/summary/overview' },
      {
        title: '新建发布',
        mark: '发',
        color: '#0f766e',
        to: `/promotion/${lastChannel.value}/campaign/create`
      },
      { title: '内容库', mark: '文', to: '/creatives/posts' },
      { title: '评论私信', mark: '互', to: '/tools/inbox' },
      { title: '执行任务', mark: '任', to: '/management/jobs' },
      { title: '账号授权', mark: '号', to: '/management/accounts' },
      { title: '发布中心', mark: '批', to: `/promotion/${lastChannel.value}/campaign` }
    ]
    return {
      label: '快捷',
      items: items.map((item) => ({
        ...item,
        active: item.to === '/promotion/summary/overview' ? path.endsWith('/overview') : false
      }))
    }
  }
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
      { title: '内容库', mark: '文', to: '/creatives/posts', icon: Notebook },
      { title: '全部素材', mark: '全', to: '/creatives/all', icon: Files },
      { title: '视频', mark: '视', to: '/creatives/video', icon: VideoCamera },
      { title: '图片', mark: '图', to: '/creatives/image', icon: Picture },
      { title: '其他素材', mark: '其', to: '/creatives/file', icon: Files }
    ]
    return {
      label: '内容',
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
  if (path.startsWith('/tools/capture') || path.startsWith('/tools/kol')) {
    const current = String(route.params.platform || 'xiaohongshu')
    const onKol = path.startsWith('/tools/kol')
    const base = onKol ? '/tools/kol' : '/tools/capture'
    const kolPlatforms = ['xiaohongshu']
    const platformList = onKol ? CHANNELS.filter((item) => kolPlatforms.includes(item.id)) : CHANNELS
    return {
      label: onKol ? '红人' : '采集',
      items: [
        {
          title: '数据采集',
          mark: '采',
          color: '#0f766e',
          to: `/tools/capture/${current}`,
          active: path.startsWith('/tools/capture')
        },
        {
          title: '红人名单',
          mark: '红',
          color: '#fe2c55',
          to: `/tools/kol/${kolPlatforms.includes(current) ? current : 'xiaohongshu'}`,
          active: onKol
        },
        ...platformList.map((item) => ({
          title: item.name,
          mark: item.short,
          color: item.color,
          to: `${base}/${item.id}`,
          active: onKol
            ? path.startsWith('/tools/kol') && current === item.id
            : path.startsWith('/tools/capture') && current === item.id
        }))
      ]
    }
  }
  if (path.startsWith('/schedules')) {
    return {
      label: '自动化',
      items: [
        { title: '执行任务', mark: '任', to: '/management/jobs', active: false, icon: Files },
        { title: '同步计划', mark: '同', to: '/schedules', active: true, icon: Setting }
      ]
    }
  }
  if (path.startsWith('/management/jobs')) {
    const current = String(route.query.platform || '')
    return {
      label: '执行',
      items: [
        { title: '同步计划', mark: '同', to: '/schedules', active: false, icon: Setting },
        ...platformItems(
          (id) => (id === 'summary' ? '/management/jobs' : { path: '/management/jobs', query: { platform: id } }),
          (id) => (id === 'summary' ? !current : current === id)
        )
      ]
    }
  }
  if (path.startsWith('/management')) {
    const pages = [
      { title: '账号授权', mark: '号', to: '/management/accounts', icon: Setting },
      { title: '平台能力', mark: '能', to: '/management/platforms', icon: Setting },
      { title: '功能规划', mark: '规', to: '/management/roadmap', icon: Document },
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
  isCollapse.value = window.innerWidth < 1100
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
  grid-template-columns: var(--sau-sider-width) minmax(0, 1fr);
  height: 100vh;
  overflow: hidden;
  transition: grid-template-columns 0.2s ease;

  &.collapsed {
    grid-template-columns: var(--sau-sider-collapsed) minmax(0, 1fr);
  }
}

/* ---------------- 侧栏 ---------------- */
.sider {
  display: flex;
  flex-direction: column;
  min-width: 0;
  color: var(--sau-sider-text);
  background:
    radial-gradient(420px 160px at 6% -2%, rgba(72, 199, 181, 0.14), transparent 68%),
    linear-gradient(180deg, var(--sau-sider-bg) 0%, var(--sau-sider-bg-deep) 100%);
  border-right: 1px solid var(--sau-sider-border);
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  height: var(--sau-header-height);
  padding: 0 14px;
  flex-shrink: 0;
  border-bottom: 1px solid var(--sau-sider-border);
}

.mark {
  width: 28px;
  height: 28px;
  flex-shrink: 0;
  border-radius: 7px;
  display: grid;
  place-items: center;
  font-family: var(--sau-font-display);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: #04211d;
  background: linear-gradient(150deg, #7fe3d3, #35b8a6);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.4);
}

.brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.25;
  gap: 1px;

  strong {
    font-family: var(--sau-font-display);
    font-size: 12.5px;
    font-weight: 600;
    letter-spacing: 0.01em;
    color: var(--sau-sider-text-strong);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  span {
    font-size: 10px;
    letter-spacing: 0.04em;
    color: var(--sau-sider-group);
    white-space: nowrap;
  }
}

.rail {
  flex: 1;
  overflow-y: auto;
  padding: 8px 8px 14px;
}

.rail-group {
  margin: 10px 0 6px;
  padding: 0 8px;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--sau-sider-group);
}

.rail-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 9px;
  height: 31px;
  padding: 0 8px;
  margin-bottom: 1px;
  border-radius: var(--sau-radius-md);
  color: var(--sau-sider-text);
  font-size: 12.5px;
  font-weight: 450;
  letter-spacing: 0.01em;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;

  &:hover {
    background: var(--sau-sider-hover);
    color: var(--sau-sider-text-strong);
  }

  &.active {
    background: var(--sau-sider-active-bg);
    color: var(--sau-sider-text-strong);
    font-weight: 500;

    .rail-mark {
      opacity: 1;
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
      width: 2px;
      height: 15px;
      border-radius: 0 2px 2px 0;
      background: var(--sau-sider-accent);
    }
  }
}

.rail-mark {
  display: grid;
  place-items: center;
  width: 19px;
  height: 19px;
  flex-shrink: 0;
  border-radius: 5px;
  background: rgba(228, 238, 235, 0.1);
  color: rgba(228, 238, 235, 0.86);
  font-size: 10px;
  font-weight: 600;
  line-height: 1;
  opacity: 0.9;
  transition: opacity 0.15s ease;
}

@supports (color: color-mix(in srgb, red 10%, transparent)) {
  .rail-mark {
    background: color-mix(in srgb, var(--ch, #7d8f8c) 22%, transparent);
    color: color-mix(in srgb, var(--ch, #7d8f8c) 42%, #ffffff);
    box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--ch, #7d8f8c) 26%, transparent);
  }
}

.rail-icon {
  font-size: 14px;
  color: var(--sau-sider-icon);
  flex-shrink: 0;
  transition: color 0.15s ease;
}

.rail-label {
  overflow: hidden;
  text-overflow: ellipsis;
}

.sider-foot {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 14px 12px;
  border-top: 1px solid var(--sau-sider-border);
  font-size: var(--sau-fs-xs);
}

.api-state {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  color: rgba(228, 238, 235, 0.55);
  white-space: nowrap;

  .dot {
    width: 5px;
    height: 5px;
    flex-shrink: 0;
    border-radius: 50%;
    background: #8b9694;
  }

  &.ok {
    color: #7fe0d0;

    .dot {
      background: var(--sau-sider-accent);
      box-shadow: 0 0 0 3px rgba(94, 211, 194, 0.14);
    }
  }
}

.ver {
  color: rgba(228, 238, 235, 0.3);
  font-size: 10px;
  letter-spacing: 0.04em;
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
  gap: 6px;
  height: var(--sau-header-height);
  padding: 0 14px 0 10px;
  flex-shrink: 0;
  background: var(--sau-surface);
  border-bottom: 1px solid var(--sau-border);
  z-index: var(--sau-z-header);
}

.icon-btn {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  border: 0;
  border-radius: var(--sau-radius-md);
  background: transparent;
  color: var(--sau-text-muted);
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;

  &:hover {
    background: var(--sau-surface-sunken);
    color: var(--sau-text);
  }

  .el-icon {
    font-size: 16px;
  }
}

.modules {
  display: flex;
  align-items: stretch;
  align-self: stretch;
  gap: 0;
  margin-left: 6px;
  min-width: 0;
  overflow-x: auto;
  scrollbar-width: none;

  &::-webkit-scrollbar {
    display: none;
  }
}

.module-tab {
  position: relative;
  display: flex;
  align-items: center;
  padding: 0 13px;
  color: var(--sau-text-muted);
  font-size: 13px;
  font-weight: 500;
  letter-spacing: 0.01em;
  white-space: nowrap;
  transition: color 0.15s ease;

  &:hover {
    color: var(--sau-text);
  }

  &.active {
    color: var(--sau-text);
    font-weight: 600;

    &::after {
      content: '';
      position: absolute;
      left: 13px;
      right: 13px;
      bottom: -1px;
      height: 2px;
      border-radius: 2px 2px 0 0;
      background: var(--sau-primary);
    }
  }
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
  padding-left: 12px;
  flex-shrink: 0;
}

.status-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 24px;
  padding: 0 9px;
  border-radius: var(--sau-radius-sm);
  background: var(--sau-success-soft);
  color: var(--sau-success);
  font-size: var(--sau-fs-xs);
  font-weight: 500;
  letter-spacing: 0.01em;
  white-space: nowrap;

  .dot {
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: currentColor;
    box-shadow: 0 0 0 3px rgba(22, 121, 95, 0.12);
  }

  &.off {
    background: var(--sau-danger-soft);
    color: var(--sau-danger);

    .dot {
      box-shadow: 0 0 0 3px rgba(184, 65, 58, 0.12);
    }
  }
}

.btn-icon {
  margin-right: 5px;
  font-size: 14px;
}

/* ---------------- 内容区 ---------------- */
.content {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: var(--sau-content-pad-y) var(--sau-content-pad-x) 28px;
  background:
    radial-gradient(720px 260px at 100% 0%, rgba(14, 124, 112, 0.045), transparent 62%),
    var(--sau-bg);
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

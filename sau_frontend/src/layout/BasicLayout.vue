<template>
  <div class="layout" :class="{ collapsed: isCollapse, 'mobile-open': mobileOpen }">
    <div v-if="mobileOpen" class="scrim" @click="mobileOpen = false" />

    <aside class="sider">
      <div class="brand">
        <div class="mark">SAU</div>
        <div v-show="!isCollapse || mobileOpen" class="brand-text">
          <strong>Social Auto Upload</strong>
          <span>多平台运营控制台</span>
        </div>
      </div>

      <nav class="nav">
        <div v-for="group in menuGroups" :key="group.label" class="nav-group">
          <div v-show="!isCollapse || mobileOpen" class="nav-label">{{ group.label }}</div>
          <el-menu
            :router="true"
            :default-active="activeMenu"
            :collapse="isCollapse && !mobileOpen"
            class="menu"
            background-color="transparent"
            text-color="rgba(226,232,240,.78)"
            active-text-color="#5eead4"
            @select="mobileOpen = false"
          >
            <el-menu-item v-for="item in group.items" :key="item.path" :index="item.path">
              <el-icon><component :is="item.icon" /></el-icon>
              <template #title>{{ item.title }}</template>
            </el-menu-item>
          </el-menu>
        </div>
      </nav>

      <div v-show="!isCollapse || mobileOpen" class="sider-foot">
        <div class="api-pill" :class="apiOk ? 'ok' : 'bad'">
          <span class="dot" />
          API {{ apiOk ? '在线' : '离线' }}
        </div>
        <div class="mono muted">CLI 同源 · web_api</div>
      </div>
    </aside>

    <section class="main">
      <header class="topbar">
        <div class="left">
          <button class="icon-btn" type="button" @click="toggleSider" aria-label="折叠侧栏">
            <el-icon><Fold v-if="!isCollapse" /><Expand v-else /></el-icon>
          </button>
          <el-breadcrumb separator="/">
            <el-breadcrumb-item :to="{ path: '/' }">控制台</el-breadcrumb-item>
            <el-breadcrumb-item>{{ currentTitle }}</el-breadcrumb-item>
          </el-breadcrumb>
        </div>
        <div class="right">
          <el-button text @click="openDocs">接口文档</el-button>
          <el-button type="primary" plain size="small" @click="$router.push('/publish')">去发布</el-button>
        </div>
      </header>

      <div class="tabs" role="tablist">
        <div
          v-for="tab in openTabs"
          :key="tab.path"
          class="tab"
          :class="{ active: route.path === tab.path }"
          role="tab"
          @click="$router.push(tab.path)"
        >
          <span>{{ tab.title }}</span>
          <button
            v-if="tab.path !== '/'"
            class="tab-close"
            type="button"
            aria-label="关闭"
            @click.stop="closeTab(tab.path)"
          >
            ×
          </button>
        </div>
      </div>

      <main class="content">
        <router-view />
      </main>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ChatDotRound,
  Expand,
  Fold,
  HomeFilled,
  List,
  Picture,
  Upload,
  User,
  InfoFilled,
  Setting
} from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const isCollapse = ref(localStorage.getItem('sau_sider_collapse') === '1')
const mobileOpen = ref(false)
const apiOk = ref(false)
let timer = null

const menuGroups = [
  {
    label: '日常运营',
    items: [
      { path: '/', title: '工作台', icon: HomeFilled },
      { path: '/accounts', title: '账号管理', icon: User },
      { path: '/materials', title: '素材库', icon: Picture },
      { path: '/publish', title: '发布中心', icon: Upload },
      { path: '/inbox', title: '互动中心', icon: ChatDotRound },
      { path: '/jobs', title: '任务队列', icon: List }
    ]
  },
  {
    label: '系统',
    items: [
      { path: '/settings', title: '设置', icon: Setting },
      { path: '/about', title: '关于', icon: InfoFilled }
    ]
  }
]

const flatMenus = menuGroups.flatMap((g) => g.items)

const openTabs = ref([{ path: '/', title: '工作台' }])

const activeMenu = computed(() => route.path)
const currentTitle = computed(() => flatMenus.find((m) => m.path === route.path)?.title || '页面')

watch(
  () => route.path,
  (path) => {
    const item = flatMenus.find((m) => m.path === path)
    if (!item) return
    if (!openTabs.value.some((t) => t.path === path)) {
      openTabs.value.push({ path: item.path, title: item.title })
    }
  },
  { immediate: true }
)

const toggleSider = () => {
  if (window.matchMedia('(max-width: 900px)').matches) {
    mobileOpen.value = !mobileOpen.value
    return
  }
  isCollapse.value = !isCollapse.value
  localStorage.setItem('sau_sider_collapse', isCollapse.value ? '1' : '0')
}

const closeTab = (path) => {
  const idx = openTabs.value.findIndex((t) => t.path === path)
  if (idx < 0) return
  openTabs.value.splice(idx, 1)
  if (route.path === path) {
    const fallback = openTabs.value[Math.max(0, idx - 1)] || openTabs.value[0]
    router.push(fallback?.path || '/')
  }
}

const checkApi = async () => {
  if (document.hidden) return
  try {
    const res = await fetch('/api/health')
    const data = await res.json()
    apiOk.value = res.ok && data?.code === 200
  } catch {
    apiOk.value = false
  }
}

const openDocs = () => {
  window.open('/docs', '_blank')
}

onMounted(() => {
  checkApi()
  timer = setInterval(checkApi, 20000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<style scoped lang="scss">
@use '@/styles/variables.scss' as *;

.layout {
  display: grid;
  grid-template-columns: $sidebar-width 1fr;
  min-height: 100vh;
  transition: grid-template-columns 0.2s ease;

  &.collapsed {
    grid-template-columns: $sidebar-collapsed 1fr;
  }
}

.scrim {
  display: none;
}

.sider {
  position: sticky;
  top: 0;
  height: 100vh;
  display: flex;
  flex-direction: column;
  z-index: 30;
  background:
    radial-gradient(900px 320px at 0% 0%, rgba(13, 148, 136, 0.2), transparent 55%),
    linear-gradient(180deg, $sidebar-bg 0%, $sidebar-bg-deep 100%);
  color: #e2e8f0;
  border-right: 1px solid rgba(148, 163, 184, 0.08);
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  height: $header-height;
  padding: 0 16px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.1);
}

.mark {
  width: 36px;
  height: 36px;
  border-radius: 11px;
  display: grid;
  place-items: center;
  font-size: 12px;
  font-weight: 700;
  color: #042f2e;
  background: linear-gradient(135deg, #5eead4, #14b8a6);
  flex-shrink: 0;
}

.brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;

  strong {
    font-size: 14px;
    white-space: nowrap;
  }

  span {
    font-size: 11px;
    color: rgba(148, 163, 184, 0.9);
  }
}

.nav {
  flex: 1;
  overflow: auto;
  padding: 10px 8px 8px;
}

.nav-group + .nav-group {
  margin-top: 14px;
}

.nav-label {
  padding: 4px 12px 8px;
  font-size: 11px;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: rgba(148, 163, 184, 0.55);
}

.menu {
  border-right: none;

  :deep(.el-menu-item) {
    border-radius: 10px;
    margin-bottom: 4px;
    height: 42px;

    &.is-active {
      background: rgba(13, 148, 136, 0.18) !important;
    }

    &:hover {
      background: rgba(148, 163, 184, 0.08) !important;
    }
  }
}

.sider-foot {
  padding: 12px 14px 16px;
  border-top: 1px solid rgba(148, 163, 184, 0.08);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.api-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  width: fit-content;
  padding: 4px 10px;
  border-radius: 8px;
  font-size: 12px;
  background: rgba(148, 163, 184, 0.08);

  .dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #94a3b8;
  }

  &.ok .dot { background: #2dd4bf; }
  &.bad .dot { background: #f87171; }
}

.muted { color: rgba(148, 163, 184, 0.7); font-size: 11px; }

.main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  background:
    radial-gradient(900px 240px at 12% -10%, rgba(13, 148, 136, 0.08), transparent 60%),
    $bg-page;
}

.topbar {
  height: $header-height;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 18px;
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid $border-soft;
  position: sticky;
  top: 0;
  z-index: 20;
}

.left,
.right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.icon-btn {
  border: 0;
  background: transparent;
  width: 34px;
  height: 34px;
  border-radius: 8px;
  cursor: pointer;
  display: grid;
  place-items: center;

  &:hover {
    background: rgba(15, 23, 42, 0.05);
  }
}

.tabs {
  display: flex;
  gap: 0;
  padding: 0 12px;
  overflow-x: auto;
  background: rgba(255, 255, 255, 0.65);
  border-bottom: 1px solid $border-soft;
  min-height: $tabs-height;
}

.tab {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 0;
  background: transparent;
  color: $text-muted;
  padding: 10px 14px;
  font-size: 13px;
  cursor: pointer;
  white-space: nowrap;

  &::after {
    content: '';
    position: absolute;
    left: 12px;
    right: 12px;
    bottom: 0;
    height: 2px;
    border-radius: 2px;
    background: transparent;
  }

  &.active {
    color: $primary-hover;
    font-weight: 600;

    &::after {
      background: $primary;
    }
  }

  &:hover {
    color: $text;
  }
}

.tab-close {
  border: 0;
  background: transparent;
  color: inherit;
  opacity: 0.55;
  cursor: pointer;
  font-size: 14px;
  line-height: 1;
  padding: 0 2px;
  border-radius: 4px;

  &:hover {
    opacity: 1;
    background: rgba(15, 23, 42, 0.06);
  }
}

.content {
  padding: 18px 20px 28px;
  flex: 1;
  min-height: 0;
}

@media (max-width: 900px) {
  .layout {
    grid-template-columns: 1fr;
  }

  .sider {
    position: fixed;
    left: 0;
    top: 0;
    width: min(84vw, 280px);
    transform: translateX(-105%);
    transition: transform 0.2s ease;
    box-shadow: 8px 0 32px rgba(2, 6, 23, 0.35);
  }

  .layout.mobile-open .sider {
    transform: translateX(0);
  }

  .scrim {
    display: block;
    position: fixed;
    inset: 0;
    background: rgba(2, 6, 23, 0.45);
    z-index: 25;
  }

  .content {
    padding: 14px 12px 24px;
  }
}
</style>

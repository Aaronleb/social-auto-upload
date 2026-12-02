<template>
  <div class="layout" :class="{ collapsed: isCollapse }">
    <aside class="sider">
      <div class="brand">
        <div class="mark">SAU</div>
        <div v-show="!isCollapse" class="brand-text">
          <strong>Social Auto Upload</strong>
          <span>多平台发布控制台</span>
        </div>
      </div>
      <el-menu
        :router="true"
        :default-active="activeMenu"
        :collapse="isCollapse"
        class="menu"
        background-color="transparent"
        text-color="rgba(226,232,240,.78)"
        active-text-color="#5eead4"
      >
        <el-menu-item v-for="item in menus" :key="item.path" :index="item.path">
          <el-icon><component :is="item.icon" /></el-icon>
          <template #title>{{ item.title }}</template>
        </el-menu-item>
      </el-menu>
      <div v-show="!isCollapse" class="sider-foot mono">CLI 同源 · web_api</div>
    </aside>

    <section class="main">
      <header class="topbar">
        <div class="left">
          <button class="icon-btn" type="button" @click="isCollapse = !isCollapse">
            <el-icon><Fold v-if="!isCollapse" /><Expand v-else /></el-icon>
          </button>
          <el-breadcrumb separator="/">
            <el-breadcrumb-item :to="{ path: '/' }">控制台</el-breadcrumb-item>
            <el-breadcrumb-item>{{ currentTitle }}</el-breadcrumb-item>
          </el-breadcrumb>
        </div>
        <div class="right">
          <el-tag :type="apiOk ? 'success' : 'danger'" effect="plain" round size="small">
            API {{ apiOk ? '在线' : '离线' }}
          </el-tag>
          <el-button text @click="openDocs">接口文档</el-button>
          <el-button type="primary" plain size="small" @click="$router.push('/publish')">去发布</el-button>
        </div>
      </header>

      <div class="tabs">
        <button
          v-for="tab in openTabs"
          :key="tab.path"
          class="tab"
          :class="{ active: route.path === tab.path }"
          type="button"
          @click="$router.push(tab.path)"
        >
          {{ tab.title }}
        </button>
      </div>

      <main class="content">
        <router-view />
      </main>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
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
const isCollapse = ref(false)
const apiOk = ref(false)
let timer = null

const menus = [
  { path: '/', title: '工作台', icon: HomeFilled },
  { path: '/accounts', title: '账号管理', icon: User },
  { path: '/materials', title: '素材库', icon: Picture },
  { path: '/publish', title: '发布中心', icon: Upload },
  { path: '/inbox', title: '互动中心', icon: ChatDotRound },
  { path: '/jobs', title: '任务队列', icon: List },
  { path: '/settings', title: '设置', icon: Setting },
  { path: '/about', title: '关于', icon: InfoFilled }
]

const openTabs = ref([
  { path: '/', title: '工作台' }
])

const activeMenu = computed(() => route.path)
const currentTitle = computed(() => menus.find((m) => m.path === route.path)?.title || '页面')

watch(
  () => route.path,
  (path) => {
    const item = menus.find((m) => m.path === path)
    if (!item) return
    if (!openTabs.value.some((t) => t.path === path)) {
      openTabs.value.push({ path: item.path, title: item.title })
    }
  },
  { immediate: true }
)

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
  window.open('http://127.0.0.1:5409/docs', '_blank')
}

onMounted(() => {
  checkApi()
  timer = setInterval(checkApi, 8000)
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

.sider {
  display: flex;
  flex-direction: column;
  background:
    radial-gradient(1200px 400px at 0% 0%, rgba(13, 148, 136, 0.22), transparent 55%),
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
  width: 34px;
  height: 34px;
  border-radius: 10px;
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

.menu {
  border-right: none;
  padding: 12px 8px;
  flex: 1;

  :deep(.el-menu-item) {
    border-radius: 10px;
    margin-bottom: 4px;
    height: 44px;

    &.is-active {
      background: rgba(13, 148, 136, 0.18) !important;
    }

    &:hover {
      background: rgba(148, 163, 184, 0.08) !important;
    }
  }
}

.sider-foot {
  padding: 12px 16px 18px;
  font-size: 11px;
  color: rgba(148, 163, 184, 0.7);
}

.main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  background:
    linear-gradient(180deg, rgba(13, 148, 136, 0.05), transparent 180px),
    $bg-page;
}

.topbar {
  height: $header-height;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 18px;
  background: rgba(255, 255, 255, 0.86);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid rgba(15, 23, 42, 0.06);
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
  gap: 6px;
  padding: 10px 18px 0;
  overflow-x: auto;
}

.tab {
  border: 1px solid rgba(15, 23, 42, 0.08);
  background: #fff;
  color: $text-muted;
  border-radius: 999px;
  padding: 6px 12px;
  font-size: 12px;
  cursor: pointer;

  &.active {
    color: #0f766e;
    border-color: rgba(13, 148, 136, 0.35);
    background: rgba(13, 148, 136, 0.08);
    font-weight: 600;
  }
}

.content {
  padding: 16px 18px 24px;
  flex: 1;
  min-height: 0;
}
</style>

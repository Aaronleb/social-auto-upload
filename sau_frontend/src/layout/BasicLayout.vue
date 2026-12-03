<template>
  <div class="layout" :class="{ collapsed: isCollapse }">
    <!-- ============ 侧栏（随模块切换内容） ============ -->
    <aside class="sider">
      <div class="brand">
        <div class="mark">SAU</div>
        <div v-show="!isCollapse" class="brand-text">
          <strong>Social Auto Upload</strong>
          <span>多平台发布控制台</span>
        </div>
      </div>

      <nav class="rail" aria-label="模块内导航">
        <template v-if="activeModule === 'promotion'">
          <p v-show="!isCollapse" class="rail-group">渠道</p>
          <router-link
            :to="`/promotion/summary/overview`"
            class="rail-item"
            :class="{ active: route.params.channel === 'summary' }"
            :title="isCollapse ? '汇总' : undefined"
          >
            <span class="rail-mark summary">总</span>
            <span v-show="!isCollapse" class="rail-label">汇总</span>
          </router-link>

          <router-link
            v-for="c in primaryChannels"
            :key="c.id"
            :to="`/promotion/${c.id}/overview`"
            class="rail-item"
            :class="{ active: route.params.channel === c.id }"
            :title="isCollapse ? c.name : undefined"
          >
            <span class="rail-mark" :style="{ background: c.color }">{{ c.short }}</span>
            <span v-show="!isCollapse" class="rail-label">{{ c.name }}</span>
          </router-link>

          <button v-show="!isCollapse" type="button" class="rail-more" @click="showMore = !showMore">
            <el-icon><component :is="showMore ? ArrowUp : ArrowDown" /></el-icon>
            更多渠道
            <span class="rail-count">{{ moreChannels.length }}</span>
          </button>

          <template v-if="showMore">
            <router-link
              v-for="c in moreChannels"
              :key="c.id"
              :to="`/promotion/${c.id}/overview`"
              class="rail-item is-more"
              :class="{ active: route.params.channel === c.id }"
              :title="isCollapse ? c.name : undefined"
            >
              <span class="rail-mark" :style="{ background: c.color }">{{ c.short }}</span>
              <span v-show="!isCollapse" class="rail-label">{{ c.name }}</span>
            </router-link>
          </template>
        </template>

        <template v-else-if="activeModule === 'creatives'">
          <p v-show="!isCollapse" class="rail-group">素材库</p>
          <router-link
            v-for="lib in creativeLibs"
            :key="lib.key"
            :to="`/creatives/${lib.key}`"
            class="rail-item"
            :class="{ active: (route.params.lib || 'all') === lib.key }"
            :title="isCollapse ? lib.title : undefined"
          >
            <el-icon class="rail-icon"><component :is="lib.icon" /></el-icon>
            <span v-show="!isCollapse" class="rail-label">{{ lib.title }}</span>
          </router-link>
        </template>

        <template v-else-if="activeModule === 'management'">
          <p v-show="!isCollapse" class="rail-group">管理</p>
          <router-link
            v-for="item in manageItems"
            :key="item.path"
            :to="item.path"
            class="rail-item"
            :class="{ active: route.path === item.path }"
            :title="isCollapse ? item.title : undefined"
          >
            <el-icon class="rail-icon"><component :is="item.icon" /></el-icon>
            <span v-show="!isCollapse" class="rail-label">{{ item.title }}</span>
          </router-link>
        </template>

        <template v-else>
          <p v-show="!isCollapse" class="rail-group">工具</p>
          <router-link
            v-for="item in toolItems"
            :key="item.path"
            :to="item.path"
            class="rail-item"
            :class="{ active: route.path === item.path }"
            :title="isCollapse ? item.title : undefined"
          >
            <el-icon class="rail-icon"><component :is="item.icon" /></el-icon>
            <span v-show="!isCollapse" class="rail-label">{{ item.title }}</span>
          </router-link>
        </template>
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

        <nav class="modules" aria-label="顶部模块">
          <router-link
            v-for="m in modules"
            :key="m.key"
            :to="m.to()"
            class="module-tab"
            :class="{ active: activeModule === m.key }"
          >
            {{ m.title }}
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
  ArrowDown,
  ArrowUp,
  ChatDotRound,
  Document,
  Expand,
  Files,
  Fold,
  Grid,
  List,
  Picture,
  Refresh,
  Setting,
  Upload,
  User,
  VideoCamera
} from '@element-plus/icons-vue'
import { moreChannels, primaryChannels } from '@/config/channels'

const route = useRoute()
const router = useRouter()
const isCollapse = ref(false)
const apiOk = ref(false)
const showMore = ref(false)
const lastChannel = ref('summary')
const appVersion = '0.5.0'
let timer = null

const modules = [
  { key: 'promotion', title: '推广', to: () => `/promotion/${lastChannel.value}/overview` },
  { key: 'creatives', title: '素材', to: () => '/creatives/all' },
  { key: 'management', title: '管理', to: () => '/management/accounts' },
  { key: 'tools', title: '工具', to: () => '/tools/inbox' }
]

const creativeLibs = [
  { key: 'all', title: '全部素材', icon: Grid },
  { key: 'video', title: '视频', icon: VideoCamera },
  { key: 'image', title: '图片', icon: Picture },
  { key: 'file', title: '其他', icon: Files },
  { key: 'posts', title: '帖子库', icon: Document }
]

const manageItems = [
  { path: '/management/accounts', title: '账号授权', icon: User },
  { path: '/management/jobs', title: '任务队列', icon: List },
  { path: '/management/platforms', title: '平台能力', icon: Grid },
  { path: '/management/logs', title: '操作日志', icon: Document },
  { path: '/management/settings', title: '设置', icon: Setting }
]

const toolItems = [
  { path: '/tools/inbox', title: '互动中心', icon: ChatDotRound }
]

const moduleOf = (path) => {
  if (path.startsWith('/promotion')) return 'promotion'
  if (path.startsWith('/creatives')) return 'creatives'
  if (path.startsWith('/management')) return 'management'
  if (path.startsWith('/tools')) return 'tools'
  return 'management'
}

const activeModule = computed(() => moduleOf(route.path))

watch(
  () => route.params.channel,
  (ch) => {
    if (ch && ch !== 'summary') {
      lastChannel.value = String(ch)
      if (moreChannels.some((c) => c.id === ch)) showMore.value = true
    }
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
  text-transform: uppercase;
  color: var(--sau-sider-group);
}

.rail-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 9px;
  height: 36px;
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

.rail-label {
  overflow: hidden;
  text-overflow: ellipsis;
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
  padding: 0 16px 0 12px;
  flex-shrink: 0;
  background: var(--sau-surface);
  border-bottom: 1px solid var(--sau-border);
}

.icon-btn {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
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
  height: 26px;
  padding: 0 10px;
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
  padding: var(--sau-content-pad-y) var(--sau-content-pad-x) 28px;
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

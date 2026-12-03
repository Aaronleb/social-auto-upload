<template>
  <div class="page">
    <PageHeader :title="pageTitle" :desc="pageDesc">
      <template #actions>
        <el-button :loading="loading" @click="refresh(false)">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button :loading="validating" @click="refresh(true)">校验账号</el-button>
        <el-button type="primary" @click="$router.push(createPath)">
          <el-icon class="btn-icon"><Plus /></el-icon>
          新建发布
        </el-button>
      </template>
    </PageHeader>

    <!-- 指标卡 -->
    <div class="stat-grid">
      <StatCard label="账号总数" :value="accounts.length" :icon="User" tone="primary">
        <template #hint>
          有效 {{ validCount }} · 待校验 {{ unknownCount }}<template v-if="invalidCount">
            · 异常 {{ invalidCount }}</template>
        </template>
      </StatCard>
      <StatCard label="素材总数" :value="materials.length" :icon="Picture" tone="info">
        <template #hint>视频 {{ videoCount }} · 图片 {{ imageCount }}</template>
      </StatCard>
      <StatCard label="发布任务" :value="jobs.length" :icon="Tickets" tone="warning">
        <template #hint>
          成功 {{ successCount }} · 失败 {{ failedCount }} · 进行中 {{ activeCount }}
        </template>
      </StatCard>
      <StatCard
        v-if="platform"
        label="成功任务"
        :value="successCount"
        :icon="CircleCheck"
        tone="success"
      >
        <template #hint>失败 {{ failedCount }} · 进行中 {{ activeCount }}</template>
      </StatCard>
      <StatCard v-else label="已接入平台" :value="platforms.length" :icon="Connection" tone="success">
        <template #hint>支持 Web 扫码发布</template>
      </StatCard>
    </div>

    <div class="grid-2" :class="{ 'is-single': !!platform }">
      <!-- 平台健康度（仅汇总视图展示） -->
      <SectionCard v-if="!platform" title="平台账号健康度" :icon="DataLine">
        <template #extra>
          <el-button link type="primary" @click="$router.push(accountPath)">管理账号</el-button>
        </template>

        <ul v-if="platformHealth.length" class="health-list">
          <li v-for="p in platformHealth" :key="p.id" class="health-row">
            <div class="health-name">
              <span class="platform-dot" :class="{ on: p.valid > 0 }" />
              <strong>{{ p.name }}</strong>
              <span class="cell-sub">{{ p.total }} 个账号</span>
            </div>
            <div class="health-meta">
              <div v-if="p.total" class="ratio" :title="`有效占比 ${p.ratio}%`">
                <span class="ratio-fill" :style="{ width: `${p.ratio}%` }" />
              </div>
              <div class="tags">
                <el-tag v-if="p.valid" size="small" type="success">有效 {{ p.valid }}</el-tag>
                <el-tag v-if="p.bad" size="small" type="danger">异常 {{ p.bad }}</el-tag>
                <el-tag v-if="p.total && !p.valid && !p.bad" size="small" type="info">
                  待校验 {{ p.total }}
                </el-tag>
                <el-tag v-if="!p.total" size="small" type="info">未配置</el-tag>
                <el-button
                  v-if="!p.total"
                  link
                  type="primary"
                  class="row-link"
                  @click="$router.push(accountPath)"
                >
                  去登录
                </el-button>
                <el-button
                  v-else
                  link
                  type="primary"
                  class="row-link"
                  @click="$router.push(`/promotion/${p.id}/campaign/create`)"
                >
                  去发布
                </el-button>
              </div>
            </div>
          </li>
        </ul>
        <EmptyState v-else title="暂无平台信息" desc="接口未返回平台列表，请检查服务状态" />
      </SectionCard>

      <div class="right-col">
        <!-- 快捷入口 -->
        <SectionCard title="快捷入口" :icon="Grid">
          <div class="shortcuts">
            <button
              v-for="s in shortcuts"
              :key="s.path"
              type="button"
              class="shortcut"
              @click="$router.push(s.path)"
            >
              <span class="shortcut-icon"><el-icon><component :is="s.icon" /></el-icon></span>
              <span class="shortcut-text">
                <strong>{{ s.title }}</strong>
                <small>{{ s.desc }}</small>
              </span>
            </button>
          </div>
        </SectionCard>

        <!-- 最近任务 -->
        <SectionCard title="最近任务" :icon="List" :padded="false">
          <template #extra>
            <el-button link type="primary" @click="$router.push(campaignPath)">全部任务</el-button>
          </template>
          <el-table v-if="jobs.length" :data="jobs.slice(0, 6)" size="small">
            <el-table-column label="平台" width="96">
              <template #default="{ row }">
                <span class="platform-cell">{{ platformName(row.payload?.platform) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="88">
              <template #default="{ row }">
                <el-tag size="small" :type="statusType(row.status)">
                  {{ statusLabel(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="信息" min-width="160" show-overflow-tooltip>
              <template #default="{ row }">
                <span :class="{ 'cell-sub': !!row.error }">
                  {{ row.error || row.payload?.title || '-' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="时间" width="150">
              <template #default="{ row }">
                <span class="cell-sub">{{ formatTime(row.updated_at || row.created_at) }}</span>
              </template>
            </el-table-column>
          </el-table>
          <EmptyState
            v-else
            title="还没有发布任务"
            desc="从发布中心提交内容后，这里会展示最新执行状态"
            :icon="Tickets"
          >
            <template #action>
              <el-button type="primary" size="small" @click="$router.push(createPath)">
                去发布
              </el-button>
            </template>
          </EmptyState>
        </SectionCard>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import {
  CircleCheck,
  Connection,
  DataLine,
  Grid,
  List,
  Picture,
  Plus,
  Refresh,
  Setting,
  Tickets,
  Upload,
  User
} from '@element-plus/icons-vue'
import { accountApi } from '@/api/account'
import { materialApi } from '@/api/material'
import { jobsApi } from '@/api/jobs'
import PageHeader from '@/components/PageHeader.vue'
import StatCard from '@/components/StatCard.vue'
import SectionCard from '@/components/SectionCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import { channelName } from '@/config/channels'

const props = defineProps({
  platform: { type: String, default: '' }
})

const pageTitle = computed(() => (props.platform ? '概览' : '全渠道概览'))
const pageDesc = computed(() =>
  props.platform
    ? `${channelName(props.platform)} 的账号健康度与发布任务`
    : '账号健康度、素材与发布任务一览'
)

const loading = ref(false)
const validating = ref(false)
const accounts = ref([])
const materials = ref([])
const jobs = ref([])
const platforms = ref([])

const videoCount = computed(() => materials.value.filter((m) => m.kind === 'video').length)
const imageCount = computed(() => materials.value.filter((m) => m.kind === 'image').length)
const successCount = computed(() => jobs.value.filter((j) => j.status === 'success').length)
const failedCount = computed(() => jobs.value.filter((j) => j.status === 'failed').length)
const activeCount = computed(
  () => jobs.value.filter((j) => j.status === 'queued' || j.status === 'running').length
)
const validCount = computed(() => accounts.value.filter((a) => a.status === 'valid').length)
const invalidCount = computed(
  () => accounts.value.filter((a) => a.status === 'invalid' || a.status === 'missing').length
)
const unknownCount = computed(() => accounts.value.filter((a) => a.status === 'unknown').length)

const platformHealth = computed(() =>
  platforms.value.map((p) => {
    const list = accounts.value.filter((a) => a.platform === p.id)
    const valid = list.filter((a) => a.status === 'valid').length
    return {
      id: p.id,
      name: p.name,
      total: list.length,
      valid,
      bad: list.filter((a) => a.status === 'invalid' || a.status === 'missing').length,
      unknown: list.filter((a) => !a.status || a.status === 'unknown').length,
      ratio: list.length ? Math.round((valid / list.length) * 100) : 0
    }
  })
)

const channelKey = computed(() => props.platform || 'summary')
const createPath = computed(() => `/promotion/${channelKey.value}/campaign/create`)
const accountPath = computed(() =>
  props.platform ? `/promotion/${props.platform}/account` : '/management/accounts'
)
const campaignPath = computed(() =>
  props.platform ? `/promotion/${props.platform}/campaign` : '/management/jobs'
)

const shortcuts = computed(() => [
  { path: accountPath.value, title: '扫码登录', desc: '新增平台账号', icon: User },
  { path: '/creatives/all', title: '上传素材', desc: '视频 / 图片', icon: Picture },
  { path: createPath.value, title: '发布内容', desc: '多账号批量入队', icon: Upload },
  { path: '/tools/inbox', title: '互动中心', desc: '评论 / 私信同步', icon: DataLine },
  { path: campaignPath.value, title: '任务队列', desc: '查看执行状态', icon: List },
  { path: '/management/settings', title: '系统设置', desc: '路径与 Token', icon: Setting }
])

const platformNameMap = computed(() =>
  Object.fromEntries(platforms.value.map((p) => [p.id, p.name]))
)

const platformName = (id) => platformNameMap.value[id] || id || '-'

const STATUS = {
  success: { label: '成功', type: 'success' },
  failed: { label: '失败', type: 'danger' },
  running: { label: '执行中', type: 'warning' },
  queued: { label: '排队中', type: 'info' },
  cancelled: { label: '已取消', type: 'info' }
}

const statusType = (s) => STATUS[s]?.type || 'info'
const statusLabel = (s) => STATUS[s]?.label || s

const formatTime = (t) => {
  if (!t) return '-'
  const d = new Date(t)
  if (Number.isNaN(d.getTime())) return '-'
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

const refresh = async (validate = false) => {
  loading.value = true
  if (validate) validating.value = true
  try {
    const [p, a, m, j] = await Promise.all([
      accountApi.getPlatforms(),
      accountApi.getAccounts(Boolean(validate)),
      materialApi.getAllMaterials(),
      jobsApi.list(30, null, props.platform || undefined)
    ])
    platforms.value = (p.data || []).filter((x) => !props.platform || x.id === props.platform)
    accounts.value = (a.data || []).filter((x) => !props.platform || x.platform === props.platform)
    materials.value = m.data || []
    jobs.value = j.data || []
  } finally {
    loading.value = false
    validating.value = false
  }
}

watch(
  () => props.platform,
  () => refresh(false)
)

onMounted(() => refresh(false))
</script>

<style scoped>
.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}

.grid-2 {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr);
  gap: var(--sau-space-4);
  align-items: start;
}

.right-col {
  display: flex;
  flex-direction: column;
  gap: var(--sau-space-4);
  min-width: 0;
}

@media (max-width: 1180px) {
  .grid-2 {
    grid-template-columns: minmax(0, 1fr);
  }
}

.grid-2.is-single {
  grid-template-columns: minmax(0, 1fr);
}

/* 健康度列表 */
.health-list {
  display: flex;
  flex-direction: column;
}

.health-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 9px 0;
  border-bottom: 1px solid var(--sau-border-subtle);

  &:last-child {
    border-bottom: 0;
  }
}

.health-name {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;

  strong {
    font-size: var(--sau-fs-body);
    font-weight: 500;
    white-space: nowrap;
  }
}

.platform-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--sau-border-strong);
  flex-shrink: 0;

  &.on {
    background: var(--sau-success);
    box-shadow: 0 0 0 3px var(--sau-success-soft);
  }
}

.health-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.ratio {
  width: 64px;
  height: 4px;
  border-radius: var(--sau-radius-pill);
  background: var(--sau-border-subtle);
  overflow: hidden;
}

.ratio-fill {
  display: block;
  height: 100%;
  border-radius: var(--sau-radius-pill);
  background: var(--sau-primary);
  transition: width 0.3s ease;
}

.tags {
  display: flex;
  align-items: center;
  gap: 6px;
}

.row-link {
  font-size: var(--sau-fs-sm);
}

/* 快捷入口 */
.shortcuts {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
  gap: 10px;
}

@media (max-width: 720px) {
  .shortcuts {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.shortcut {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--sau-border);
  border-radius: var(--sau-radius-md);
  background: var(--sau-surface);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease, box-shadow 0.16s ease;

  &:hover {
    border-color: var(--sau-primary-border);
    background: var(--sau-primary-soft);
    box-shadow: var(--sau-shadow-xs);
  }

  &:hover .shortcut-icon {
    background: var(--sau-surface);
  }
}

.shortcut-icon {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  border-radius: var(--sau-radius-sm);
  background: var(--sau-surface-sunken);
  color: var(--sau-primary);
  font-size: 15px;
  transition: background-color 0.16s ease;
}

.shortcut-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.35;

  strong {
    font-size: var(--sau-fs-body);
    font-weight: 500;
    color: var(--sau-text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  small {
    font-size: var(--sau-fs-xs);
    color: var(--sau-text-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
}

.platform-cell {
  font-weight: 500;
  color: var(--sau-text-secondary);
}
</style>

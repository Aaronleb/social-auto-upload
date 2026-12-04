<template>
  <div class="page">
    <PageHeader :title="pageTitle" :desc="pageDesc">
      <template #actions>
        <span class="poll-hint"><i class="live-dot" />每 3 秒自动刷新</span>
        <el-button :loading="loading" @click="load">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button :disabled="!filtered.length" @click="exportJobs">
          <el-icon class="btn-icon"><Download /></el-icon>
          导出
        </el-button>
        <el-button type="primary" @click="goCreate">新建发布</el-button>
      </template>
    </PageHeader>

    <el-alert
      v-if="executionMode === 'remote'"
      class="worker-alert"
      type="info"
      :closable="false"
      show-icon
      :title="workerBanner"
    />

    <SectionCard title="执行任务" :icon="List" :padded="false">
      <template #extra>
        <span class="cell-sub">共 {{ filtered.length }} 条</span>
      </template>

      <div class="toolbar">
        <div class="status-filter">
          <button
            v-for="s in statusChips"
            :key="s.value"
            type="button"
            class="chip"
            :class="{ active: statusFilter === s.value }"
            @click="statusFilter = s.value"
          >
            {{ s.label }}
            <span class="chip-count">{{ s.count }}</span>
          </button>
        </div>
        <ColumnSettings
          :columns="COLUMNS"
          :is-visible="isVisible"
          :toggle="toggleColumn"
          :reset="resetColumns"
        />
      </div>

      <PageState :loading="loading && !jobs.length" :empty="!filtered.length">
        <template #empty>
          <EmptyState
            title="暂无任务"
            desc="从发布中心提交内容后，任务会出现在这里"
            :icon="Tickets"
          >
            <template #action>
              <el-button type="primary" size="small" @click="goCreate">去发布</el-button>
            </template>
          </EmptyState>
        </template>

        <el-table :data="filtered" :row-class-name="rowClass">
          <el-table-column label="任务" min-width="150">
            <template #default="{ row }">
              <div class="job-cell">
                <span class="job-id mono">#{{ String(row.id).slice(0, 8) }}</span>
                <span class="cell-sub">{{ platformName(row.payload?.platform) }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column v-if="isVisible('account')" label="账号" width="130">
            <template #default="{ row }">
              <span class="platform-cell">{{ row.payload?.account || '-' }}</span>
            </template>
          </el-table-column>
          <el-table-column v-if="isVisible('action')" label="动作" width="118">
            <template #default="{ row }">
              <el-tag size="small" type="info">{{ actionLabel(row.payload?.action) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column v-if="isVisible('title')" label="标题" min-width="180" show-overflow-tooltip>
            <template #default="{ row }">
              <span class="title-cell">{{ row.payload?.title || '-' }}</span>
            </template>
          </el-table-column>
          <el-table-column v-if="isVisible('status')" label="状态" width="104">
            <template #default="{ row }">
              <span class="status-cell" :class="`is-${row.status}`">
                <i class="status-dot" />
                {{ statusLabel(row.status) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column v-if="isVisible('created')" label="创建时间" width="150">
            <template #default="{ row }">
              <span class="cell-sub">{{ shortTime(row.created_at) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="150" fixed="right">
            <template #default="{ row }">
              <div class="table-actions">
                <el-button link type="primary" size="small" @click="showDetail(row)">详情</el-button>
                <el-button
                  v-if="row.status === 'queued' || row.status === 'running'"
                  link
                  type="warning"
                  size="small"
                  :loading="actingId === row.id"
                  @click="cancelJob(row)"
                >
                  取消
                </el-button>
                <el-button
                  v-if="row.status === 'failed' || row.status === 'cancelled'"
                  link
                  type="primary"
                  size="small"
                  :loading="actingId === row.id"
                  @click="retryJob(row)"
                >
                  重试
                </el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </PageState>
    </SectionCard>

    <el-drawer v-model="drawer" title="任务详情" size="480px">
      <div v-if="detail" class="drawer-body">
        <div class="kv-grid">
          <div class="kv">
            <span class="kv-label">任务 ID</span>
            <span class="kv-value mono">{{ detail.id }}</span>
          </div>
          <div class="kv">
            <span class="kv-label">状态</span>
            <span class="kv-value">
              <span class="status-cell" :class="`is-${detail.status}`">
                <i class="status-dot" />{{ statusLabel(detail.status) }}
              </span>
            </span>
          </div>
          <div class="kv">
            <span class="kv-label">平台 / 账号</span>
            <span class="kv-value">
              {{ platformName(detail.payload?.platform) }} / {{ detail.payload?.account || '-' }}
            </span>
          </div>
          <div class="kv">
            <span class="kv-label">动作</span>
            <span class="kv-value">{{ actionLabel(detail.payload?.action) }}</span>
          </div>
          <div class="kv">
            <span class="kv-label">创建时间</span>
            <span class="kv-value">{{ fullTime(detail.created_at) }}</span>
          </div>
          <div class="kv">
            <span class="kv-label">更新时间</span>
            <span class="kv-value">{{ detail.updated_at ? fullTime(detail.updated_at) : '-' }}</span>
          </div>
        </div>

        <el-alert
          v-if="detail.error"
          :title="detail.error"
          type="error"
          show-icon
          :closable="false"
        />

        <div class="drawer-actions">
          <el-button size="small" @click="copyCli">
            <el-icon class="btn-icon"><CopyDocument /></el-icon>
            复制 CLI 命令
          </el-button>
          <el-button
            v-if="detail.status === 'queued' || detail.status === 'running'"
            size="small"
            type="warning"
            :loading="actingId === detail.id"
            @click="cancelJob(detail)"
          >
            取消任务
          </el-button>
          <el-button
            v-if="detail.status === 'failed' || detail.status === 'cancelled'"
            size="small"
            type="primary"
            :loading="actingId === detail.id"
            @click="retryJob(detail)"
          >
            重试
          </el-button>
        </div>

        <div class="code-block">
          <div class="code-head">CLI 对照命令</div>
          <pre class="detail mono">{{ detail.cli_hint || cliHint || '—' }}</pre>
        </div>
        <div class="code-block">
          <div class="code-head">原始数据</div>
          <pre class="detail mono">{{ detailText }}</pre>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { CopyDocument, Download, List, Refresh, Tickets } from '@element-plus/icons-vue'
import { jobsApi } from '@/api/jobs'
import { workerApi } from '@/api/worker'
import PageState from '@/components/PageState.vue'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import { channelName } from '@/config/channels'
import { exportCsv, stamp } from '@/utils/csv'
import ColumnSettings from '@/components/ColumnSettings.vue'
import { useColumns } from '@/composables/useColumns'

const COLUMNS = [
  { key: 'task', title: '任务', locked: true },
  { key: 'account', title: '账号' },
  { key: 'action', title: '动作' },
  { key: 'title', title: '标题' },
  { key: 'status', title: '状态' },
  { key: 'created', title: '创建时间' },
  { key: 'ops', title: '操作', locked: true }
]

const {
  isVisible,
  toggle: toggleColumn,
  reset: resetColumns
} = useColumns('columns:jobs', COLUMNS)

const props = defineProps({
  platform: { type: String, default: '' }
})

const pageTitle = computed(() => (props.platform ? '执行任务' : '全部执行任务'))
const pageDesc = computed(() => {
  if (executionMode.value === 'remote') {
    return props.platform
      ? `${channelName(props.platform)} 的执行任务；由本机 sau worker 执行`
      : '远程执行模式：网页只排队，本机 worker 取任务发布'
  }
  return props.platform
    ? `${channelName(props.platform)} 的执行任务；queued 重启后自动恢复`
    : '跨渠道任务总表，便于集中排障'
})

const workerBanner = computed(() => {
  const online = workersOnline.value
  const waiting = jobs.value.filter((j) => j.status === 'queued').length
  if (online > 0) {
    return `远程执行已开启：${online} 个执行节点在线${waiting ? `，${waiting} 条等待领取` : ''}`
  }
  return `远程执行已开启，但没有在线的执行节点。本机运行：sau worker --server <控制面地址> --token <口令>${
    waiting ? `（当前 ${waiting} 条排队）` : ''
  }`
})

const exportJobs = () => {
  exportCsv(
    `任务-${stamp()}.csv`,
    [
      { title: '任务ID', value: (r) => r.id },
      { title: '渠道', value: (r) => platformName(r.payload?.platform) },
      { title: '账号', value: (r) => r.payload?.account },
      { title: '动作', value: (r) => actionLabel(r.payload?.action) },
      { title: '标题', value: (r) => r.payload?.title },
      { title: '状态', value: (r) => statusLabel(r.status) },
      { title: '错误', value: (r) => r.error || '' },
      { title: '创建时间', value: (r) => r.created_at }
    ],
    filtered.value
  )
  ElMessage.success(`已导出 ${filtered.value.length} 条`)
}

const goCreate = () => {
  router.push(`/promotion/${props.platform || 'douyin'}/campaign/create`)
}

const route = useRoute()
const router = useRouter()
const jobs = ref([])
const loading = ref(false)
const statusFilter = ref('all')
const drawer = ref(false)
const detail = ref(null)
const detailText = ref('')
const cliHint = ref('')
const highlightId = ref('')
const actingId = ref('')
let timer = null

const executionMode = ref('local')
const workersOnline = ref(0)

const STATUS = {
  queued: { label: '排队中' },
  running: { label: '执行中' },
  success: { label: '成功' },
  failed: { label: '失败' },
  cancelled: { label: '已取消' }
}

const PLATFORMS = {
  douyin: '抖音',
  kuaishou: '快手',
  xiaohongshu: '小红书',
  tencent: '视频号',
  bilibili: 'B站',
  weibo: '微博',
  baijiahao: '百家号',
  alipay: '支付宝生活号',
  hupu: '虎扑'
}

const ACTIONS = {
  'upload-video': '视频发布',
  'upload-note': '图文发布',
  'upload': '发布'
}

const filtered = computed(() =>
  jobs.value.filter((j) => statusFilter.value === 'all' || j.status === statusFilter.value)
)

const statusChips = computed(() => {
  const count = (s) => jobs.value.filter((j) => j.status === s).length
  const remote = executionMode.value === 'remote'
  return [
    { value: 'all', label: '全部', count: jobs.value.length },
    { value: 'queued', label: remote ? '等待节点' : '排队中', count: count('queued') },
    { value: 'running', label: remote ? '节点执行' : '执行中', count: count('running') },
    { value: 'success', label: '成功', count: count('success') },
    { value: 'failed', label: '失败', count: count('failed') },
    { value: 'cancelled', label: '已取消', count: count('cancelled') }
  ]
})

const statusLabel = (s) => {
  if (s === 'queued' && executionMode.value === 'remote') return '等待执行节点'
  if (s === 'running' && executionMode.value === 'remote') return '节点执行中'
  return STATUS[s]?.label || s || '-'
}
const platformName = (id) => PLATFORMS[id] || id || '-'
const actionLabel = (a) => ACTIONS[a] || a || '-'

const pad2 = (n) => String(n).padStart(2, '0')

const shortTime = (t) => {
  if (!t) return '-'
  const d = new Date(t)
  if (Number.isNaN(d.getTime())) return String(t)
  return `${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`
}

const fullTime = (t) => {
  if (!t) return '-'
  const d = new Date(t)
  if (Number.isNaN(d.getTime())) return String(t)
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(
    d.getMinutes()
  )}:${pad2(d.getSeconds())}`
}

const rowClass = ({ row }) => (row.id === highlightId.value ? 'is-highlight' : '')

const load = async () => {
  loading.value = true
  try {
    const [res, workerRes] = await Promise.all([
      jobsApi.list(100, null, props.platform || undefined),
      workerApi.status().catch(() => null)
    ])
    jobs.value = res.data || []
    if (workerRes?.data) {
      executionMode.value = workerRes.data.execution_mode || 'local'
      workersOnline.value = Number(workerRes.data.workers_online || 0)
    }
    if (highlightId.value) {
      const found = jobs.value.find((j) => j.id === highlightId.value)
      if (found && drawer.value) await showDetail(found, false)
    }
  } finally {
    loading.value = false
  }
}

const showDetail = async (row, open = true) => {
  highlightId.value = row.id
  try {
    const res = await jobsApi.get(row.id)
    detail.value = res.data
    cliHint.value = res.data?.cli_hint || ''
    detailText.value = JSON.stringify(res.data, null, 2)
  } catch {
    detail.value = row
    detailText.value = JSON.stringify(row, null, 2)
  }
  if (open) drawer.value = true
}

const copyCli = async () => {
  const text = detail.value?.cli_hint || cliHint.value
  if (!text) {
    ElMessage.warning('暂无 CLI 命令')
    return
  }
  await navigator.clipboard.writeText(text)
  ElMessage.success('已复制')
}

const cancelJob = async (row) => {
  await ElMessageBox.confirm(`取消任务 ${row.id.slice(0, 8)}…？`, '确认', { type: 'warning' })
  actingId.value = row.id
  try {
    await jobsApi.cancel(row.id)
    ElMessage.success('已取消')
    await load()
    if (detail.value?.id === row.id) await showDetail({ id: row.id }, false)
  } finally {
    actingId.value = ''
  }
}

const retryJob = async (row) => {
  actingId.value = row.id
  try {
    const res = await jobsApi.retry(row.id)
    ElMessage.success('已重新入队')
    const newId = res.data?.id
    await load()
    if (newId) {
      highlightId.value = newId
      const found = jobs.value.find((j) => j.id === newId)
      if (found) await showDetail(found)
    }
  } finally {
    actingId.value = ''
  }
}

watch(
  () => route.query.id,
  async (id) => {
    if (!id) return
    highlightId.value = String(id)
    await load()
    const found = jobs.value.find((j) => j.id === highlightId.value)
    if (found) await showDetail(found)
  },
  { immediate: true }
)

watch(
  () => props.platform,
  () => load()
)

onMounted(() => {
  load()
  timer = setInterval(() => {
    if (document.hidden) return
    const busy = jobs.value.some((j) => j.status === 'queued' || j.status === 'running')
    if (busy || detail.value?.status === 'queued' || detail.value?.status === 'running') {
      load()
    }
  }, 4000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<style scoped>
.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}

.poll-hint {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--sau-text-muted);
  font-size: var(--sau-fs-sm);
}

.live-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--sau-success);
  box-shadow: 0 0 0 3px var(--sau-success-soft);
}

.job-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.worker-alert {
  margin-bottom: 10px;
}

.job-id {
  font-size: var(--sau-fs-sm);
  color: var(--sau-text);
  font-weight: 500;
}

.platform-cell,
.title-cell {
  color: var(--sau-text-secondary);
}

.status-cell {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: var(--sau-fs-sm);
  font-weight: 500;
  color: var(--sau-text-secondary);
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.status-cell.is-success {
  color: var(--sau-success);
}

.status-cell.is-failed {
  color: var(--sau-danger);
}

.status-cell.is-running {
  color: var(--sau-warning);
}

.status-cell.is-queued,
.status-cell.is-cancelled {
  color: var(--sau-text-muted);
}

:deep(.is-highlight) {
  --el-table-tr-bg-color: var(--sau-primary-soft);
}

/* 抽屉 */
.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.kv-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 16px;
  padding: 14px;
  border: 1px solid var(--sau-border);
  border-radius: var(--sau-radius-md);
  background: var(--sau-surface-sunken);
}

.kv {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.kv-label {
  font-size: var(--sau-fs-xs);
  color: var(--sau-text-muted);
}

.kv-value {
  font-size: var(--sau-fs-sm);
  color: var(--sau-text);
  word-break: break-all;
}

.drawer-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.code-block {
  border: 1px solid var(--sau-border);
  border-radius: var(--sau-radius-md);
  overflow: hidden;
}

.code-head {
  padding: 6px 12px;
  background: var(--sau-surface-sunken);
  border-bottom: 1px solid var(--sau-border-subtle);
  font-size: var(--sau-fs-xs);
  color: var(--sau-text-muted);
  letter-spacing: 0.02em;
}

.detail {
  margin: 0;
  padding: 12px 14px;
  white-space: pre-wrap;
  word-break: break-word;
  font-size: var(--sau-fs-sm);
  line-height: 1.6;
  background: #0c1a1c;
  color: #d7efec;
  max-height: 260px;
  overflow: auto;
}
</style>

<template>
  <div class="page">
    <div class="page-header">
      <div>
        <h1>任务队列</h1>
        <p class="desc">任务已持久化到 SQLite；queued 重启后会自动恢复，running 中断会标失败</p>
      </div>
      <div class="actions">
        <el-radio-group v-model="statusFilter" size="small">
          <el-radio-button label="all">全部</el-radio-button>
          <el-radio-button label="queued">queued</el-radio-button>
          <el-radio-button label="running">running</el-radio-button>
          <el-radio-button label="success">success</el-radio-button>
          <el-radio-button label="failed">failed</el-radio-button>
          <el-radio-button label="cancelled">cancelled</el-radio-button>
        </el-radio-group>
        <el-button @click="load" :loading="loading">刷新</el-button>
      </div>
    </div>

    <div class="panel">
      <PageState :loading="loading && !jobs.length" :empty="!filtered.length" empty-text="暂无任务">
        <el-table :data="filtered" highlight-current-row :row-class-name="rowClass">
          <el-table-column prop="id" label="任务 ID" width="120" show-overflow-tooltip />
          <el-table-column label="平台" width="100">
            <template #default="{ row }">{{ row.payload?.platform }}</template>
          </el-table-column>
          <el-table-column label="账号" width="120">
            <template #default="{ row }">{{ row.payload?.account }}</template>
          </el-table-column>
          <el-table-column label="动作" width="120">
            <template #default="{ row }">{{ row.payload?.action }}</template>
          </el-table-column>
          <el-table-column label="标题" min-width="160" show-overflow-tooltip>
            <template #default="{ row }">{{ row.payload?.title }}</template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag size="small" :type="statusType(row.status)">{{ row.status }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="创建时间" min-width="180" />
          <el-table-column label="操作" width="220" fixed="right">
            <template #default="{ row }">
              <el-button size="small" @click="showDetail(row)">详情</el-button>
              <el-button
                v-if="row.status === 'queued' || row.status === 'running'"
                size="small"
                type="warning"
                :loading="actingId === row.id"
                @click="cancelJob(row)"
              >取消</el-button>
              <el-button
                v-if="row.status === 'failed' || row.status === 'cancelled'"
                size="small"
                type="primary"
                :loading="actingId === row.id"
                @click="retryJob(row)"
              >重试</el-button>
            </template>
          </el-table-column>
        </el-table>
      </PageState>
    </div>

    <el-drawer v-model="drawer" title="任务详情" size="460px">
      <div v-if="detail" class="drawer-body">
        <el-timeline>
          <el-timeline-item timestamp="created" type="primary">
            {{ detail.created_at }}
          </el-timeline-item>
          <el-timeline-item
            v-if="detail.status !== 'queued'"
            :type="detail.status === 'failed' ? 'danger' : detail.status === 'cancelled' ? 'warning' : 'success'"
            :timestamp="detail.updated_at"
          >
            {{ detail.status }}
          </el-timeline-item>
        </el-timeline>

        <el-alert
          v-if="detail.error"
          :title="detail.error"
          type="error"
          show-icon
          :closable="false"
          class="mb"
        />

        <div class="mb drawer-actions">
          <el-button size="small" @click="copyCli">复制对照 CLI 命令</el-button>
          <el-button
            v-if="detail.status === 'queued' || detail.status === 'running'"
            size="small"
            type="warning"
            :loading="actingId === detail.id"
            @click="cancelJob(detail)"
          >取消任务</el-button>
          <el-button
            v-if="detail.status === 'failed' || detail.status === 'cancelled'"
            size="small"
            type="primary"
            :loading="actingId === detail.id"
            @click="retryJob(detail)"
          >重试</el-button>
        </div>
        <pre class="detail mono">{{ detail.cli_hint || cliHint }}</pre>
        <pre class="detail mono">{{ detailText }}</pre>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { jobsApi } from '@/api/jobs'
import PageState from '@/components/PageState.vue'

const route = useRoute()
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

const filtered = computed(() =>
  jobs.value.filter((j) => statusFilter.value === 'all' || j.status === statusFilter.value)
)

const statusType = (s) => ({ success: 'success', failed: 'danger', running: 'warning', queued: 'info', cancelled: 'info' }[s] || 'info')

const rowClass = ({ row }) => (row.id === highlightId.value ? 'is-highlight' : '')

const load = async () => {
  loading.value = true
  try {
    const res = await jobsApi.list(100)
    jobs.value = res.data || []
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
.actions { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.drawer-body { display: flex; flex-direction: column; gap: 12px; }
.drawer-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.mb { margin-bottom: 4px; }
.detail {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 12px;
  line-height: 1.5;
  background: #0b1220;
  color: #e2e8f0;
  padding: 14px;
  border-radius: 10px;
}
:deep(.is-highlight) {
  --el-table-tr-bg-color: rgba(13, 148, 136, 0.08);
}
</style>

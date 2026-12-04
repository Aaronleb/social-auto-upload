<template>
  <div class="page">
    <PageHeader :title="pageTitle" :desc="pageDesc">
      <template #sub>
        <PromotionTabs />
      </template>
      <template #actions>
        <span class="poll-hint"><i class="live-dot" />每 5 秒刷新进度</span>
        <el-button :loading="loading" @click="load">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button :disabled="!filtered.length" @click="exportList">
          <el-icon class="btn-icon"><Download /></el-icon>
          导出
        </el-button>
        <el-button type="primary" @click="goCreate">
          <el-icon class="btn-icon"><Plus /></el-icon>
          新建发布
        </el-button>
      </template>
    </PageHeader>

    <SectionCard title="发布批次" :icon="Files" :padded="false">
      <template #extra>
        <span class="cell-sub">共 {{ campaigns.length }} 个批次</span>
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
          </button>
        </div>
        <ColumnSettings
          :columns="COLUMNS"
          :is-visible="isVisible"
          :toggle="toggleColumn"
          :reset="resetColumns"
        />
      </div>

      <PageState :loading="loading && !campaigns.length" :empty="!filtered.length">
        <template #empty>
          <EmptyState
            title="还没有发布批次"
            desc="一次发布会在所选账号上生成一个批次，进度在这里汇总"
            :icon="Files"
          >
            <template #action>
              <el-button type="primary" size="small" @click="goCreate">新建发布</el-button>
            </template>
          </EmptyState>
        </template>

        <el-table :data="filtered" row-key="id">
          <el-table-column label="批次" min-width="240">
            <template #default="{ row }">
              <div class="plan-cell">
                <strong class="plan-title" :title="row.title">{{ row.title }}</strong>
                <span class="cell-sub mono">#{{ shortId(row.id) }} · {{ actionLabel(row.action) }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column v-if="isVisible('accounts')" label="账号" width="150">
            <template #default="{ row }">
              <el-tooltip
                v-if="row.accounts.length"
                :content="row.accounts.join('、')"
                placement="top"
              >
                <span class="accounts-cell">
                  {{ row.accounts.length }} 个账号
                </span>
              </el-tooltip>
              <span v-else class="cell-sub">-</span>
            </template>
          </el-table-column>
          <el-table-column v-if="isVisible('progress')" label="进度" min-width="180">
            <template #default="{ row }">
              <div class="progress-cell">
                <div class="progress-track">
                  <span
                    class="progress-fill"
                    :class="`is-${row.status}`"
                    :style="{ width: `${row.progress}%` }"
                  />
                </div>
                <span class="cell-sub">
                  成功 {{ row.counts.success }}/{{ row.counts.total }}
                  <template v-if="row.counts.failed"> · 失败 {{ row.counts.failed }}</template>
                  <template v-if="row.counts.running"> · 进行 {{ row.counts.running }}</template>
                </span>
              </div>
            </template>
          </el-table-column>
          <el-table-column v-if="isVisible('status')" label="状态" width="110">
            <template #default="{ row }">
              <el-tag size="small" :type="campaignStatus(row.status).type">
                {{ campaignStatus(row.status).label }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column v-if="isVisible('created')" label="创建时间" width="130">
            <template #default="{ row }">
              <span class="cell-sub">{{ shortTime(row.created_at) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="180" fixed="right">
            <template #default="{ row }">
              <div class="table-actions">
                <el-button link type="primary" size="small" @click="goDetail(row)">详情</el-button>
                <el-button
                  v-if="isActive(row.status)"
                  link
                  type="warning"
                  size="small"
                  :loading="actingId === row.id"
                  @click="cancel(row)"
                >
                  取消
                </el-button>
                <el-button
                  v-if="row.status === 'failed' || row.status === 'partial'"
                  link
                  type="primary"
                  size="small"
                  :loading="actingId === row.id"
                  @click="retry(row)"
                >
                  重试
                </el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </PageState>
    </SectionCard>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Download, Files, Plus, Refresh } from '@element-plus/icons-vue'
import { campaignsApi } from '@/api/campaigns'
import { channelName, isSummary } from '@/config/channels'
import { actionLabel, campaignStatus, fullTime, shortId, shortTime } from '@/config/status'
import { exportCsv, stamp } from '@/utils/csv'
import PageHeader from '@/components/PageHeader.vue'
import PromotionTabs from '@/components/PromotionTabs.vue'
import SectionCard from '@/components/SectionCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import PageState from '@/components/PageState.vue'
import ColumnSettings from '@/components/ColumnSettings.vue'
import { useColumns } from '@/composables/useColumns'

const COLUMNS = [
  { key: 'plan', title: '批次', locked: true },
  { key: 'accounts', title: '账号' },
  { key: 'progress', title: '进度' },
  { key: 'status', title: '状态' },
  { key: 'created', title: '创建时间' },
  { key: 'ops', title: '操作', locked: true }
]


const route = useRoute()
const router = useRouter()
const campaigns = ref([])
const loading = ref(false)
const statusFilter = ref('all')
const actingId = ref('')
let timer = null

const {
  isVisible,
  toggle: toggleColumn,
  reset: resetColumns
} = useColumns('columns:promotion-campaign', COLUMNS)

const platform = computed(() => (isSummary(route.params.channel) ? '' : String(route.params.channel)))
const pageTitle = computed(() => (platform.value ? '发布批次' : '全部发布批次'))
const pageDesc = computed(() =>
  platform.value
    ? `${channelName(platform.value)} 的发布批次；一个批次可覆盖多个账号`
    : '跨渠道发布批次总览，便于统一跟进进度'
)

const statusChips = [
  { value: 'all', label: '全部' },
  { value: 'running', label: '进行中' },
  { value: 'success', label: '已完成' },
  { value: 'partial', label: '部分失败' },
  { value: 'failed', label: '失败' }
]

const filtered = computed(() =>
  campaigns.value.filter((c) => statusFilter.value === 'all' || c.status === statusFilter.value)
)

const isActive = (s) => s === 'queued' || s === 'running'

const load = async () => {
  loading.value = true
  try {
    const res = await campaignsApi.list({ platform: platform.value || undefined, limit: 100 })
    campaigns.value = res.data || []
  } finally {
    loading.value = false
  }
}

const exportList = () => {
  exportCsv(
    `发布批次-${stamp()}.csv`,
    [
      { title: '批次', value: (r) => r.title },
      { title: '批次ID', value: (r) => r.id },
      { title: '渠道', value: (r) => channelName(r.platform) },
      { title: '类型', value: (r) => actionLabel(r.action) },
      { title: '账号数', value: (r) => r.accounts.length },
      { title: '账号', value: (r) => r.accounts.join('、') },
      { title: '成功', value: (r) => r.counts.success },
      { title: '失败', value: (r) => r.counts.failed },
      { title: '状态', value: (r) => campaignStatus(r.status).label },
      { title: '创建时间', value: (r) => fullTime(r.created_at) }
    ],
    filtered.value
  )
  ElMessage.success(`已导出 ${filtered.value.length} 条`)
}

const goCreate = () => router.push(`/promotion/${route.params.channel}/campaign/create`)
const goDetail = (row) => router.push(`/promotion/${route.params.channel}/campaign/${row.id}`)

const cancel = async (row) => {
  await ElMessageBox.confirm(`取消批次「${row.title}」中未完成的任务？`, '确认', { type: 'warning' })
  actingId.value = row.id
  try {
    await campaignsApi.cancel(row.id)
    ElMessage.success('已取消')
    await load()
  } finally {
    actingId.value = ''
  }
}

const retry = async (row) => {
  actingId.value = row.id
  try {
    await campaignsApi.retry(row.id)
    ElMessage.success('已重新入队')
    await load()
  } finally {
    actingId.value = ''
  }
}

watch(platform, load)
onMounted(() => {
  load()
  timer = setInterval(() => {
    if (document.hidden) return
    load()
  }, 5000)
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

.plan-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.plan-title {
  font-weight: 500;
  color: var(--sau-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.accounts-cell {
  display: inline-block;
  padding: 1px 8px;
  border-radius: var(--sau-radius-pill);
  background: var(--sau-surface-sunken);
  color: var(--sau-text-secondary);
  font-size: var(--sau-fs-sm);
}

.progress-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.progress-track {
  height: 5px;
  border-radius: var(--sau-radius-pill);
  background: var(--sau-border-subtle);
  overflow: hidden;
}

.progress-fill {
  display: block;
  height: 100%;
  border-radius: var(--sau-radius-pill);
  background: var(--sau-primary);
  transition: width 0.3s ease;
}

.progress-fill.is-failed,
.progress-fill.is-partial {
  background: var(--sau-warning);
}

.progress-fill.is-success {
  background: var(--sau-success);
}
</style>

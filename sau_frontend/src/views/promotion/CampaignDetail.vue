<template>
  <div class="page">
    <PageHeader :title="campaign.title || '推广计划'" :desc="pageDesc">
      <template #badge>
        <el-tag v-if="campaign.id" size="small" :type="campaignStatus(campaign.status).type">
          {{ campaignStatus(campaign.status).label }}
        </el-tag>
      </template>
      <template #actions>
        <el-button :disabled="!(campaign.jobs || []).length" @click="exportDetail">
          <el-icon class="btn-icon"><Download /></el-icon>
          导出明细
        </el-button>
        <el-button @click="goBack">
          <el-icon class="btn-icon"><ArrowLeft /></el-icon>
          返回列表
        </el-button>
        <el-button
          v-if="isActive"
          type="warning"
          plain
          :loading="acting"
          @click="cancelCampaign"
        >
          取消计划
        </el-button>
        <el-button
          v-if="campaign.status === 'failed' || campaign.status === 'partial'"
          type="primary"
          :loading="acting"
          @click="retryCampaign"
        >
          重试失败项
        </el-button>
      </template>
    </PageHeader>

    <PageState :loading="loading && !campaign.id" :empty="false" :error="error">
      <template v-if="campaign.id">
        <div class="stat-grid">
          <StatCard label="账号" :value="campaign.counts.total" :icon="User" tone="primary" />
          <StatCard
            label="成功"
            :value="campaign.counts.success"
            :icon="CircleCheck"
            tone="success"
          />
          <StatCard label="失败" :value="campaign.counts.failed" :icon="CircleClose" tone="danger" />
          <StatCard
            label="进行中"
            :value="campaign.counts.running + campaign.counts.queued"
            :icon="Loading"
            tone="warning"
          />
        </div>

        <SectionCard title="执行明细" :icon="List" :padded="false">
          <template #extra>
            <span class="cell-sub">进度 {{ campaign.progress }}%</span>
          </template>

          <el-table :data="campaign.jobs || []">
            <el-table-column label="账号" min-width="150">
              <template #default="{ row }">
                <span class="account-cell">{{ row.payload?.account || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="110">
              <template #default="{ row }">
                <el-tag size="small" :type="jobStatus(row.status).type">
                  {{ jobStatus(row.status).label }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="说明" min-width="240" show-overflow-tooltip>
              <template #default="{ row }">
                <span :class="{ 'is-error': !!row.error }" class="cell-sub">
                  {{ row.error || row.result?.message || '-' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="更新时间" width="140">
              <template #default="{ row }">
                <span class="cell-sub">{{ shortTime(row.updated_at) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="170" fixed="right">
              <template #default="{ row }">
                <div class="table-actions">
                  <el-button link type="primary" size="small" @click="goJob(row)">任务详情</el-button>
                  <el-button
                    v-if="row.status === 'failed' || row.status === 'cancelled'"
                    link
                    type="primary"
                    size="small"
                    @click="retryJob(row)"
                  >
                    重试
                  </el-button>
                </div>
              </template>
            </el-table-column>
          </el-table>
        </SectionCard>

        <SectionCard title="内容" :icon="Document">
          <dl class="kv-list">
            <div class="kv-item">
              <dt>渠道</dt>
              <dd>{{ channelName(campaign.platform) }}</dd>
            </div>
            <div class="kv-item">
              <dt>类型</dt>
              <dd>{{ actionLabel(campaign.action) }}</dd>
            </div>
            <div class="kv-item">
              <dt>计划 ID</dt>
              <dd><code class="mono">{{ campaign.id }}</code></dd>
            </div>
            <div class="kv-item">
              <dt>创建时间</dt>
              <dd>{{ fullTime(campaign.created_at) }}</dd>
            </div>
            <div class="kv-item">
              <dt>账号</dt>
              <dd>{{ (campaign.accounts || []).join('、') }}</dd>
            </div>
            <div class="kv-item">
              <dt>简介</dt>
              <dd>{{ campaign.description || '-' }}</dd>
            </div>
            <div v-if="campaign.payload?.schedule" class="kv-item">
              <dt>定时</dt>
              <dd>{{ campaign.payload.schedule }}</dd>
            </div>
            <div v-if="(campaign.payload?.tags || []).length" class="kv-item">
              <dt>标签</dt>
              <dd>{{ campaign.payload.tags.join('、') }}</dd>
            </div>
          </dl>
        </SectionCard>
      </template>
    </PageState>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowLeft,
  CircleCheck,
  CircleClose,
  Document,
  Download,
  List,
  Loading,
  User
} from '@element-plus/icons-vue'
import { campaignsApi } from '@/api/campaigns'
import { jobsApi } from '@/api/jobs'
import { channelName } from '@/config/channels'
import { actionLabel, campaignStatus, fullTime, jobStatus, shortTime } from '@/config/status'
import { exportCsv, stamp } from '@/utils/csv'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'
import StatCard from '@/components/StatCard.vue'
import PageState from '@/components/PageState.vue'

const route = useRoute()
const router = useRouter()
const campaign = ref({})
const loading = ref(false)
const acting = ref(false)
const error = ref('')
let timer = null

const isActive = computed(() => ['queued', 'running'].includes(campaign.value.status))

const pageDesc = computed(() => {
  if (!campaign.value.id) return '加载中…'
  const c = campaign.value
  return `${channelName(c.platform)} · ${actionLabel(c.action)} · ${
    (c.accounts || []).length
  } 个账号 · 创建于 ${fullTime(c.created_at)}`
})

const load = async () => {
  loading.value = true
  error.value = ''
  try {
    const res = await campaignsApi.get(route.params.id)
    campaign.value = res.data || {}
  } catch (e) {
    error.value = e?.response?.data?.detail || '计划不存在或已删除'
  } finally {
    loading.value = false
  }
}

const exportDetail = () => {
  const jobs = campaign.value.jobs || []
  exportCsv(
    `${campaign.value.title || '推广计划'}-明细-${stamp()}.csv`,
    [
      { title: '账号', value: (r) => r.payload?.account },
      { title: '状态', value: (r) => jobStatus(r.status).label },
      { title: '说明', value: (r) => r.error || r.result?.message || '' },
      { title: '任务ID', value: (r) => r.id },
      { title: '更新时间', value: (r) => fullTime(r.updated_at) }
    ],
    jobs
  )
  ElMessage.success(`已导出 ${jobs.length} 条`)
}

const goBack = () => router.push(`/promotion/${route.params.channel}/campaign`)
const goJob = (row) => router.push({ path: '/management/jobs', query: { id: row.id } })

const cancelCampaign = async () => {
  await ElMessageBox.confirm('取消该计划中未完成的任务？', '确认', { type: 'warning' })
  acting.value = true
  try {
    await campaignsApi.cancel(campaign.value.id)
    ElMessage.success('已取消')
    await load()
  } finally {
    acting.value = false
  }
}

const retryCampaign = async () => {
  acting.value = true
  try {
    await campaignsApi.retry(campaign.value.id)
    ElMessage.success('已重新入队')
    await load()
  } finally {
    acting.value = false
  }
}

const retryJob = async (row) => {
  await jobsApi.retry(row.id)
  ElMessage.success('已重新入队')
  await load()
}

onMounted(() => {
  load()
  timer = setInterval(() => {
    if (document.hidden) return
    if (isActive.value || loading.value) load()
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

.account-cell {
  font-weight: 500;
  color: var(--sau-text);
}

.cell-sub.is-error {
  color: var(--sau-danger);
}

.table-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.kv-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 24px;
  margin: 0;
}

@media (max-width: 900px) {
  .kv-list {
    grid-template-columns: minmax(0, 1fr);
  }
}

.kv-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--sau-border-subtle);
}

.kv-item dt {
  font-size: var(--sau-fs-xs);
  color: var(--sau-text-muted);
}

.kv-item dd {
  margin: 0;
  font-size: var(--sau-fs-body);
  color: var(--sau-text-secondary);
  word-break: break-all;
}
</style>

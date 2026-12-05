<template>
  <div class="page">
    <PageHeader title="工作台" desc="账号健康度、素材存量与最近执行一览">
      <template #actions>
        <el-button :loading="loading" @click="refresh(false)">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button :loading="validating" @click="refresh(true)">校验账号</el-button>
        <el-button type="primary" @click="$router.push('/promotion/summary/campaign/create')">
          <el-icon class="btn-icon"><Plus /></el-icon>
          新建发布
        </el-button>
      </template>
    </PageHeader>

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
      <StatCard label="执行任务" :value="jobs.length" :icon="Tickets" tone="warning">
        <template #hint>
          成功 {{ successCount }} · 失败 {{ failedCount }} · 进行中 {{ activeCount }}
        </template>
      </StatCard>
      <StatCard label="已接入平台" :value="platforms.length" :icon="Connection" tone="success">
        <template #hint>支持 Web 扫码发布</template>
      </StatCard>
    </div>

    <div class="grid-2">
      <SectionCard title="平台账号健康度" :icon="DataLine">
        <template #extra>
          <el-button link type="primary" @click="$router.push('/management/accounts')">
            管理账号
          </el-button>
        </template>

        <ul v-if="platformHealth.length" class="health-list">
          <li class="health-head">
            <span>平台</span>
            <span>账号</span>
            <span>状态</span>
            <span />
          </li>
          <li v-for="p in platformHealth" :key="p.id" class="health-row">
            <div class="health-name">
              <span class="platform-dot" :class="{ on: p.valid > 0 }" />
              <strong>{{ p.name }}</strong>
            </div>
            <span class="health-count">{{ p.total }} 个</span>
            <span class="health-tag">
              <el-tag v-if="p.valid" size="small" type="success">有效 {{ p.valid }}</el-tag>
              <el-tag v-else-if="p.bad" size="small" type="danger">异常 {{ p.bad }}</el-tag>
              <el-tag v-else-if="p.total" size="small" type="warning">待校验</el-tag>
              <el-tag v-else size="small" type="info">未配置</el-tag>
            </span>
            <el-button
              v-if="!p.total"
              link
              type="primary"
              class="row-link"
              @click="$router.push('/management/accounts')"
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
          </li>
        </ul>
        <EmptyState v-else title="暂无平台信息" desc="接口未返回平台列表，请检查服务状态" />
      </SectionCard>

      <SectionCard title="最近任务" :icon="List" :padded="false">
        <template #extra>
          <el-button link type="primary" @click="$router.push('/management/jobs')">全部任务</el-button>
        </template>
        <el-table v-if="jobs.length" :data="jobs.slice(0, 8)" size="small">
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
            <el-button
              type="primary"
              size="small"
              @click="$router.push('/promotion/summary/campaign/create')"
            >
              去发布
            </el-button>
          </template>
        </EmptyState>
      </SectionCard>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import {
  Connection,
  DataLine,
  List,
  Picture,
  Plus,
  Refresh,
  Tickets,
  User
} from '@element-plus/icons-vue'
import { accountApi } from '@/api/account'
import { materialApi } from '@/api/material'
import { jobsApi } from '@/api/jobs'
import PageHeader from '@/components/PageHeader.vue'
import StatCard from '@/components/StatCard.vue'
import SectionCard from '@/components/SectionCard.vue'
import EmptyState from '@/components/EmptyState.vue'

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
      unknown: list.filter((a) => !a.status || a.status === 'unknown').length
    }
  })
)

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
      jobsApi.list(30)
    ])
    platforms.value = p.data || []
    accounts.value = a.data || []
    materials.value = m.data || []
    jobs.value = j.data || []
  } finally {
    loading.value = false
    validating.value = false
  }
}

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

@media (max-width: 1180px) {
  .grid-2 {
    grid-template-columns: minmax(0, 1fr);
  }
}

.health-list {
  display: flex;
  flex-direction: column;
}

.health-head,
.health-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 64px 96px 58px;
  align-items: center;
  gap: 12px;
}

.health-head {
  padding: 0 0 6px;
  border-bottom: 1px solid var(--sau-border);
  font-size: var(--sau-fs-xs);
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--sau-text-muted);

  span:last-child {
    text-align: right;
  }
}

.health-row {
  padding: 7px 0;
  border-bottom: 1px solid var(--sau-border-subtle);

  &:last-child {
    border-bottom: 0;
    padding-bottom: 2px;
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
    overflow: hidden;
    text-overflow: ellipsis;
  }
}

.health-count {
  font-family: var(--sau-font-mono);
  font-size: var(--sau-fs-xs);
  color: var(--sau-text-muted);
  font-variant-numeric: tabular-nums;
}

.health-tag {
  display: flex;
  align-items: center;
}

.row-link {
  justify-content: flex-end;
  font-size: var(--sau-fs-sm);
}

.platform-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--sau-border-strong);
  flex-shrink: 0;

  &.on {
    background: var(--sau-success);
    box-shadow: 0 0 0 3px var(--sau-success-soft);
  }
}

.platform-cell {
  font-weight: 500;
  color: var(--sau-text-secondary);
}
</style>

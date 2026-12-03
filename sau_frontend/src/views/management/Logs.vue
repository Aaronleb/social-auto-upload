<template>
  <div class="page">
    <PageHeader title="操作日志" desc="写操作审计：发布、取消、重试、账号与素材变更都会留痕">
      <template #actions>
        <el-button :loading="loading" @click="load">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
      </template>
    </PageHeader>

    <SectionCard title="审计记录" :icon="Document" :padded="false">
      <template #extra>
        <span class="cell-sub">共 {{ total }} 条</span>
      </template>

      <div class="toolbar">
        <div class="filters">
          <el-select v-model="actionFilter" clearable placeholder="全部动作" class="w-200" @change="load">
            <el-option v-for="a in actionOptions" :key="a" :label="a" :value="a" />
          </el-select>
          <el-select v-model="resultFilter" clearable placeholder="全部结果" class="w-140" @change="load">
            <el-option label="成功" :value="true" />
            <el-option label="失败" :value="false" />
          </el-select>
        </div>
      </div>

      <PageState :loading="loading && !logs.length" :empty="!logs.length">
        <template #empty>
          <EmptyState
            title="还没有操作记录"
            desc="发布任务、取消计划、登录账号等写操作会自动记录在这里"
            :icon="Document"
          />
        </template>

        <el-table :data="logs">
          <el-table-column label="时间" width="150">
            <template #default="{ row }">
              <span class="cell-sub">{{ fullTime(row.ts) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="动作" min-width="160">
            <template #default="{ row }">
              <span class="action-cell">{{ row.action }}</span>
            </template>
          </el-table-column>
          <el-table-column label="对象" min-width="220" show-overflow-tooltip>
            <template #default="{ row }">
              <code class="mono path">{{ row.method }} {{ row.path }}</code>
            </template>
          </el-table-column>
          <el-table-column label="结果" width="110">
            <template #default="{ row }">
              <el-tag size="small" :type="row.ok ? 'success' : 'danger'">
                {{ row.ok ? '成功' : `失败 ${row.status_code}` }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="耗时" width="90" align="right">
            <template #default="{ row }">
              <span class="cell-sub">{{ row.duration_ms }} ms</span>
            </template>
          </el-table-column>
        </el-table>
      </PageState>
    </SectionCard>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { Document, Refresh } from '@element-plus/icons-vue'
import { logsApi } from '@/api/logs'
import { fullTime } from '@/config/status'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import PageState from '@/components/PageState.vue'

const logs = ref([])
const total = ref(0)
const loading = ref(false)
const actionFilter = ref('')
const resultFilter = ref('')

const ACTION_OPTIONS = [
  '新建推广计划',
  '取消推广计划',
  '重试推广计划',
  '新建任务',
  '取消任务',
  '重试任务',
  '新建账号',
  '删除账号',
  '账号校验',
  '新建素材',
  '删除素材'
]

const actionOptions = computed(() => ACTION_OPTIONS)

const load = async () => {
  loading.value = true
  try {
    const res = await logsApi.list({
      limit: 200,
      action: actionFilter.value || undefined,
      ok: resultFilter.value === '' ? undefined : resultFilter.value
    })
    logs.value = res.data?.items || []
    total.value = res.data?.total || 0
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}

.toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 18px;
  border-bottom: 1px solid var(--sau-border-subtle);
}

.filters {
  display: flex;
  align-items: center;
  gap: 8px;
}

.w-200 {
  width: 200px;
}

.w-140 {
  width: 140px;
}

.action-cell {
  font-weight: 500;
  color: var(--sau-text);
}

.path {
  font-size: var(--sau-fs-sm);
  color: var(--sau-text-secondary);
}
</style>

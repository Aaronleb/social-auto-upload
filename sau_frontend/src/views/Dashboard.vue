<template>
  <div class="page">
    <div class="page-header">
      <div>
        <h1>工作台</h1>
        <p class="desc">账号健康度、素材与发布任务一览</p>
      </div>
      <div class="actions">
        <el-button @click="refresh" :loading="loading">刷新</el-button>
        <el-button type="primary" @click="$router.push('/publish')">新建发布</el-button>
      </div>
    </div>

    <div class="stat-grid">
      <div class="stat-card">
        <div class="label">账号</div>
        <div class="value">{{ accounts.length }}</div>
        <div class="hint">有效 {{ validCount }} · 异常 {{ invalidCount }}</div>
      </div>
      <div class="stat-card">
        <div class="label">素材</div>
        <div class="value">{{ materials.length }}</div>
        <div class="hint">视频 {{ videoCount }} · 图片 {{ imageCount }}</div>
      </div>
      <div class="stat-card">
        <div class="label">任务</div>
        <div class="value">{{ jobs.length }}</div>
        <div class="hint">成功 {{ successCount }} · 失败 {{ failedCount }} · 进行中 {{ activeCount }}</div>
      </div>
      <div class="stat-card">
        <div class="label">平台</div>
        <div class="value">{{ platforms.length }}</div>
        <div class="hint">已接入 Web 发布</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="panel">
        <div class="panel-head"><h3>平台账号健康度</h3></div>
        <div class="panel-body">
          <div v-for="p in platformHealth" :key="p.id" class="health-row">
            <div>
              <strong>{{ p.name }}</strong>
              <span class="muted">{{ p.total }} 个账号</span>
              <el-button
                v-if="!p.total"
                link
                type="primary"
                size="small"
                @click="$router.push('/accounts')"
              >去登录</el-button>
            </div>
            <div class="tags">
              <el-tag size="small" type="success" effect="plain">有效 {{ p.valid }}</el-tag>
              <el-tag size="small" type="danger" effect="plain">异常 {{ p.bad }}</el-tag>
              <el-tag size="small" effect="plain">未知 {{ p.unknown }}</el-tag>
              <el-button
                v-if="p.total"
                link
                size="small"
                @click="$router.push({ path: '/publish', query: { platform: p.id } })"
              >去发布</el-button>
            </div>
          </div>
          <el-empty v-if="!platformHealth.length" description="暂无平台" :image-size="64" />
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h3>快捷入口</h3>
        </div>
        <div class="panel-body shortcuts">
          <el-button @click="$router.push('/accounts')">扫码登录账号</el-button>
          <el-button @click="$router.push('/materials')">上传素材</el-button>
          <el-button type="primary" @click="$router.push('/publish')">发布内容</el-button>
          <el-button @click="$router.push('/inbox')">互动中心</el-button>
          <el-button @click="$router.push('/jobs')">查看任务</el-button>
          <el-button @click="$router.push('/settings')">设置</el-button>
        </div>
        <div class="panel-head"><h3>最近任务</h3></div>
        <div class="panel-body">
          <el-table :data="jobs.slice(0, 6)" size="small" empty-text="暂无任务">
            <el-table-column label="平台" width="100">
              <template #default="{ row }">{{ row.payload?.platform }}</template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="statusType(row.status)">{{ row.status }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="信息" min-width="160" show-overflow-tooltip>
              <template #default="{ row }">{{ row.error || row.payload?.title || '-' }}</template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { accountApi } from '@/api/account'
import { materialApi } from '@/api/material'
import { jobsApi } from '@/api/jobs'

const loading = ref(false)
const accounts = ref([])
const materials = ref([])
const jobs = ref([])
const platforms = ref([])

const videoCount = computed(() => materials.value.filter((m) => m.kind === 'video').length)
const imageCount = computed(() => materials.value.filter((m) => m.kind === 'image').length)
const successCount = computed(() => jobs.value.filter((j) => j.status === 'success').length)
const failedCount = computed(() => jobs.value.filter((j) => j.status === 'failed').length)
const activeCount = computed(() => jobs.value.filter((j) => j.status === 'queued' || j.status === 'running').length)
const validCount = computed(() => accounts.value.filter((a) => a.status === 'valid').length)
const invalidCount = computed(() => accounts.value.filter((a) => a.status === 'invalid' || a.status === 'missing').length)

const platformHealth = computed(() =>
  platforms.value.map((p) => {
    const list = accounts.value.filter((a) => a.platform === p.id)
    return {
      id: p.id,
      name: p.name,
      total: list.length,
      valid: list.filter((a) => a.status === 'valid').length,
      bad: list.filter((a) => a.status === 'invalid' || a.status === 'missing').length,
      unknown: list.filter((a) => !a.status || a.status === 'unknown').length
    }
  })
)

const statusType = (s) => ({ success: 'success', failed: 'danger', running: 'warning', queued: 'info' }[s] || 'info')

const refresh = async () => {
  loading.value = true
  try {
    const [p, a, m, j] = await Promise.all([
      accountApi.getPlatforms(),
      accountApi.getAccounts(true),
      materialApi.getAllMaterials(),
      jobsApi.list(30)
    ])
    platforms.value = p.data || []
    accounts.value = a.data || []
    materials.value = m.data || []
    jobs.value = j.data || []
  } finally {
    loading.value = false
  }
}

onMounted(refresh)
</script>

<style scoped>
.actions { display: flex; gap: 8px; }
.grid-2 {
  display: grid;
  grid-template-columns: 1fr 1.2fr;
  gap: 14px;
}
@media (max-width: 1100px) {
  .grid-2 { grid-template-columns: 1fr; }
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 18px 0;
  h3 { margin: 0; font-size: 15px; }
}
.shortcuts {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  padding-bottom: 8px;
}
.health-row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid #f1f5f9;
}
.health-row:last-child { border-bottom: 0; }
.muted { margin-left: 8px; color: #64748b; font-size: 12px; }
.tags { display: flex; gap: 6px; flex-wrap: wrap; }
</style>

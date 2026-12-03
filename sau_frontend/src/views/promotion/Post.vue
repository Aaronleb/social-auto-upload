<template>
  <div class="page">
    <PageHeader :title="pageTitle" desc="已成功发布的内容；点击可跳转任务详情">
      <template #actions>
        <el-button :loading="loading" @click="load">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
      </template>
    </PageHeader>

    <SectionCard title="作品" :icon="Picture" :padded="false">
      <template #extra>
        <span class="cell-sub">共 {{ posts.length }} 条</span>
      </template>

      <PageState :loading="loading && !posts.length" :empty="!posts.length">
        <template #empty>
          <EmptyState
            title="还没有已发布的作品"
            desc="发布任务成功执行后，会在这里沉淀成作品记录"
            :icon="Picture"
          >
            <template #action>
              <el-button type="primary" size="small" @click="goCreate">去发布</el-button>
            </template>
          </EmptyState>
        </template>

        <el-table :data="posts">
          <el-table-column label="标题" min-width="220" show-overflow-tooltip>
            <template #default="{ row }">
              <span class="post-title">{{ row.payload?.title || '-' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="账号" width="150">
            <template #default="{ row }">
              <span class="cell-sub">{{ row.payload?.account || '-' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="110">
            <template #default="{ row }">
              <el-tag size="small" effect="plain" type="info">{{ actionLabel(row.payload?.action) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="发布时间" width="150">
            <template #default="{ row }">
              <span class="cell-sub">{{ shortTime(row.updated_at || row.created_at) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="链接" width="110">
            <template #default="{ row }">
              <el-link
                v-if="postLink(row)"
                type="primary"
                :href="postLink(row)"
                target="_blank"
                underline="never"
              >
                查看
              </el-link>
              <span v-else class="cell-sub">-</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="110" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="goDetail(row)">任务详情</el-button>
            </template>
          </el-table-column>
        </el-table>
      </PageState>
    </SectionCard>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Picture, Refresh } from '@element-plus/icons-vue'
import { jobsApi } from '@/api/jobs'
import { channelName, isSummary } from '@/config/channels'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import PageState from '@/components/PageState.vue'

const route = useRoute()
const router = useRouter()
const jobs = ref([])
const loading = ref(false)

const platform = computed(() => (isSummary(route.params.channel) ? '' : String(route.params.channel)))
const pageTitle = computed(() => (platform.value ? '作品' : '全部作品'))
const posts = computed(() => jobs.value.filter((j) => j.status === 'success'))

const ACTIONS = { 'upload-video': '视频发布', 'upload-note': '图文发布' }
const actionLabel = (a) => ACTIONS[a] || a || '-'

const postLink = (row) => row.result?.url || row.result?.link || row.result?.post_url || ''

const shortTime = (t) => {
  if (!t) return '-'
  const d = new Date(t)
  if (Number.isNaN(d.getTime())) return String(t)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

const load = async () => {
  loading.value = true
  try {
    const res = await jobsApi.list(200, null, platform.value || undefined)
    jobs.value = res.data || []
  } finally {
    loading.value = false
  }
}

const goCreate = () => router.push(`/promotion/${route.params.channel}/campaign/create`)
const goDetail = (row) =>
  router.push({ path: `/management/jobs`, query: { id: row.id } })

watch(platform, load)
onMounted(load)
</script>

<style scoped>
.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}

.post-title {
  font-weight: 500;
  color: var(--sau-text);
}
</style>

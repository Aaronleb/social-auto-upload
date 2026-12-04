<template>
  <div class="page">
    <PageHeader title="作品" desc="已发布的帖子会汇总在这里，附互动数据快照">
      <template #sub>
        <PromotionTabs />
      </template>
      <template #actions>
        <el-button :loading="loading" @click="load">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
      </template>
    </PageHeader>

    <SectionCard title="帖子" :padded="false">
      <template #extra>
        <span class="cell-sub">{{ rows.length }} 条</span>
      </template>

      <PageState :loading="loading && !rows.length" :empty="!rows.length">
        <template #empty>
          <EmptyState title="还没有已发布的帖子" desc="发布成功后，标题会出现在这里" :icon="Picture">
            <template #action>
              <el-button type="primary" size="small" @click="goCreate">去发布</el-button>
            </template>
          </EmptyState>
        </template>

        <el-table :data="rows">
          <el-table-column v-if="!platform" label="平台" width="110">
            <template #default="{ row }">{{ row.platform ? channelName(row.platform) : '—' }}</template>
          </el-table-column>
          <el-table-column label="标题" min-width="280" show-overflow-tooltip>
            <template #default="{ row }">
              <span class="post-title">{{ row.title }}</span>
            </template>
          </el-table-column>
          <el-table-column label="点赞" width="100" align="right">
            <template #default="{ row }">{{ formatCount(row.likes) }}</template>
          </el-table-column>
          <el-table-column label="评论" width="100" align="right">
            <template #default="{ row }">{{ formatCount(row.comments) }}</template>
          </el-table-column>
          <el-table-column label="转发" width="100" align="right">
            <template #default="{ row }">{{ formatCount(row.shares) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="120" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openComments(row)">查看评论</el-button>
            </template>
          </el-table-column>
        </el-table>
      </PageState>
    </SectionCard>

    <el-drawer v-model="drawerOpen" :title="active?.title || '评论'" size="420px">
      <p v-if="active" class="drawer-meta">{{ formatCount(active.comments) }} 条评论</p>
      <EmptyState
        v-if="active && !active.commentList.length"
        title="还没有这条帖子的评论"
        desc="到互动中心同步评论后，可以在这里查看"
        :icon="ChatDotRound"
      >
        <template #action>
          <el-button size="small" @click="goInbox">打开互动中心</el-button>
        </template>
      </EmptyState>
      <ul v-else class="comment-list">
        <li v-for="item in active?.commentList || []" :key="item.id || item.content">
          <strong>{{ item.author || '用户' }}</strong>
          <p>{{ item.content || '（无文字）' }}</p>
        </li>
      </ul>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ChatDotRound, Picture, Refresh } from '@element-plus/icons-vue'
import { captureApi } from '@/api/capture'
import { inboxApi } from '@/api/inbox'
import { jobsApi } from '@/api/jobs'
import { channelName, isSummary } from '@/config/channels'
import PageHeader from '@/components/PageHeader.vue'
import PromotionTabs from '@/components/PromotionTabs.vue'
import SectionCard from '@/components/SectionCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import PageState from '@/components/PageState.vue'

const route = useRoute()
const router = useRouter()
const jobs = ref([])
const captures = ref([])
const inboxComments = ref([])
const loading = ref(false)
const drawerOpen = ref(false)
const active = ref(null)

const platform = computed(() => (isSummary(route.params.channel) ? '' : String(route.params.channel)))

const compact = (value) => String(value || '').replace(/\s+/g, '').toLowerCase()

const rows = computed(() => {
  const byTitle = new Map()
  for (const item of captures.value) {
    const key = compact(item.title)
    if (!key) continue
    const prev = byTitle.get(key)
    if (!prev || Number(item.liked_count || 0) > Number(prev.liked_count || 0)) byTitle.set(key, item)
  }
  return jobs.value
    .filter((job) => job.status === 'success')
    .map((job) => {
      const title = job.payload?.title || '无标题'
      const metric = byTitle.get(compact(title))
      const commentList = inboxComments.value.filter((item) => {
        if (platform.value && item.platform !== platform.value) return false
        const source = compact(item.source_title)
        return source && source === compact(title)
      })
      const capturedComments = Number(metric?.comment_count || 0)
      return {
        id: job.id,
        platform: job.payload?.platform || job.platform || '',
        title,
        likes: metric ? Number(metric.liked_count || 0) : null,
        comments: Math.max(capturedComments, commentList.length) || (metric ? capturedComments : null),
        shares: metric ? Number(metric.share_count || 0) : null,
        commentList
      }
    })
})

const formatCount = (value) => (value === null || value === undefined ? '—' : value)

const load = async () => {
  loading.value = true
  try {
    const params = platform.value ? { platform: platform.value, limit: 200 } : { limit: 200 }
    const [jobRes, captureRes, commentRes] = await Promise.all([
      jobsApi.list(200, null, platform.value || undefined),
      captureApi.items(params).catch(() => ({ data: [] })),
      inboxApi.comments({ platform: platform.value || undefined, limit: 200 }).catch(() => ({ data: [] }))
    ])
    jobs.value = jobRes.data || []
    captures.value = captureRes.data || []
    inboxComments.value = commentRes.data || []
  } finally {
    loading.value = false
  }
}

const openComments = (row) => {
  active.value = row
  drawerOpen.value = true
}

const goCreate = () => router.push(`/promotion/${route.params.channel}/campaign/create`)
const goInbox = () => router.push('/tools/inbox')

watch(platform, load)
onMounted(load)
</script>

<style scoped>
.btn-icon {
  margin-right: 4px;
}

.post-title {
  font-weight: 500;
  color: var(--sau-text);
}

.drawer-meta {
  margin: 0 0 12px;
  color: var(--sau-text-muted);
  font-size: var(--sau-fs-sm);
}

.comment-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.comment-list li {
  padding: 12px 0;
  border-bottom: 1px solid var(--sau-border);
}

.comment-list strong {
  font-size: var(--sau-fs-sm);
}

.comment-list p {
  margin: 4px 0 0;
  color: var(--sau-text);
  line-height: 1.5;
}
</style>

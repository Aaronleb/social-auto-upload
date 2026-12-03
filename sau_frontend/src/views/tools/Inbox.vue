<template>
  <div class="page">
    <PageHeader
      title="互动中心"
      desc="聚合本账号的评论与私信（Cookie 同步，只读）"
    >
      <template #actions>
        <el-button :loading="loading" @click="refresh">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button :loading="syncingComments" @click="runCommentSync">
          <el-icon class="btn-icon"><ChatDotRound /></el-icon>
          同步评论
        </el-button>
        <el-button type="primary" :loading="syncingDms" @click="runDmSync">
          <el-icon class="btn-icon"><Message /></el-icon>
          同步私信
        </el-button>
      </template>
    </PageHeader>

    <div class="hint-banner">
      <el-icon><InfoFilled /></el-icon>
      <span>
        当前为只读同步。请先在「账号管理」登录目标平台；抖音 / 小红书 / 视频号支持评论与私信，快手暂仅评论。
      </span>
    </div>

    <div class="stat-grid">
      <StatCard label="评论" :value="stats.comments || 0" :icon="ChatDotRound" tone="primary" />
      <StatCard label="私信会话" :value="stats.conversations || 0" :icon="ChatLineSquare" tone="info" />
      <StatCard label="消息" :value="stats.messages || 0" :icon="Message" tone="success" />
      <StatCard label="未读标记" :value="stats.unread || 0" :icon="Bell" tone="warning" />
    </div>

    <!-- 同步目标 -->
    <section class="panel target-bar">
      <div class="target-fields">
        <div class="field">
          <span class="field-label">平台</span>
          <el-select v-model="filters.platform" clearable placeholder="全部" class="w-160">
            <el-option v-for="p in platforms" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
        </div>
        <div class="field">
          <span class="field-label">账号</span>
          <el-select
            v-model="filters.account"
            clearable
            filterable
            placeholder="全部"
            class="w-200"
          >
            <el-option
              v-for="a in filteredAccounts"
              :key="a.account"
              :label="a.account"
              :value="a.account"
            />
          </el-select>
        </div>
        <div class="field">
          <span class="field-label">无头浏览器</span>
          <el-switch v-model="headless" />
        </div>
      </div>
      <p v-if="!filters.platform || !filters.account" class="target-hint">
        <el-icon><InfoFilled /></el-icon>
        同步前请选择具体平台与账号
      </p>
    </section>

    <SectionCard :padded="false" title="数据视图" :icon="DataLine">
      <template #extra>
        <span class="cell-sub">{{ tabHint }}</span>
      </template>
      <el-tabs v-model="tab" class="inbox-tabs">
        <!-- 评论 -->
        <el-tab-pane label="评论" name="comments">
          <el-table v-if="comments.length" :data="comments" size="small">
            <el-table-column label="平台" width="120">
              <template #default="{ row }">
                <span class="platform-cell">{{ platformName(row.platform) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="账号" width="140">
              <template #default="{ row }">
                <span class="cell-sub">{{ row.account || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="用户" width="130" show-overflow-tooltip>
              <template #default="{ row }">
                <span class="user-cell">{{ row.author || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="内容" min-width="240" show-overflow-tooltip>
              <template #default="{ row }">{{ row.content || '-' }}</template>
            </el-table-column>
            <el-table-column label="作品" width="150" show-overflow-tooltip>
              <template #default="{ row }">
                <span class="cell-sub">{{ row.source_title || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="赞" width="70" align="right">
              <template #default="{ row }">
                <span class="num">{{ row.like_count ?? 0 }}</span>
              </template>
            </el-table-column>
            <el-table-column label="同步时间" width="150">
              <template #default="{ row }">
                <span class="cell-sub">{{ shortTime(row.synced_at) }}</span>
              </template>
            </el-table-column>
          </el-table>
          <EmptyState
            v-else
            title="暂无评论"
            desc="选择平台与账号后点击右上角「同步评论」"
            :icon="ChatDotRound"
          />
        </el-tab-pane>

        <!-- 私信 -->
        <el-tab-pane label="私信" name="dms">
          <div class="dm-layout">
            <div class="dm-list">
              <div class="dm-list-head">会话</div>
              <el-table
                v-if="conversations.length"
                :data="conversations"
                size="small"
                highlight-current-row
                @row-click="selectConversation"
              >
                <el-table-column label="平台" width="90">
                  <template #default="{ row }">
                    <span class="cell-sub">{{ platformName(row.platform) }}</span>
                  </template>
                </el-table-column>
                <el-table-column label="对方" width="120" show-overflow-tooltip>
                  <template #default="{ row }">{{ row.peer_name || row.conv_id }}</template>
                </el-table-column>
                <el-table-column label="最近消息" min-width="150" show-overflow-tooltip>
                  <template #default="{ row }">
                    <span class="cell-sub">{{ row.last_text || '-' }}</span>
                  </template>
                </el-table-column>
                <el-table-column label="未读" width="66" align="right">
                  <template #default="{ row }">
                    <el-badge v-if="row.unread_count" :value="row.unread_count" type="danger" />
                    <span v-else class="cell-sub">0</span>
                  </template>
                </el-table-column>
              </el-table>
              <EmptyState v-else title="暂无会话" desc="同步私信后会出现在这里" :icon="Message" />
            </div>

            <div class="dm-detail">
              <div class="dm-detail-head">
                <strong>{{ activeConv ? activeConv.peer_name || activeConv.conv_id : '消息详情' }}</strong>
                <span v-if="activeConv" class="cell-sub">
                  {{ platformName(activeConv.platform) }} · {{ activeConv.account }}
                </span>
              </div>
              <div v-if="activeConv" class="messages">
                <div v-for="m in messages" :key="m.id" class="msg" :class="m.direction">
                  <div class="bubble">{{ m.text || `[${m.msg_type}]` }}</div>
                  <div class="meta">{{ m.created_at_platform || shortTime(m.synced_at) }}</div>
                </div>
                <EmptyState
                  v-if="!messages.length"
                  title="暂无消息明细"
                  desc="同步会话列表后可逐步加深历史拉取"
                  :icon="Message"
                />
              </div>
              <EmptyState v-else title="选择左侧会话" desc="查看该会话的消息明细" :icon="ChatLineSquare" />
            </div>
          </div>
        </el-tab-pane>

        <!-- 同步记录 -->
        <el-tab-pane label="同步记录" name="runs">
          <el-table v-if="runs.length" :data="runs" size="small">
            <el-table-column label="类型" width="90">
              <template #default="{ row }">
                <el-tag size="small" effect="plain">{{ runKind(row.kind) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="平台" width="110">
              <template #default="{ row }">
                <span class="platform-cell">{{ platformName(row.platform) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="账号" width="130">
              <template #default="{ row }">
                <span class="cell-sub">{{ row.account || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag size="small" :type="runType(row.status)">{{ runLabel(row.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="scanned" label="扫描" width="80" align="right" />
            <el-table-column prop="inserted" label="新增" width="80" align="right" />
            <el-table-column prop="message" label="说明" min-width="220" show-overflow-tooltip>
              <template #default="{ row }">
                <span class="cell-sub">{{ row.message || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="开始时间" width="150">
              <template #default="{ row }">
                <span class="cell-sub">{{ shortTime(row.created_at) }}</span>
              </template>
            </el-table-column>
          </el-table>
          <EmptyState v-else title="暂无同步记录" desc="每次同步都会生成一条记录" :icon="Tickets" />
        </el-tab-pane>
      </el-tabs>
    </SectionCard>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Bell,
  ChatDotRound,
  ChatLineSquare,
  DataLine,
  InfoFilled,
  Message,
  Refresh,
  Tickets
} from '@element-plus/icons-vue'
import { accountApi } from '@/api/account'
import { inboxApi } from '@/api/inbox'
import PageHeader from '@/components/PageHeader.vue'
import StatCard from '@/components/StatCard.vue'
import SectionCard from '@/components/SectionCard.vue'
import EmptyState from '@/components/EmptyState.vue'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const syncingComments = ref(false)
const syncingDms = ref(false)
const headless = ref(true)
const tab = ref('comments')
const platforms = ref([])
const accounts = ref([])
const stats = ref({})
const comments = ref([])
const conversations = ref([])
const messages = ref([])
const runs = ref([])
const activeConv = ref(null)
const capabilities = ref({ comments: [], dms: [], notes: [] })
const filters = reactive({ platform: '', account: '' })
let pollTimer = null

const filteredAccounts = computed(() => {
  if (!filters.platform) return accounts.value
  return accounts.value.filter((a) => a.platform === filters.platform)
})

const platformMap = computed(() =>
  Object.fromEntries(platforms.value.map((p) => [p.id, p.name]))
)

const platformName = (id) => platformMap.value[id] || id || '-'

const tabHint = computed(
  () =>
    ({
      comments: `${comments.value.length} 条评论`,
      dms: `${conversations.value.length} 个会话`,
      runs: `${runs.value.length} 条同步记录`
    })[tab.value]
)

const runType = (s) => ({ success: 'success', failed: 'danger', running: 'warning' }[s] || 'info')
const runLabel = (s) => ({ success: '成功', failed: '失败', running: '执行中' }[s] || s)
const runKind = (k) => ({ comments: '评论', dms: '私信', dm: '私信' }[k] || k)

const shortTime = (t) => {
  if (!t) return '-'
  const d = new Date(t)
  if (Number.isNaN(d.getTime())) return String(t)
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

const requireTarget = () => {
  if (!filters.platform || !filters.account) {
    ElMessage.warning('请先选择平台和账号再同步')
    return false
  }
  return true
}

const loadLists = async () => {
  const params = {
    platform: filters.platform || undefined,
    account: filters.account || undefined,
    limit: 200
  }
  const [c, v, r, s] = await Promise.all([
    inboxApi.comments(params),
    inboxApi.conversations(params),
    inboxApi.syncRuns(40),
    inboxApi.stats()
  ])
  comments.value = c.data || []
  conversations.value = v.data || []
  runs.value = r.data || []
  stats.value = s.data || {}
}

const refresh = async () => {
  loading.value = true
  try {
    const [p, a, cap] = await Promise.all([
      accountApi.getPlatforms(),
      accountApi.getAccounts(false),
      inboxApi.capabilities()
    ])
    platforms.value = p.data || []
    accounts.value = a.data || []
    capabilities.value = cap.data || { comments: [], dms: [], notes: [] }
    await loadLists()
  } finally {
    loading.value = false
  }
}

const waitRun = async (runId) => {
  for (let i = 0; i < 60; i += 1) {
    // 前几次快轮询，同步通常在首次网络请求后很快完成
    await new Promise((r) => setTimeout(r, i < 8 ? 800 : 1500))
    const res = await inboxApi.syncRun(runId)
    const run = res.data
    if (!run || run.status === 'running') continue
    return run
  }
  return null
}

const runCommentSync = async () => {
  if (!requireTarget()) return
  syncingComments.value = true
  try {
    const res = await inboxApi.syncComments({
      platform: filters.platform,
      account: filters.account,
      headless: headless.value
    })
    ElMessage.info('评论同步已开始，请稍候…')
    const run = await waitRun(res.data?.id)
    if (run?.status === 'success') {
      ElMessage.success(run.message || '评论同步完成')
    } else {
      ElMessage.error(run?.message || '评论同步失败或超时')
    }
    await loadLists()
    tab.value = 'comments'
  } finally {
    syncingComments.value = false
  }
}

const runDmSync = async () => {
  if (!requireTarget()) return
  syncingDms.value = true
  try {
    const res = await inboxApi.syncDms({
      platform: filters.platform,
      account: filters.account,
      headless: headless.value
    })
    ElMessage.info('私信同步已开始，请稍候…')
    const run = await waitRun(res.data?.id)
    if (run?.status === 'success') {
      ElMessage.success(run.message || '私信同步完成')
    } else {
      ElMessage.error(run?.message || '私信同步失败或超时')
    }
    await loadLists()
    tab.value = 'dms'
  } finally {
    syncingDms.value = false
  }
}

const selectConversation = async (row) => {
  activeConv.value = row
  const res = await inboxApi.messages({
    platform: row.platform,
    account: row.account,
    conv_id: row.conv_id,
    limit: 200
  })
  messages.value = res.data || []
}

watch(
  () => route.query.platform,
  (val) => {
    const next = typeof val === 'string' ? val : ''
    if (filters.platform !== next) filters.platform = next
  },
  { immediate: true }
)

watch(
  () => filters.platform,
  (val) => {
    const current = typeof route.query.platform === 'string' ? route.query.platform : ''
    if (current === val) return
    const query = { ...route.query }
    if (val) query.platform = val
    else delete query.platform
    router.replace({ path: '/tools/inbox', query })
  }
)

watch(
  () => [filters.platform, filters.account],
  async () => {
    activeConv.value = null
    messages.value = []
    await loadLists()
  }
)

onMounted(async () => {
  await refresh()
  pollTimer = setInterval(async () => {
    if (document.hidden) return
    if (runs.value.some((r) => r.status === 'running')) {
      await loadLists()
    }
  }, 2500)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<style scoped>
.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}

.w-160 {
  width: 160px;
}

.w-200 {
  width: 200px;
}

.target-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 16px;
}

.target-fields {
  display: flex;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
}

.field {
  display: flex;
  align-items: center;
  gap: 8px;
}

.field-label {
  font-size: var(--sau-fs-sm);
  color: var(--sau-text-muted);
  white-space: nowrap;
}

.target-hint {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin: 0;
  font-size: var(--sau-fs-sm);
  color: var(--sau-text-muted);
}

.target-hint .el-icon {
  color: var(--sau-warning);
}

.inbox-tabs :deep(.el-tabs__header) {
  margin: 0;
  padding: 0 18px;
}

.inbox-tabs :deep(.el-tabs__content) {
  padding: 0;
}

.platform-cell {
  font-weight: 500;
  color: var(--sau-text-secondary);
}

.user-cell {
  font-weight: 500;
  color: var(--sau-text);
}

.num {
  font-variant-numeric: tabular-nums;
  color: var(--sau-text-secondary);
}

/* 私信双栏 */
.dm-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
  border-top: 1px solid var(--sau-border-subtle);
}

@media (max-width: 1100px) {
  .dm-layout {
    grid-template-columns: minmax(0, 1fr);
  }
}

.dm-list {
  border-right: 1px solid var(--sau-border-subtle);
  min-width: 0;
}

.dm-list-head,
.dm-detail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 16px;
  border-bottom: 1px solid var(--sau-border-subtle);
  background: var(--sau-surface-sunken);
  font-size: var(--sau-fs-sm);
  font-weight: 600;
  color: var(--sau-text-secondary);
}

.dm-detail {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.messages {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 10px 12px;
  max-height: 460px;
  overflow: auto;
}

.msg {
  display: flex;
  flex-direction: column;
  max-width: 82%;

  &.out {
    align-self: flex-end;
    align-items: flex-end;
  }

  &.in {
    align-self: flex-start;
    align-items: flex-start;
  }
}

.bubble {
  padding: 8px 12px;
  border-radius: var(--sau-radius-lg);
  background: var(--sau-surface-sunken);
  border: 1px solid var(--sau-border-subtle);
  color: var(--sau-text-secondary);
  font-size: var(--sau-fs-body);
  line-height: 1.55;
  white-space: pre-wrap;
  word-break: break-word;
}

.msg.out .bubble {
  background: var(--sau-primary-soft);
  border-color: var(--sau-primary-border);
  color: var(--sau-primary-active);
}

.meta {
  margin-top: 4px;
  font-size: var(--sau-fs-xs);
  color: var(--sau-text-muted);
}
</style>

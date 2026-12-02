<template>
  <div class="page">
    <div class="page-header">
      <div>
        <h1>互动中心</h1>
        <p class="desc">聚合本账号评论与私信（Cookie 同步，能力对齐 CreatorHub 运营台）</p>
      </div>
      <div class="actions">
        <el-button @click="refresh" :loading="loading">刷新</el-button>
        <el-button type="primary" :loading="syncingComments" @click="runCommentSync">同步评论</el-button>
        <el-button type="primary" plain :loading="syncingDms" @click="runDmSync">同步私信</el-button>
      </div>
    </div>

    <el-alert type="info" show-icon :closable="false" class="tip">
      当前为只读同步。请先在「账号管理」登录目标平台；抖音 / 小红书 / 视频号支持评论与私信，快手暂仅评论。
    </el-alert>

    <div class="stat-grid">
      <div class="stat-card">
        <div class="label">评论</div>
        <div class="value">{{ stats.comments || 0 }}</div>
      </div>
      <div class="stat-card">
        <div class="label">私信会话</div>
        <div class="value">{{ stats.conversations || 0 }}</div>
      </div>
      <div class="stat-card">
        <div class="label">消息</div>
        <div class="value">{{ stats.messages || 0 }}</div>
      </div>
      <div class="stat-card">
        <div class="label">未读标记</div>
        <div class="value">{{ stats.unread || 0 }}</div>
      </div>
    </div>

    <div class="panel toolbar">
      <el-form :inline="true">
        <el-form-item label="平台">
          <el-select v-model="filters.platform" clearable style="width: 160px" placeholder="全部">
            <el-option v-for="p in platforms" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="账号">
          <el-select v-model="filters.account" clearable filterable style="width: 200px" placeholder="全部">
            <el-option v-for="a in filteredAccounts" :key="a.account" :label="a.account" :value="a.account" />
          </el-select>
        </el-form-item>
        <el-form-item label="无头浏览器">
          <el-switch v-model="headless" />
        </el-form-item>
      </el-form>
    </div>

    <el-tabs v-model="tab">
      <el-tab-pane label="评论" name="comments">
        <div class="panel">
          <el-table :data="comments" size="small" empty-text="暂无评论，点击上方同步">
            <el-table-column prop="platform" label="平台" width="100" />
            <el-table-column prop="account" label="账号" width="120" />
            <el-table-column prop="author" label="用户" width="120" show-overflow-tooltip />
            <el-table-column prop="content" label="内容" min-width="220" show-overflow-tooltip />
            <el-table-column prop="source_title" label="作品" width="140" show-overflow-tooltip />
            <el-table-column prop="like_count" label="赞" width="70" />
            <el-table-column prop="synced_at" label="同步时间" width="160" />
          </el-table>
        </div>
      </el-tab-pane>

      <el-tab-pane label="私信" name="dms">
        <div class="dm-layout">
          <div class="panel">
            <div class="panel-head"><h3>会话</h3></div>
            <el-table
              :data="conversations"
              size="small"
              highlight-current-row
              empty-text="暂无会话"
              @row-click="selectConversation"
            >
              <el-table-column prop="platform" label="平台" width="90" />
              <el-table-column prop="peer_name" label="对方" width="120" show-overflow-tooltip />
              <el-table-column prop="last_text" label="最近消息" min-width="160" show-overflow-tooltip />
              <el-table-column prop="unread_count" label="未读" width="70" />
            </el-table>
          </div>
          <div class="panel">
            <div class="panel-head">
              <h3>{{ activeConv ? (activeConv.peer_name || activeConv.conv_id) : '消息详情' }}</h3>
            </div>
            <div class="messages" v-if="activeConv">
              <div v-for="m in messages" :key="m.id" class="msg" :class="m.direction">
                <div class="bubble">{{ m.text || `[${m.msg_type}]` }}</div>
                <div class="meta">{{ m.created_at_platform || m.synced_at }}</div>
              </div>
              <el-empty v-if="!messages.length" description="该会话暂无消息明细（同步会话列表后可逐步加深历史拉取）" :image-size="64" />
            </div>
            <el-empty v-else description="选择左侧会话" :image-size="72" />
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="同步记录" name="runs">
        <div class="panel">
          <el-table :data="runs" size="small" empty-text="暂无同步记录">
            <el-table-column prop="kind" label="类型" width="90" />
            <el-table-column prop="platform" label="平台" width="100" />
            <el-table-column prop="account" label="账号" width="120" />
            <el-table-column prop="status" label="状态" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="runType(row.status)">{{ row.status }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="scanned" label="扫描" width="70" />
            <el-table-column prop="inserted" label="新增" width="70" />
            <el-table-column prop="message" label="说明" min-width="200" show-overflow-tooltip />
            <el-table-column prop="created_at" label="开始" width="160" />
          </el-table>
        </div>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { accountApi } from '@/api/account'
import { inboxApi } from '@/api/inbox'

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

const runType = (s) => ({ success: 'success', failed: 'danger', running: 'warning' }[s] || 'info')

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
  for (let i = 0; i < 90; i += 1) {
    await new Promise((r) => setTimeout(r, 2000))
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
    if (runs.value.some((r) => r.status === 'running')) {
      await loadLists()
    }
  }, 4000)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<style scoped lang="scss">
.tip { margin-bottom: 12px; }
.actions { display: flex; gap: 8px; flex-wrap: wrap; }
.toolbar { padding: 12px 16px 0; margin-bottom: 12px; }
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 18px 0;
  h3 { margin: 0; font-size: 15px; }
}
.dm-layout {
  display: grid;
  grid-template-columns: 1.1fr 0.9fr;
  gap: 14px;
}
@media (max-width: 1100px) {
  .dm-layout { grid-template-columns: 1fr; }
}
.messages {
  padding: 12px 16px 18px;
  max-height: 520px;
  overflow: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.msg {
  display: flex;
  flex-direction: column;
  max-width: 85%;
  &.out { align-self: flex-end; align-items: flex-end; }
  &.in { align-self: flex-start; align-items: flex-start; }
}
.bubble {
  background: #f1f5f9;
  border-radius: 12px;
  padding: 8px 12px;
  white-space: pre-wrap;
  word-break: break-word;
}
.msg.out .bubble {
  background: rgba(13, 148, 136, 0.12);
}
.meta {
  margin-top: 4px;
  color: #94a3b8;
  font-size: 12px;
}
</style>

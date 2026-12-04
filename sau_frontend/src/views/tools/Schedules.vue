<template>
  <div class="page">
    <PageHeader title="同步计划" desc="按间隔同步已登录账号自己的作品数据、评论和私信">
      <template #actions>
        <el-button :loading="loading" @click="refresh">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
      </template>
    </PageHeader>

    <div class="hint-banner">
      <el-icon><InfoFilled /></el-icon>
      <span>
        作品数据写入数据采集，包含点赞、评论数和转发数。评论详情和私信写入互动中心。抖音、小红书、视频号可以拉评论和私信，快手目前只有评论。其余平台只拉作品数据。最短 15 分钟一次，同一时间只跑一个任务。
      </span>
    </div>

    <section class="panel form-panel">
      <div class="filter-bar">
        <div class="filter-field">
          <label>平台</label>
          <el-select v-model="form.platform" filterable class="w-160">
            <el-option v-for="item in channels" :key="item.id" :label="item.name" :value="item.id" />
          </el-select>
        </div>
        <div class="filter-field">
          <label>账号</label>
          <el-select v-model="form.account" filterable placeholder="选择已登录账号" class="w-200">
            <el-option v-for="item in platformAccounts" :key="item.account" :label="item.account" :value="item.account" />
          </el-select>
        </div>
        <div class="filter-field">
          <label>间隔</label>
          <el-select v-model="form.intervalMinutes" class="w-120">
            <el-option v-for="item in intervals" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </div>
        <div class="filter-end">
          <el-button type="primary" :disabled="!form.account" :loading="saving" @click="create">
            保存计划
          </el-button>
        </div>
      </div>

      <div class="pull-options">
        <span class="eyebrow">拉取内容</span>
        <label class="opt">
          <el-switch v-model="form.pullMetrics" />
          <span>作品数据</span>
        </label>
        <label class="opt">
          <el-switch v-model="form.pullComments" :disabled="!supportsComments" />
          <span>评论详情</span>
        </label>
        <label class="opt">
          <el-switch v-model="form.pullMessages" :disabled="!supportsMessages" />
          <span>私信</span>
        </label>
        <label class="opt">
          <el-switch v-model="form.headless" />
          <span>无头模式</span>
        </label>
      </div>
    </section>

    <SectionCard title="同步计划" :padded="false">
      <el-table :data="schedules" empty-text="还没有同步计划">
        <el-table-column label="平台" width="120">
          <template #default="{ row }">{{ channelName(row.platform) }}</template>
        </el-table-column>
        <el-table-column label="账号" min-width="140" prop="account" />
        <el-table-column label="间隔" width="100">
          <template #default="{ row }">{{ intervalLabel(row.interval_minutes) }}</template>
        </el-table-column>
        <el-table-column label="内容" min-width="180">
          <template #default="{ row }">{{ contentLabel(row) }}</template>
        </el-table-column>
        <el-table-column label="下次执行" min-width="160" prop="next_run_at" />
        <el-table-column label="上次结果" min-width="240">
          <template #default="{ row }">{{ row.last_message || row.last_status || '还没执行' }}</template>
        </el-table-column>
        <el-table-column label="启用" width="80">
          <template #default="{ row }">
            <el-switch :model-value="row.enabled" :disabled="row.last_status === 'running'" @change="toggle(row, $event)" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" :loading="runningId === row.id" :disabled="row.last_status === 'running'" @click="runNow(row)">
              立即执行
            </el-button>
            <el-button link type="danger" :disabled="row.last_status === 'running'" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </SectionCard>

    <SectionCard title="最近执行" :padded="false">
      <el-table :data="runs" empty-text="执行之后会留在这里">
        <el-table-column label="时间" min-width="160" prop="started_at" />
        <el-table-column label="平台" width="120">
          <template #default="{ row }">{{ channelName(row.platform) }}</template>
        </el-table-column>
        <el-table-column label="账号" min-width="140" prop="account" />
        <el-table-column label="状态" width="100" prop="status" />
        <el-table-column label="结果" min-width="280" prop="message" />
      </el-table>
    </SectionCard>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { InfoFilled, Refresh } from '@element-plus/icons-vue'
import { accountApi } from '@/api/account'
import { scheduleApi } from '@/api/schedules'
import { CHANNELS, channelName } from '@/config/channels'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'

const intervals = [
  { value: 15, label: '15 分钟' },
  { value: 30, label: '30 分钟' },
  { value: 60, label: '1 小时' },
  { value: 180, label: '3 小时' },
  { value: 360, label: '6 小时' },
  { value: 720, label: '12 小时' },
  { value: 1440, label: '24 小时' }
]
const channels = CHANNELS
const loading = ref(false)
const saving = ref(false)
const runningId = ref('')
const accounts = ref([])
const schedules = ref([])
const runs = ref([])
const commentPlatforms = ref(['douyin', 'xiaohongshu', 'tencent', 'kuaishou'])
const messagePlatforms = ref(['douyin', 'xiaohongshu', 'tencent'])
const form = reactive({
  platform: 'xiaohongshu',
  account: '',
  intervalMinutes: 60,
  pullMetrics: true,
  pullComments: true,
  pullMessages: false,
  headless: true
})
let timer = null

const platformAccounts = computed(() => accounts.value.filter((item) => item.platform === form.platform))
const supportsComments = computed(() => commentPlatforms.value.includes(form.platform))
const supportsMessages = computed(() => messagePlatforms.value.includes(form.platform))

const intervalLabel = (minutes) => intervals.find((item) => item.value === minutes)?.label || `${minutes} 分钟`
const contentLabel = (row) => {
  const parts = []
  if (row.pull_metrics) parts.push('作品数据')
  if (row.pull_comments) parts.push('评论')
  if (row.pull_messages) parts.push('私信')
  return parts.join('、') || '未选择'
}

const payloadFor = (row) => ({
  platform: row.platform,
  account: row.account,
  interval_minutes: row.interval_minutes,
  pull_metrics: row.pull_metrics,
  pull_comments: row.pull_comments,
  pull_messages: row.pull_messages,
  headless: row.headless,
  enabled: row.enabled
})

const refresh = async () => {
  loading.value = true
  try {
    const [accountRes, scheduleRes, runRes] = await Promise.all([
      accountApi.getAccounts(false),
      scheduleApi.list(),
      scheduleApi.runs()
    ])
    accounts.value = accountRes.data || []
    schedules.value = scheduleRes.data || []
    runs.value = runRes.data || []
    if (!platformAccounts.value.some((item) => item.account === form.account)) {
      form.account = platformAccounts.value.length === 1 ? platformAccounts.value[0].account : ''
    }
  } finally {
    loading.value = false
  }
}

const create = async () => {
  if (!form.pullMetrics && !form.pullComments && !form.pullMessages) {
    ElMessage.warning('至少选择一种拉取内容')
    return
  }
  saving.value = true
  try {
    await scheduleApi.create({
      platform: form.platform,
      account: form.account,
      interval_minutes: form.intervalMinutes,
      pull_metrics: form.pullMetrics,
      pull_comments: supportsComments.value && form.pullComments,
      pull_messages: supportsMessages.value && form.pullMessages,
      headless: form.headless,
      enabled: true
    })
    ElMessage.success('已保存，到点会自动拉取')
    await refresh()
  } catch {
    // 请求拦截器已经提示原因
  } finally {
    saving.value = false
  }
}

const toggle = async (row, enabled) => {
  try {
    await scheduleApi.update(row.id, { ...payloadFor(row), enabled })
    await refresh()
  } catch {
    await refresh()
  }
}

const runNow = async (row) => {
  runningId.value = row.id
  try {
    await scheduleApi.run(row.id)
    ElMessage.success('已开始拉取')
    await refresh()
  } catch {
    // 请求拦截器已经提示原因
  } finally {
    runningId.value = ''
  }
}

const remove = async (row) => {
  try {
    await ElMessageBox.confirm(`删除 ${channelName(row.platform)} / ${row.account} 的同步计划？`, '删除计划', {
      type: 'warning'
    })
  } catch {
    return
  }
  try {
    await scheduleApi.remove(row.id)
    await refresh()
  } catch {
    // 请求拦截器已经提示原因
  }
}

watch(
  () => form.platform,
  () => {
    if (!supportsComments.value) form.pullComments = false
    if (!supportsMessages.value) form.pullMessages = false
    if (!platformAccounts.value.some((item) => item.account === form.account)) {
      form.account = platformAccounts.value.length === 1 ? platformAccounts.value[0].account : ''
    }
  }
)

onMounted(async () => {
  try {
    const res = await scheduleApi.capabilities()
    if (res.data?.comments) commentPlatforms.value = res.data.comments.map((item) => item.id)
    if (res.data?.messages) messagePlatforms.value = res.data.messages.map((item) => item.id)
  } catch {
    // 用默认支持范围
  }
  await refresh()
  timer = setInterval(() => {
    if (document.hidden) return
    if (schedules.value.some((item) => item.last_status === 'running')) refresh()
  }, 5000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<style scoped>
.btn-icon {
  margin-right: 4px;
}

.form-panel {
  overflow: hidden;
}

.form-panel .filter-bar {
  border-bottom: 1px solid var(--sau-border-subtle);
}

.w-120 {
  width: 120px;
}

.w-160 {
  width: 160px;
}

.w-200 {
  width: 200px;
}

.pull-options {
  display: flex;
  align-items: center;
  gap: 8px 22px;
  flex-wrap: wrap;
  padding: 10px 14px;
}

.pull-options .eyebrow {
  margin-right: 6px;
}

.opt {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: var(--sau-fs-sm);
  color: var(--sau-text-secondary);
  white-space: nowrap;
  cursor: pointer;
}
</style>

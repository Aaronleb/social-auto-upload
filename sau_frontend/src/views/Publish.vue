<template>
  <div class="page">
    <div class="page-header">
      <div>
        <h1>发布中心</h1>
        <p class="desc">同一内容可多选账号批量入队；提交前校验 cookie 与素材</p>
      </div>
      <el-button @click="$router.push('/jobs')">查看任务队列</el-button>
    </div>

    <el-alert
      v-if="!platformAccounts.length"
      type="warning"
      show-icon
      :closable="false"
      class="tip"
      title="当前平台还没有可用账号"
    >
      <template #default>
        <el-button type="primary" link @click="$router.push('/accounts')">去账号管理登录</el-button>
      </template>
    </el-alert>

    <div class="layout-2">
      <div class="panel">
        <div class="panel-head"><h3>发布表单</h3></div>
        <div class="panel-body">
          <el-form label-position="top">
            <el-form-item label="平台">
              <div class="platform-cards">
                <button
                  v-for="p in platforms"
                  :key="p.id"
                  type="button"
                  class="platform-card"
                  :class="{ active: form.platform === p.id }"
                  @click="selectPlatform(p.id)"
                >
                  <strong>{{ p.name }}</strong>
                  <span>{{ p.supports_note ? '视频 / 图文' : '仅视频' }}{{ p.web_login === false ? ' · CLI 登录' : '' }}</span>
                </button>
              </div>
            </el-form-item>

            <el-form-item label="账号" required>
              <el-select
                v-model="form.accounts"
                multiple
                filterable
                collapse-tags
                collapse-tags-tooltip
                style="width: 100%"
                placeholder="可多选，同内容批量发布"
              >
                <el-option v-for="a in platformAccounts" :key="a.account" :label="a.account" :value="a.account" />
              </el-select>
              <div class="field-hint">已选 {{ form.accounts.length }} 个账号，将各入队 1 个任务</div>
            </el-form-item>

            <el-form-item label="类型">
              <el-radio-group v-model="form.action">
                <el-radio value="upload-video">视频</el-radio>
                <el-radio
                  value="upload-note"
                  :disabled="Boolean(currentPlatform) && !currentPlatform.supports_note"
                >图文</el-radio>
              </el-radio-group>
            </el-form-item>

            <el-form-item label="标题" required>
              <el-input v-model="form.title" maxlength="80" show-word-limit />
            </el-form-item>

            <el-form-item :label="form.action === 'upload-note' ? '正文' : '简介'">
              <el-input v-model="form.desc" type="textarea" :rows="4" />
            </el-form-item>

            <el-form-item label="标签">
              <el-select
                v-model="form.tags"
                multiple
                filterable
                allow-create
                default-first-option
                style="width: 100%"
                placeholder="回车添加标签"
              />
            </el-form-item>

            <el-form-item v-if="currentPlatform?.supports_schedule" label="定时发布">
              <el-date-picker
                v-model="form.schedule"
                type="datetime"
                value-format="YYYY-MM-DD HH:mm"
                format="YYYY-MM-DD HH:mm"
                placeholder="可选"
                style="width: 100%"
              />
            </el-form-item>

            <el-form-item v-if="form.action === 'upload-video'" label="视频素材" required>
              <el-select v-model="form.file_id" filterable style="width: 100%">
                <el-option v-for="m in videoMaterials" :key="m.id" :label="m.name" :value="m.id" />
              </el-select>
            </el-form-item>

            <el-form-item v-if="form.action === 'upload-video'" label="封面图（可选）">
              <el-select v-model="form.thumbnail_id" clearable filterable style="width: 100%" placeholder="选用图片素材作封面">
                <el-option v-for="m in imageMaterials" :key="m.id" :label="m.name" :value="m.id" />
              </el-select>
            </el-form-item>

            <el-form-item v-else label="图片素材" required>
              <el-select v-model="form.image_ids" multiple filterable style="width: 100%">
                <el-option v-for="m in imageMaterials" :key="m.id" :label="m.name" :value="m.id" />
              </el-select>
            </el-form-item>

            <el-form-item v-if="hasExtra('tid')" label="B站分区 tid" required>
              <el-input-number v-model="form.tid" :min="1" controls-position="right" style="width: 100%" />
              <div class="field-hint">常用示例：21 日常 / 160 生活 / 228 人文历史（以 B 站实际分区为准）</div>
            </el-form-item>

            <el-form-item v-if="hasExtra('draft')" label="存为草稿">
              <el-switch v-model="form.draft" />
            </el-form-item>

            <el-form-item v-if="hasExtra('short_title')" label="短标题">
              <el-input v-model="form.short_title" />
            </el-form-item>

            <el-form-item v-if="hasExtra('category')" label="原创声明分类">
              <el-input v-model="form.category" placeholder="可选" />
            </el-form-item>

            <el-form-item v-if="hasExtra('collection')" label="合集名称">
              <el-input v-model="form.collection" placeholder="须已存在" />
            </el-form-item>

            <el-form-item v-if="hasExtra('declaration')" label="自主声明">
              <el-input v-model="form.declaration" placeholder="抖音声明选项原文，可空" />
            </el-form-item>

            <el-form-item v-if="hasExtra('product_link')" label="商品链接">
              <el-input v-model="form.product_link" placeholder="可选" />
            </el-form-item>

            <el-form-item v-if="hasExtra('product_title')" label="商品标题">
              <el-input v-model="form.product_title" placeholder="可选" />
            </el-form-item>

            <el-form-item v-if="form.action === 'upload-video' && hasExtra('thumbnail_landscape')" label="横版封面">
              <el-select v-model="form.thumbnail_landscape_id" clearable filterable style="width: 100%">
                <el-option v-for="m in imageMaterials" :key="m.id" :label="m.name" :value="m.id" />
              </el-select>
            </el-form-item>

            <el-form-item v-if="form.action === 'upload-video' && hasExtra('thumbnail_portrait')" label="竖版封面">
              <el-select v-model="form.thumbnail_portrait_id" clearable filterable style="width: 100%">
                <el-option v-for="m in imageMaterials" :key="m.id" :label="m.name" :value="m.id" />
              </el-select>
            </el-form-item>

            <el-form-item v-if="form.action === 'upload-note' && form.platform === 'douyin'" label="BGM">
              <el-input v-model="form.bgm" placeholder="搜索选用的音乐名，可空" />
            </el-form-item>

            <el-form-item label="无头模式">
              <el-switch v-model="form.headless" />
              <span class="field-hint" style="margin-left: 10px">关闭后弹出浏览器，便于排障</span>
            </el-form-item>

            <el-form-item label="Debug">
              <el-switch v-model="form.debug" />
            </el-form-item>

            <el-form-item>
              <el-button type="primary" :loading="submitting" @click="submit">提交发布任务</el-button>
              <el-button @click="resetForm">重置</el-button>
            </el-form-item>
          </el-form>
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h3>最近任务</h3>
          <el-button size="small" @click="loadJobs">刷新</el-button>
        </div>
        <div class="panel-body">
          <el-table :data="jobs" size="small" max-height="640" @row-click="goJob">
            <el-table-column label="平台" width="90">
              <template #default="{ row }">{{ row.payload?.platform }}</template>
            </el-table-column>
            <el-table-column label="标题" min-width="120" show-overflow-tooltip>
              <template #default="{ row }">{{ row.payload?.title }}</template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="statusType(row.status)">{{ row.status }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="信息" min-width="140" show-overflow-tooltip>
              <template #default="{ row }">{{ row.error || '-' }}</template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { accountApi } from '@/api/account'
import { materialApi } from '@/api/material'
import { jobsApi } from '@/api/jobs'

const route = useRoute()
const router = useRouter()
const platforms = ref([])
const accounts = ref([])
const materials = ref([])
const jobs = ref([])
const submitting = ref(false)
let pollTimer = null

const form = reactive({
  platform: 'douyin',
  accounts: [],
  action: 'upload-video',
  title: '',
  desc: '',
  tags: [],
  schedule: '',
  file_id: '',
  image_ids: [],
  thumbnail_id: '',
  thumbnail_landscape_id: '',
  thumbnail_portrait_id: '',
  tid: 21,
  draft: false,
  short_title: '',
  category: '',
  collection: '',
  declaration: '',
  product_link: '',
  product_title: '',
  bgm: '',
  headless: true,
  debug: false
})

const currentPlatform = computed(() => platforms.value.find((p) => p.id === form.platform))
const platformAccounts = computed(() => accounts.value.filter((a) => a.platform === form.platform))
const videoMaterials = computed(() => materials.value.filter((m) => m.kind === 'video'))
const imageMaterials = computed(() => materials.value.filter((m) => m.kind === 'image'))
const statusType = (s) => ({ success: 'success', failed: 'danger', running: 'warning', queued: 'info' }[s] || 'info')
const hasExtra = (name) => (currentPlatform.value?.extra_fields || []).includes(name)

const selectPlatform = (id) => {
  form.platform = id
  form.accounts = []
  if (currentPlatform.value && !currentPlatform.value.supports_note && form.action === 'upload-note') {
    form.action = 'upload-video'
  }
  if (!currentPlatform.value?.supports_schedule) {
    form.schedule = ''
  }
}

watch(
  () => form.action,
  (action) => {
    if (action === 'upload-video') form.image_ids = []
    else {
      form.file_id = ''
      form.thumbnail_id = ''
    }
  }
)

const resetForm = () => {
  form.accounts = []
  form.action = 'upload-video'
  form.title = ''
  form.desc = ''
  form.tags = []
  form.schedule = ''
  form.file_id = ''
  form.image_ids = []
  form.thumbnail_id = ''
  form.thumbnail_landscape_id = ''
  form.thumbnail_portrait_id = ''
  form.tid = 21
  form.draft = false
  form.short_title = ''
  form.category = ''
  form.collection = ''
  form.declaration = ''
  form.product_link = ''
  form.product_title = ''
  form.bgm = ''
  form.headless = true
  form.debug = false
}

const applyQuery = () => {
  const q = route.query
  if (q.platform && platforms.value.find((p) => p.id === q.platform)) {
    form.platform = String(q.platform)
  }
  if (q.action === 'upload-note' || q.action === 'upload-video') form.action = q.action
  if (q.file_id) {
    form.action = 'upload-video'
    form.file_id = String(q.file_id)
  }
  if (q.image_id) {
    form.action = 'upload-note'
    form.image_ids = [String(q.image_id)]
  }
  if (q.account) {
    form.accounts = [String(q.account)]
  }
}

const loadMeta = async () => {
  const [p, a, m] = await Promise.all([
    accountApi.getPlatforms(),
    accountApi.getAccounts(false),
    materialApi.getAllMaterials()
  ])
  platforms.value = p.data || []
  accounts.value = a.data || []
  materials.value = m.data || []
  if (platforms.value.length && !platforms.value.find((x) => x.id === form.platform)) {
    form.platform = platforms.value[0].id
  }
}

const loadJobs = async () => {
  const res = await jobsApi.list(20)
  jobs.value = res.data || []
}

const goJob = (row) => {
  router.push({ path: '/jobs', query: { id: row.id } })
}

const submit = async () => {
  if (!form.accounts.length || !form.title) {
    ElMessage.warning('请选择账号并填写标题')
    return
  }
  if (!platformAccounts.value.length) {
    ElMessage.warning('请先登录账号')
    return
  }
  if (form.action === 'upload-video' && !form.file_id) {
    ElMessage.warning('请选择视频素材')
    return
  }
  if (form.action === 'upload-note' && !form.image_ids.length) {
    ElMessage.warning('请选择图片素材')
    return
  }
  if (hasExtra('tid') && !form.tid) {
    ElMessage.warning('请填写 B 站 tid')
    return
  }

  submitting.value = true
  try {
    const res = await jobsApi.publish({
      platform: form.platform,
      action: form.action,
      accounts: form.accounts,
      account: form.accounts[0],
      title: form.title,
      desc: form.desc,
      note: form.desc,
      tags: form.tags,
      schedule: currentPlatform.value?.supports_schedule ? form.schedule || null : null,
      file_id: form.action === 'upload-video' ? form.file_id : null,
      image_ids: form.action === 'upload-note' ? form.image_ids : [],
      thumbnail_id: form.action === 'upload-video' ? form.thumbnail_id || null : null,
      thumbnail_landscape_id:
        form.action === 'upload-video' && hasExtra('thumbnail_landscape')
          ? form.thumbnail_landscape_id || null
          : null,
      thumbnail_portrait_id:
        form.action === 'upload-video' && hasExtra('thumbnail_portrait')
          ? form.thumbnail_portrait_id || null
          : null,
      tid: hasExtra('tid') ? form.tid : null,
      draft: hasExtra('draft') ? form.draft : false,
      short_title: hasExtra('short_title') ? form.short_title || null : null,
      category: hasExtra('category') ? form.category || null : null,
      collection: hasExtra('collection') ? form.collection || null : null,
      declaration: hasExtra('declaration') ? form.declaration || null : null,
      product_link: hasExtra('product_link') ? form.product_link || null : null,
      product_title: hasExtra('product_title') ? form.product_title || null : null,
      bgm: form.action === 'upload-note' && form.platform === 'douyin' ? form.bgm || null : null,
      headless: form.headless,
      debug: form.debug,
      check_cookie: true
    })
    const queued = res.data?.queued_count || res.data?.jobs?.length || 1
    const failed = res.data?.error_count || 0
    if (failed) {
      ElMessage.warning(`已入队 ${queued} 个任务，${failed} 个账号校验失败`)
    } else {
      ElMessage.success(`已入队 ${queued} 个发布任务`)
    }
    const jobId = res.data?.id || res.data?.jobs?.[0]?.id
    if (jobId) {
      router.push({ path: '/jobs', query: { id: jobId } })
    } else {
      await loadJobs()
    }
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  await loadMeta()
  applyQuery()
  await loadJobs()
  pollTimer = setInterval(() => {
    if (document.hidden) return
    if (jobs.value.some((j) => j.status === 'queued' || j.status === 'running')) {
      loadJobs()
    }
  }, 5000)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<style scoped lang="scss">
.tip { margin-bottom: 4px; }
.layout-2 {
  display: grid;
  grid-template-columns: 1.1fr 0.9fr;
  gap: 14px;
}
@media (max-width: 1100px) {
  .layout-2 { grid-template-columns: 1fr; }
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 18px 0;
  h3 { margin: 0; font-size: 15px; }
}
.platform-cards {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  width: 100%;
}
@media (max-width: 900px) {
  .platform-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
.platform-card {
  text-align: left;
  border: 1px solid #e2e8f0;
  background: #fff;
  border-radius: 12px;
  padding: 12px;
  cursor: pointer;
  strong { display: block; margin-bottom: 4px; }
  span { color: #64748b; font-size: 12px; }
  &.active {
    border-color: rgba(13, 148, 136, 0.45);
    background: rgba(13, 148, 136, 0.08);
    box-shadow: inset 0 0 0 1px rgba(13, 148, 136, 0.2);
  }
}
.field-hint {
  margin-top: 6px;
  color: #64748b;
  font-size: 12px;
}
</style>

<template>
  <div class="page">
    <PageHeader :title="pageTitle" :desc="pageDesc">
      <template #actions>
        <el-button @click="router.push(`/promotion/${form.platform}/campaign`)">
          <el-icon class="btn-icon"><List /></el-icon>
          查看发布任务
        </el-button>
        <el-button type="primary" :loading="submitting" @click="submit">
          <el-icon class="btn-icon"><Promotion /></el-icon>
          提交发布
        </el-button>
      </template>
    </PageHeader>

    <div v-if="!platformAccounts.length" class="hint-banner is-warning">
      <el-icon><WarningFilled /></el-icon>
      <span>
        当前平台还没有可用账号，
        <el-link type="primary" underline="never" @click="$router.push('/management/accounts')">
          去账号管理登录
        </el-link>
      </span>
    </div>

    <div class="publish-grid">
      <!-- 表单 -->
      <div class="form-col">
        <SectionCard title="发布表单" :icon="EditPen">
          <el-form label-position="top" class="publish-form">
            <!-- 目标 -->
            <p class="group-label">目标与账号</p>
            <div v-if="platform" class="locked-channel">
              <span class="lc-name">{{ channelName(platform) }}</span>
              <span class="cell-sub">渠道已由左侧导航确定</span>
            </div>
            <el-form-item v-else label="平台">
              <div class="platform-pick">
                <button
                  v-for="p in platforms"
                  :key="p.id"
                  type="button"
                  class="pick"
                  :class="{ active: form.platform === p.id }"
                  @click="selectPlatform(p.id)"
                >
                  <el-icon v-if="form.platform === p.id" class="pick-check">
                    <CircleCheckFilled />
                  </el-icon>
                  <span class="pick-name">{{ p.name }}</span>
                  <span class="pick-meta">{{ p.supports_note ? '视频·图文' : '仅视频' }}</span>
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
                <el-option
                  v-for="a in platformAccounts"
                  :key="a.account"
                  :label="a.account"
                  :value="a.account"
                />
              </el-select>
              <div class="field-hint">已选 {{ form.accounts.length }} 个账号，将各入队 1 个任务</div>
            </el-form-item>

            <div class="form-divider" />

            <!-- 内容 -->
            <p class="group-label">内容</p>
            <div class="frow">
              <el-form-item label="类型">
                <el-radio-group v-model="form.action">
                  <el-radio-button value="upload-video">视频</el-radio-button>
                  <el-radio-button
                    value="upload-note"
                    :disabled="Boolean(currentPlatform) && !currentPlatform.supports_note"
                  >
                    图文
                  </el-radio-button>
                </el-radio-group>
              </el-form-item>

              <el-form-item v-if="currentPlatform?.supports_schedule" label="定时发布">
                <el-date-picker
                  v-model="form.schedule"
                  type="datetime"
                  value-format="YYYY-MM-DD HH:mm"
                  format="YYYY-MM-DD HH:mm"
                  placeholder="可选，留空立即发布"
                  style="width: 100%"
                />
              </el-form-item>
            </div>

            <el-form-item label="标题" required>
              <el-input
                v-model="form.title"
                maxlength="80"
                show-word-limit
                placeholder="填写发布标题"
              />
            </el-form-item>

            <el-form-item :label="form.action === 'upload-note' ? '正文' : '简介'">
              <el-input v-model="form.desc" type="textarea" :rows="3" placeholder="可选" />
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

            <div class="form-divider" />

            <!-- 素材 -->
            <p class="group-label">素材</p>
            <template v-if="form.action === 'upload-video'">
              <div class="frow">
                <el-form-item label="视频素材" required>
                  <el-select v-model="form.file_id" filterable style="width: 100%" placeholder="选择视频素材">
                    <el-option v-for="m in videoMaterials" :key="m.id" :label="m.name" :value="m.id" />
                  </el-select>
                </el-form-item>

                <el-form-item label="封面图（可选）">
                  <el-select
                    v-model="form.thumbnail_id"
                    clearable
                    filterable
                    style="width: 100%"
                    placeholder="选用图片素材作封面"
                  >
                    <el-option v-for="m in imageMaterials" :key="m.id" :label="m.name" :value="m.id" />
                  </el-select>
                </el-form-item>
              </div>

              <el-form-item v-if="hasExtra('thumbnail_landscape')" label="横版封面">
                <el-select
                  v-model="form.thumbnail_landscape_id"
                  clearable
                  filterable
                  style="width: 100%"
                >
                  <el-option v-for="m in imageMaterials" :key="m.id" :label="m.name" :value="m.id" />
                </el-select>
              </el-form-item>

              <el-form-item v-if="hasExtra('thumbnail_portrait')" label="竖版封面">
                <el-select
                  v-model="form.thumbnail_portrait_id"
                  clearable
                  filterable
                  style="width: 100%"
                >
                  <el-option v-for="m in imageMaterials" :key="m.id" :label="m.name" :value="m.id" />
                </el-select>
              </el-form-item>
            </template>

            <template v-else>
              <div class="frow">
                <el-form-item label="图片素材" required>
                  <el-select v-model="form.image_ids" multiple filterable style="width: 100%" placeholder="可多选">
                    <el-option v-for="m in imageMaterials" :key="m.id" :label="m.name" :value="m.id" />
                  </el-select>
                </el-form-item>

                <el-form-item v-if="form.platform === 'douyin'" label="BGM">
                  <el-input v-model="form.bgm" placeholder="搜索选用的音乐名，可空" />
                </el-form-item>
              </div>
            </template>

            <!-- 平台扩展字段 -->
            <template v-if="extraFieldVisible">
              <div class="form-divider" />
              <p class="group-label">{{ currentPlatform?.name }} · 平台专属</p>

              <div class="frow">
                <el-form-item v-if="hasExtra('tid')" label="B站分区 tid" required>
                <el-input-number
                  v-model="form.tid"
                  :min="1"
                  controls-position="right"
                  style="width: 100%"
                />
                <div class="field-hint">
                  常用示例：21 日常 / 160 生活 / 228 人文历史（以 B 站实际分区为准）
                </div>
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

              <el-form-item v-if="hasExtra('content_type')" label="内容类型">
                <el-select v-model="form.content_type" clearable placeholder="不设置">
                  <el-option label="原创" value="原创" />
                  <el-option label="二创" value="二创" />
                </el-select>
              </el-form-item>

              <el-form-item v-if="hasExtra('declaration')" label="自主声明">
                <el-input v-if="form.platform === 'douyin'" v-model="form.declaration" placeholder="抖音声明选项原文，可空" />
                <el-select v-else v-model="form.declaration" clearable placeholder="不设置">
                  <el-option v-for="option in declarationOptions" :key="option" :label="option" :value="option" />
                </el-select>
              </el-form-item>

              <el-form-item v-if="hasExtra('product_link')" label="商品链接">
                <el-input v-model="form.product_link" placeholder="可选" />
              </el-form-item>

              <el-form-item v-if="hasExtra('product_title')" label="商品标题">
                <el-input v-model="form.product_title" placeholder="可选" />
              </el-form-item>

                <el-form-item v-if="hasExtra('draft')" label="存为草稿">
                  <el-switch v-model="form.draft" />
                </el-form-item>
              </div>
            </template>

            <div class="form-divider" />

            <!-- 高级 -->
            <p class="group-label">高级</p>
            <div class="switch-row">
              <div class="switch-item">
                <div class="switch-meta">
                  <strong>无头模式</strong>
                  <span>关闭后弹出浏览器，便于排障</span>
                </div>
                <el-switch v-model="form.headless" />
              </div>
              <div class="switch-item">
                <div class="switch-meta">
                  <strong>Debug</strong>
                  <span>输出更详细的执行日志</span>
                </div>
                <el-switch v-model="form.debug" />
              </div>
            </div>

            <div class="form-actions">
              <el-button type="primary" :loading="submitting" @click="submit">
                提交发布任务
              </el-button>
              <el-button @click="resetForm">重置</el-button>
            </div>
          </el-form>
        </SectionCard>
      </div>

      <!-- 侧栏 -->
      <div class="side-col">
        <SectionCard title="最近任务" :icon="Tickets" :padded="false">
          <template #extra>
            <el-button link type="primary" @click="loadJobs">刷新</el-button>
          </template>
          <el-table :data="jobs" size="small" max-height="520" @row-click="goJob" class="job-table">
            <el-table-column label="平台" width="88">
              <template #default="{ row }">
                <span class="platform-cell">{{ platformName(row.payload?.platform) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="标题" min-width="110" show-overflow-tooltip>
              <template #default="{ row }">{{ row.payload?.title || '-' }}</template>
            </el-table-column>
            <el-table-column label="状态" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="statusType(row.status)">{{ statusLabel(row.status) }}</el-tag>
              </template>
            </el-table-column>
          </el-table>
        </SectionCard>

        <SectionCard title="提交前检查" :icon="CircleCheck">
          <ul class="check-list">
            <li :class="{ done: form.accounts.length }">
              <el-icon><component :is="form.accounts.length ? CircleCheckFilled : CircleClose" /></el-icon>
              已选择 {{ form.accounts.length }} 个账号
            </li>
            <li :class="{ done: form.title }">
              <el-icon><component :is="form.title ? CircleCheckFilled : CircleClose" /></el-icon>
              标题已填写
            </li>
            <li :class="{ done: hasMaterial }">
              <el-icon><component :is="hasMaterial ? CircleCheckFilled : CircleClose" /></el-icon>
              {{ form.action === 'upload-video' ? '已选择视频素材' : '已选择图片素材' }}
            </li>
            <li :class="{ done: currentPlatform?.supports_schedule ? !!form.schedule : true }">
              <el-icon>
                <component
                  :is="currentPlatform?.supports_schedule && !form.schedule ? CircleClose : CircleCheckFilled"
                />
              </el-icon>
              {{ currentPlatform?.supports_schedule ? (form.schedule ? '定时已设置' : '未设定时（立即发布）') : '该平台不支持定时' }}
            </li>
          </ul>
        </SectionCard>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  CircleCheck,
  CircleCheckFilled,
  CircleClose,
  EditPen,
  List,
  Promotion,
  Tickets,
  WarningFilled
} from '@element-plus/icons-vue'
import { accountApi } from '@/api/account'
import { materialApi } from '@/api/material'
import { jobsApi } from '@/api/jobs'
import { campaignsApi } from '@/api/campaigns'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'
import { channelName } from '@/config/channels'

const props = defineProps({
  platform: { type: String, default: '' }
})

const route = useRoute()
const router = useRouter()
const platforms = ref([])
const accounts = ref([])
const materials = ref([])
const jobs = ref([])
const submitting = ref(false)
let pollTimer = null

const form = reactive({
  platform: props.platform || 'douyin',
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
  content_type: '',
  product_link: '',
  product_title: '',
  bgm: '',
  headless: true,
  debug: false
})

const PLATFORM_NAMES = {
  douyin: '抖音',
  kuaishou: '快手',
  xiaohongshu: '小红书',
  tencent: '视频号',
  bilibili: 'B站',
  weibo: '微博',
  baijiahao: '百家号',
  alipay: '支付宝生活号',
  hupu: '虎扑'
}

const STATUS = {
  success: { label: '成功', type: 'success' },
  failed: { label: '失败', type: 'danger' },
  running: { label: '执行中', type: 'warning' },
  queued: { label: '排队中', type: 'info' },
  cancelled: { label: '已取消', type: 'info' }
}

const pageTitle = computed(() =>
  props.platform ? `新建${channelName(props.platform)}发布` : '新建发布'
)
const pageDesc = computed(() => '选择账号与素材后入队；提交前会校验 cookie 与素材')

const currentPlatform = computed(() => platforms.value.find((p) => p.id === form.platform))
const platformAccounts = computed(() => accounts.value.filter((a) => a.platform === form.platform))
const videoMaterials = computed(() => materials.value.filter((m) => m.kind === 'video'))
const imageMaterials = computed(() => materials.value.filter((m) => m.kind === 'image'))

const platformName = (id) => PLATFORM_NAMES[id] || id || '-'
const statusType = (s) => STATUS[s]?.type || 'info'
const statusLabel = (s) => STATUS[s]?.label || s
const hasExtra = (name) => (currentPlatform.value?.extra_fields || []).includes(name)
const declarationOptions = computed(() => ({
  baijiahao: ['含AI生成内容'],
  alipay: ['内容由AI生成'],
  weibo: ['含AI生成内容']
})[form.platform] || [])

const extraFieldVisible = computed(() =>
  ['tid', 'short_title', 'category', 'collection', 'declaration', 'content_type', 'product_link', 'product_title', 'draft'].some(
    (f) => hasExtra(f)
  )
)

const hasMaterial = computed(() =>
  form.action === 'upload-video' ? !!form.file_id : form.image_ids.length > 0
)

const selectPlatform = (id) => {
  form.platform = id
  form.accounts = []
  form.declaration = ''
  form.content_type = ''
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
  form.content_type = ''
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
  router.push({ path: '/management/jobs', query: { id: row.id } })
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
    const res = await campaignsApi.create({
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
      content_type: hasExtra('content_type') ? form.content_type || null : null,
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
      ElMessage.warning(`已创建计划，入队 ${queued} 个任务，${failed} 个账号校验失败`)
    } else {
      ElMessage.success(`已创建发布批次，入队 ${queued} 个任务`)
    }
    const campaignId = res.data?.id
    if (campaignId) {
      router.push(`/promotion/${form.platform}/campaign/${campaignId}`)
    } else {
      await loadJobs()
    }
  } finally {
    submitting.value = false
  }
}

watch(
  () => props.platform,
  (val) => {
    if (val) {
      form.platform = val
      form.accounts = []
      applyQuery()
    }
  }
)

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

<style scoped>
.locked-channel {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 14px;
  padding: 8px 12px;
  border: 1px solid var(--sau-primary-border);
  border-radius: var(--sau-radius-md);
  background: var(--sau-primary-soft);
}

.lc-name {
  font-size: var(--sau-fs-body);
  font-weight: 600;
  color: var(--sau-primary);
}

.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}

.publish-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(320px, 0.65fr);
  gap: var(--sau-space-4);
  align-items: start;
}

@media (max-width: 1180px) {
  .publish-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.form-col,
.side-col {
  display: flex;
  flex-direction: column;
  gap: var(--sau-space-4);
  min-width: 0;
}

.side-col {
  position: sticky;
  top: 0;
}

.group-label {
  margin: 0 0 10px;
  font-size: var(--sau-fs-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--sau-text-muted);
}

.form-divider {
  height: 1px;
  margin: 14px 0 16px;
  background: var(--sau-border-subtle);
}

.publish-form :deep(.el-form-item:last-of-type) {
  margin-bottom: 0;
}

/* 两列字段行 */
.frow {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  column-gap: 16px;
}

@media (max-width: 760px) {
  .frow {
    grid-template-columns: minmax(0, 1fr);
  }
}

/* 平台选择：紧凑 chip */
.platform-pick {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  width: 100%;
}

.pick {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 11px;
  border: 1px solid var(--sau-border);
  border-radius: var(--sau-radius-md);
  background: var(--sau-surface);
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease, box-shadow 0.15s ease;

  &:hover {
    border-color: var(--sau-border-strong);
    background: var(--sau-surface-muted);
  }

  &.active {
    border-color: var(--sau-primary);
    background: var(--sau-primary-soft);
    box-shadow: inset 0 0 0 1px var(--sau-primary);
  }

  &.active .pick-name {
    color: var(--sau-primary-ink);
  }

  &.active .pick-meta {
    color: var(--sau-primary);
  }
}

.pick-name {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--sau-text);
  white-space: nowrap;
}

.pick-meta {
  font-size: 10px;
  letter-spacing: 0.02em;
  color: var(--sau-text-muted);
  white-space: nowrap;
}

.pick-check {
  font-size: 13px;
  color: var(--sau-primary);
  margin-left: -2px;
}

.field-hint {
  margin-top: 5px;
  color: var(--sau-text-muted);
  font-size: var(--sau-fs-xs);
  line-height: 1.5;
}

/* 高级开关区 */
.switch-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 18px;
}

@media (max-width: 720px) {
  .switch-row {
    grid-template-columns: minmax(0, 1fr);
  }
}

.switch-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border: 1px solid var(--sau-border);
  border-radius: var(--sau-radius-md);
  background: var(--sau-surface-sunken);
}

.switch-meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;

  strong {
    font-size: var(--sau-fs-body);
    font-weight: 500;
    color: var(--sau-text);
  }

  span {
    font-size: var(--sau-fs-xs);
    color: var(--sau-text-muted);
  }
}

.form-actions {
  display: flex;
  gap: 8px;
  padding-top: 4px;
}

/* 侧栏 */
.job-table :deep(.el-table__row) {
  cursor: pointer;
}

.platform-cell {
  color: var(--sau-text-secondary);
  font-weight: 500;
}

.check-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.check-list li {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: var(--sau-fs-sm);
  color: var(--sau-text-muted);

  .el-icon {
    font-size: 14px;
    color: var(--sau-border-strong);
  }

  &.done {
    color: var(--sau-text-secondary);

    .el-icon {
      color: var(--sau-success);
    }
  }
}
</style>

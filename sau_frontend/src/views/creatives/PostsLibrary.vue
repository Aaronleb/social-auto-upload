<template>
  <div class="page">
    <PageHeader title="内容库" desc="保存视频或图文草稿，准备完成后选择目标平台与账号发布">
      <template #actions>
        <el-button :loading="loading" @click="load">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" @click="openCreate">
          <el-icon class="btn-icon"><Plus /></el-icon>
          新建内容
        </el-button>
      </template>
    </PageHeader>

    <SectionCard title="待发表 / 已发布" :icon="Document" :padded="false">
      <template #extra>
        <span class="cell-sub">共 {{ posts.length }} 篇</span>
      </template>

      <div class="toolbar">
        <div class="status-filter">
          <button
            v-for="opt in statusOptions"
            :key="opt.value"
            type="button"
            class="chip"
            :class="{ active: statusFilter === opt.value }"
            @click="setStatus(opt.value)"
          >
            {{ opt.label }}
          </button>
        </div>
      </div>

      <PageState :loading="loading && !posts.length" :empty="!posts.length">
        <template #empty>
          <EmptyState
            title="还没有内容"
            desc="先写好标题、素材和目标平台账号，保存为草稿，准备好再一键发布"
            :icon="Document"
          >
            <template #action>
              <el-button type="primary" size="small" @click="openCreate">新建内容</el-button>
            </template>
          </EmptyState>
        </template>

        <el-table :data="posts">
          <el-table-column label="标题" min-width="200" show-overflow-tooltip>
            <template #default="{ row }">
              <span class="post-title">{{ row.title || '-' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="90">
            <template #default="{ row }">
              <el-tag size="small" type="info">
                {{ row.action === 'upload-note' ? '图文' : '视频' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="目标" min-width="180">
            <template #default="{ row }">
              <div class="targets">
                <el-tag
                  v-for="t in row.targets || []"
                  :key="t.platform"
                  size="small"

                  class="target-tag"
                >
                  {{ platformName(t.platform) }} · {{ (t.accounts || []).length }} 号
                </el-tag>
                <span v-if="!(row.targets || []).length" class="cell-sub">未配置</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag size="small" :type="statusType(row.status)">{{ statusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="更新" width="160" class-name="time-cell">
            <template #default="{ row }">{{ row.updated_at || row.created_at }}</template>
          </el-table-column>
          <el-table-column label="操作" width="220" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
              <el-button
                link
                type="primary"
                size="small"
                :loading="publishingId === row.id"
                @click="publish(row)"
              >
                发布
              </el-button>
              <el-button link type="danger" size="small" @click="remove(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </PageState>
    </SectionCard>

    <el-drawer
      v-model="drawerOpen"
      :title="editingId ? '编辑内容' : '新建内容'"
      size="560px"
      destroy-on-close
    >
      <el-form label-position="top" class="draft-form">
        <el-form-item label="类型">
          <el-radio-group v-model="form.action">
            <el-radio-button value="upload-video">视频</el-radio-button>
            <el-radio-button value="upload-note">图文</el-radio-button>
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
            placeholder="回车添加"
          />
        </el-form-item>

        <el-form-item v-if="form.action === 'upload-video'" label="视频素材" required>
          <el-select v-model="form.file_id" filterable style="width: 100%" placeholder="选择视频">
            <el-option v-for="m in videoMaterials" :key="m.id" :label="m.name" :value="m.id" />
          </el-select>
        </el-form-item>

        <el-form-item v-else label="图片素材" required>
          <el-select v-model="form.image_ids" multiple filterable style="width: 100%">
            <el-option v-for="m in imageMaterials" :key="m.id" :label="m.name" :value="m.id" />
          </el-select>
        </el-form-item>

        <el-form-item v-if="form.action === 'upload-video'" label="封面（可选）">
          <el-select v-model="form.thumbnail_id" clearable filterable style="width: 100%">
            <el-option v-for="m in imageMaterials" :key="m.id" :label="m.name" :value="m.id" />
          </el-select>
        </el-form-item>

        <div class="form-divider" />
        <p class="group-label">发布目标（可多平台）</p>

        <div v-for="(t, idx) in form.targets" :key="idx" class="target-block">
          <div class="target-head">
            <el-select v-model="t.platform" style="width: 160px" @change="() => (t.accounts = [])">
              <el-option v-for="p in platforms" :key="p.id" :label="p.name" :value="p.id" />
            </el-select>
            <el-button link type="danger" @click="form.targets.splice(idx, 1)">移除</el-button>
          </div>
          <el-select
            v-model="t.accounts"
            multiple
            filterable
            collapse-tags
            style="width: 100%"
            placeholder="选择账号"
          >
            <el-option
              v-for="a in accountsOf(t.platform)"
              :key="a.account"
              :label="a.account"
              :value="a.account"
            />
          </el-select>
        </div>

        <el-button class="add-target" @click="addTarget">添加平台</el-button>

        <div class="form-divider" />
        <el-form-item label="无头浏览器">
          <el-switch v-model="form.headless" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="drawerOpen = false">取消</el-button>
        <el-button :loading="saving" @click="save(false)">保存草稿</el-button>
        <el-button type="primary" :loading="saving" @click="save(true)">保存并发布</el-button>
      </template>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Document, Plus, Refresh } from '@element-plus/icons-vue'
import { accountApi } from '@/api/account'
import { materialApi } from '@/api/material'
import { postsApi } from '@/api/posts'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'
import PageState from '@/components/PageState.vue'
import EmptyState from '@/components/EmptyState.vue'
import { channelName } from '@/config/channels'

const router = useRouter()
const loading = ref(false)
const saving = ref(false)
const publishingId = ref('')
const posts = ref([])
const platforms = ref([])
const accounts = ref([])
const materials = ref([])
const statusFilter = ref('draft')

const statusOptions = [
  { value: '', label: '全部' },
  { value: 'draft', label: '草稿' },
  { value: 'published', label: '已发布' },
  { value: 'partial', label: '部分成功' }
]

const setStatus = (value) => {
  if (statusFilter.value === value) return
  statusFilter.value = value
  load()
}
const drawerOpen = ref(false)
const editingId = ref('')

const form = reactive({
  action: 'upload-video',
  title: '',
  desc: '',
  tags: [],
  file_id: '',
  image_ids: [],
  thumbnail_id: '',
  targets: [{ platform: 'douyin', accounts: [] }],
  headless: true,
  debug: false
})

const videoMaterials = computed(() => materials.value.filter((m) => m.kind === 'video'))
const imageMaterials = computed(() => materials.value.filter((m) => m.kind === 'image'))

const platformName = (id) => channelName(id) || id
const statusLabel = (s) =>
  ({ draft: '草稿', publishing: '发布中', published: '已发布', partial: '部分成功' }[s] || s)
const statusType = (s) =>
  ({ draft: 'info', publishing: 'warning', published: 'success', partial: 'warning' }[s] || 'info')

const accountsOf = (platform) => accounts.value.filter((a) => a.platform === platform)

const resetForm = () => {
  editingId.value = ''
  form.action = 'upload-video'
  form.title = ''
  form.desc = ''
  form.tags = []
  form.file_id = ''
  form.image_ids = []
  form.thumbnail_id = ''
  form.targets = [{ platform: platforms.value[0]?.id || 'douyin', accounts: [] }]
  form.headless = true
  form.debug = false
}

const addTarget = () => {
  const used = new Set(form.targets.map((t) => t.platform))
  const next = platforms.value.find((p) => !used.has(p.id))
  form.targets.push({ platform: next?.id || 'douyin', accounts: [] })
}

const openCreate = () => {
  resetForm()
  drawerOpen.value = true
}

const openEdit = (row) => {
  editingId.value = row.id
  form.action = row.action || 'upload-video'
  form.title = row.title || ''
  form.desc = row.description || ''
  form.tags = [...(row.tags || [])]
  form.file_id = row.file_id || ''
  form.image_ids = [...(row.image_ids || [])]
  form.thumbnail_id = row.thumbnail_id || ''
  form.targets = (row.targets || []).map((t) => ({
    platform: t.platform,
    accounts: [...(t.accounts || [])]
  }))
  if (!form.targets.length) {
    form.targets = [{ platform: 'douyin', accounts: [] }]
  }
  form.headless = row.headless !== false
  form.debug = Boolean(row.debug)
  drawerOpen.value = true
}

const buildPayload = () => ({
  action: form.action,
  title: form.title,
  desc: form.desc,
  note: form.desc,
  tags: form.tags,
  targets: form.targets.filter((t) => t.platform),
  file_id: form.action === 'upload-video' ? form.file_id || null : null,
  image_ids: form.action === 'upload-note' ? form.image_ids : [],
  thumbnail_id: form.action === 'upload-video' ? form.thumbnail_id || null : null,
  headless: form.headless,
  debug: form.debug
})

const validateForm = () => {
  if (!form.title.trim()) {
    ElMessage.warning('请填写标题')
    return false
  }
  if (form.action === 'upload-video' && !form.file_id) {
    ElMessage.warning('请选择视频素材')
    return false
  }
  if (form.action === 'upload-note' && !form.image_ids.length) {
    ElMessage.warning('请选择图片素材')
    return false
  }
  return true
}

const load = async () => {
  loading.value = true
  try {
    const res = await postsApi.list({
      status: statusFilter.value || undefined,
      limit: 100
    })
    posts.value = res.data || []
  } finally {
    loading.value = false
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
}

const save = async (andPublish) => {
  if (!validateForm()) return
  saving.value = true
  try {
    const payload = buildPayload()
    let post
    if (editingId.value) {
      const res = await postsApi.update(editingId.value, payload)
      post = res.data
      ElMessage.success('已保存')
    } else {
      const res = await postsApi.create(payload)
      post = res.data
      editingId.value = post.id
      ElMessage.success('已创建草稿')
    }
    drawerOpen.value = false
    await load()
    if (andPublish && post?.id) {
      await publish(post)
    }
  } finally {
    saving.value = false
  }
}

const publish = async (row) => {
  if (!(row.targets || []).length) {
    ElMessage.warning('请先编辑并配置目标平台')
    openEdit(row)
    return
  }
  if ((row.targets || []).some((t) => !(t.accounts || []).length)) {
    ElMessage.warning('每个目标平台都需要选择账号')
    openEdit(row)
    return
  }
  publishingId.value = row.id
  try {
    const res = await postsApi.publish(row.id)
    const queued = res.data?.queued_count || 0
    const failed = res.data?.error_count || 0
    if (failed) {
      ElMessage.warning(`已入队 ${queued} 个任务，${failed} 个平台失败`)
    } else {
      ElMessage.success(`已入队 ${queued} 个发布任务`)
    }
    await load()
    const firstPlatform = row.targets?.[0]?.platform || 'summary'
    router.push(`/promotion/${firstPlatform}/campaign`)
  } finally {
    publishingId.value = ''
  }
}

const remove = async (row) => {
  await ElMessageBox.confirm(`删除内容「${row.title}」？`, '确认删除', { type: 'warning' })
  await postsApi.remove(row.id)
  ElMessage.success('已删除')
  await load()
}

onMounted(async () => {
  await loadMeta()
  await load()
})
</script>

<style scoped lang="scss">
.post-title {
  font-weight: 600;
}
.targets {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.target-tag {
  margin: 0;
}
.draft-form {
  padding-right: 8px;
}
.group-label {
  margin: 0 0 10px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--sau-text-muted, #64748b);
  text-transform: uppercase;
}
.form-divider {
  height: 1px;
  background: rgba(15, 23, 42, 0.06);
  margin: 8px 0 16px;
}
.target-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 12px;
  padding: 12px;
  border: 1px solid rgba(15, 23, 42, 0.06);
  border-radius: 12px;
  background: #f8fafc;
}
.target-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.add-target {
  width: 100%;
  margin-bottom: 12px;
}
.cell-sub {
  color: #94a3b8;
  font-size: 12px;
}
.btn-icon {
  margin-right: 4px;
}
</style>

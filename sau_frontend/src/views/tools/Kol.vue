<template>
  <div class="page">
    <PageHeader title="红人名单" desc="维护可采集的目标红人，后续用于抓取作品与文章">
      <template #actions>
        <el-button @click="goCapture">
          <el-icon class="btn-icon"><Link /></el-icon>
          去采集
        </el-button>
        <el-button :loading="loading" @click="refresh">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="primary" @click="openCreate">
          <el-icon class="btn-icon"><Plus /></el-icon>
          添加红人
        </el-button>
      </template>
    </PageHeader>

    <div class="hint-banner">
      <el-icon><InfoFilled /></el-icon>
      <span>{{ hint }}</span>
    </div>

    <SectionCard title="红人列表" :icon="User">
      <el-table :data="rows" empty-text="还没有红人，先添加一个主页">
        <el-table-column label="红人" min-width="180">
          <template #default="{ row }">
            <div class="kol-cell">
              <el-avatar v-if="row.avatar_url" :src="row.avatar_url" :size="28" />
              <el-avatar v-else :size="28">{{ (row.display_name || '?').slice(0, 1) }}</el-avatar>
              <div>
                <div>{{ row.display_name }}</div>
                <div class="muted">{{ row.profile_key }}</div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="主页 / 号" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            <a
              v-if="String(row.profile_url).startsWith('http')"
              class="item-link"
              :href="row.profile_url"
              target="_blank"
              rel="noreferrer"
            >
              {{ row.profile_url }}
            </a>
            <span v-else>{{ row.profile_url }}</span>
          </template>
        </el-table-column>
        <el-table-column label="标签" min-width="140">
          <template #default="{ row }">
            <el-tag v-for="tag in row.tags || []" :key="tag" size="small" class="tag-chip">{{ tag }}</el-tag>
            <span v-if="!(row.tags || []).length" class="muted">-</span>
          </template>
        </el-table-column>
        <el-table-column label="备注" min-width="160" show-overflow-tooltip prop="notes" />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.enabled ? 'success' : 'info'" size="small">
              {{ row.enabled ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="更新" min-width="160" prop="updated_at" />
        <el-table-column label="操作" width="260" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" :disabled="!row.enabled || !defaultAccount" @click="syncNow(row)">
              立即同步
            </el-button>
            <el-button link @click="goCaptureWith(row)">去采集</el-button>
            <el-button link @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </SectionCard>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑红人' : '添加红人'" width="520px" destroy-on-close>
      <el-form label-position="top">
        <el-form-item label="主页 / 小红书号 / 用户 ID" required>
          <el-input v-model="form.profile" clearable placeholder="主页链接、用户 ID、小红书号或昵称" />
        </el-form-item>
        <el-form-item label="显示名" required>
          <el-input v-model="form.display_name" clearable placeholder="列表里显示的名字" />
        </el-form-item>
        <el-form-item label="头像 URL">
          <el-input v-model="form.avatar_url" clearable placeholder="可选" />
        </el-form-item>
        <el-form-item label="标签">
          <el-input v-model="form.tagsText" clearable placeholder="多个标签用逗号分隔" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.notes" type="textarea" :rows="2" clearable />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="form.enabled" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { InfoFilled, Link, Plus, Refresh, User } from '@element-plus/icons-vue'
import { accountApi } from '@/api/account'
import { kolApi } from '@/api/kol'
import { CHANNEL_MAP } from '@/config/channels'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const saving = ref(false)
const rows = ref([])
const accounts = ref([])
const platforms = ref([])
const dialogVisible = ref(false)
const editingId = ref(null)
const form = reactive({
  profile: '',
  display_name: '',
  avatar_url: '',
  tagsText: '',
  notes: '',
  enabled: true
})

const platform = computed(() => {
  const id = String(route.params.platform || 'xiaohongshu')
  return CHANNEL_MAP[id] ? id : 'xiaohongshu'
})

const platformMeta = computed(() => platforms.value.find((item) => item.id === platform.value))
const hint = computed(
  () =>
    platformMeta.value?.profile_hint ||
    '添加红人主页后，可在采集页选用，或在这里直接同步作品列表。文章正文抓取后续再接。'
)
const defaultAccount = computed(() => {
  const list = accounts.value.filter((item) => item.platform === platform.value)
  return list[0]?.account || ''
})

const parseTags = (text) =>
  String(text || '')
    .replace(/，/g, ',')
    .split(',')
    .map((part) => part.trim())
    .filter(Boolean)

const resetForm = () => {
  form.profile = ''
  form.display_name = ''
  form.avatar_url = ''
  form.tagsText = ''
  form.notes = ''
  form.enabled = true
  editingId.value = null
}

const openCreate = () => {
  resetForm()
  dialogVisible.value = true
}

const openEdit = (row) => {
  editingId.value = row.id
  form.profile = row.profile_url
  form.display_name = row.display_name
  form.avatar_url = row.avatar_url || ''
  form.tagsText = (row.tags || []).join(',')
  form.notes = row.notes || ''
  form.enabled = Boolean(row.enabled)
  dialogVisible.value = true
}

const refresh = async () => {
  loading.value = true
  try {
    const [kolRes, accountRes, platformRes] = await Promise.all([
      kolApi.list({ platform: platform.value }),
      accountApi.getAccounts(false),
      kolApi.platforms().catch(() => ({ data: [] }))
    ])
    rows.value = kolRes.data || []
    accounts.value = accountRes.data || []
    platforms.value = platformRes.data || []
    const allowed = new Set(platforms.value.map((item) => item.id))
    if (platforms.value.length && !allowed.has(platform.value)) {
      await router.replace(`/tools/kol/${platforms.value[0].id}`)
    }
  } finally {
    loading.value = false
  }
}

const save = async () => {
  if (!form.profile.trim() || !form.display_name.trim()) {
    ElMessage.warning('请填写主页信息和显示名')
    return
  }
  saving.value = true
  try {
    const payload = {
      platform: platform.value,
      profile: form.profile.trim(),
      display_name: form.display_name.trim(),
      avatar_url: form.avatar_url.trim(),
      tags: parseTags(form.tagsText),
      notes: form.notes.trim(),
      enabled: form.enabled
    }
    if (editingId.value) {
      const { platform: _platform, ...body } = payload
      await kolApi.update(editingId.value, body)
      ElMessage.success('已更新')
    } else {
      await kolApi.create(payload)
      ElMessage.success('已添加')
    }
    dialogVisible.value = false
    await refresh()
  } catch {
    // interceptor shows error
  } finally {
    saving.value = false
  }
}

const remove = async (row) => {
  try {
    await ElMessageBox.confirm(`删除红人「${row.display_name}」？不影响已抓取的作品记录。`, '确认删除', {
      type: 'warning'
    })
  } catch {
    return
  }
  await kolApi.remove(row.id)
  ElMessage.success('已删除')
  await refresh()
}

const syncNow = async (row) => {
  if (!defaultAccount.value) {
    ElMessage.warning(`请先登录一个${CHANNEL_MAP[platform.value]?.name || ''}账号`)
    return
  }
  try {
    const res = await kolApi.sync(row.id, {
      account: defaultAccount.value,
      headless: true
    })
    ElMessage.success(res.msg || '同步完成')
  } catch {
    // interceptor
  }
}

const goCapture = () => {
  router.push({ path: `/tools/capture/${platform.value}` })
}

const goCaptureWith = (row) => {
  router.push({
    path: `/tools/capture/${platform.value}`,
    query: { profile: row.profile_url, kol: String(row.id) }
  })
}

watch(
  () => route.params.platform,
  async (raw) => {
    const id = String(raw || '')
    if (!CHANNEL_MAP[id]) {
      await router.replace('/tools/kol/xiaohongshu')
      return
    }
    await refresh()
  },
  { immediate: true }
)
</script>

<style scoped>
.btn-icon {
  margin-right: 4px;
}

.hint-banner {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  margin-bottom: var(--sau-space-4);
  padding: 10px 12px;
  border-radius: var(--sau-radius-md);
  background: var(--sau-surface-sunken);
  color: var(--sau-text-secondary);
  font-size: var(--sau-fs-sm);
  line-height: 1.6;
}

.kol-cell {
  display: flex;
  gap: 10px;
  align-items: center;
}

.muted {
  color: var(--sau-text-muted);
  font-size: var(--sau-fs-sm);
}

.tag-chip {
  margin-right: 4px;
  margin-bottom: 2px;
}

.item-link {
  color: var(--sau-primary);
  text-decoration: none;
}

.item-link:hover {
  text-decoration: underline;
}
</style>

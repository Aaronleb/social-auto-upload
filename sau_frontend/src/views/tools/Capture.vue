<template>
  <div class="page">
    <PageHeader title="数据采集" desc="用已登录账号，按平台抓取作品列表">
      <template #actions>
        <el-button :loading="loading" @click="refresh">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
      </template>
    </PageHeader>

    <div class="hint-banner">
      <el-icon><InfoFilled /></el-icon>
      <span>{{ hint }}</span>
    </div>

    <section class="panel">
      <div class="filter-bar">
        <div class="filter-field">
          <label>登录账号</label>
          <el-select
            v-model="form.account"
            :placeholder="`选择已登录的${channelLabel}账号`"
            filterable
            class="w-190"
          >
            <el-option
              v-for="item in platformAccounts"
              :key="item.account"
              :label="item.account"
              :value="item.account"
            />
          </el-select>
        </div>
        <div v-if="supportsProfile" class="filter-field">
          <label>红人名单</label>
          <el-select
            v-model="selectedKolId"
            clearable
            filterable
            placeholder="从红人选择"
            class="w-190"
            @change="onKolPick"
          >
            <el-option
              v-for="item in enabledKols"
              :key="item.id"
              :label="item.display_name"
              :value="item.id"
            >
              <span>{{ item.display_name }}</span>
              <span class="option-sub">{{ item.profile_url }}</span>
            </el-option>
          </el-select>
        </div>
        <div v-if="supportsProfile" class="filter-field is-grow">
          <label>目标账号</label>
          <el-input
            v-model="form.profile"
            clearable
            placeholder="小红书号 / 昵称 / 用户 ID / 主页链接，留空抓当前账号"
            @input="selectedKolId = null"
          />
        </div>
        <div class="filter-field">
          <label>最低点赞</label>
          <el-input v-model="form.minLiked" clearable placeholder="不限" class="w-90" />
        </div>
        <div class="filter-field">
          <label>创建时间</label>
          <el-date-picker
            v-model="form.postedFrom"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="起"
            clearable
            class="w-130"
          />
          <span class="range-sep">–</span>
          <el-date-picker
            v-model="form.postedTo"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="止"
            clearable
            class="w-130"
          />
        </div>
        <div class="filter-field">
          <label>无头模式</label>
          <el-switch v-model="form.headless" />
        </div>
        <div class="filter-end">
          <el-button type="primary" :loading="syncing" :disabled="!form.account" @click="sync">
            开始抓取
          </el-button>
        </div>
      </div>
    </section>

    <SectionCard title="已抓取的来源" :icon="User">
      <el-table :data="sources" empty-text="这个平台还没有抓取记录">
        <el-table-column label="作者" min-width="120">
          <template #default="{ row }">{{ row.author || row.target_id }}</template>
        </el-table-column>
        <el-table-column label="来源" min-width="180" prop="target_id">
          <template #default="{ row }">{{ row.target_id === 'self' ? '本账号' : row.target_id }}</template>
        </el-table-column>
        <el-table-column label="条数" width="80" prop="item_count" />
        <el-table-column label="上次结果" min-width="220">
          <template #default="{ row }">{{ row.last_message || row.last_status || '-' }}</template>
        </el-table-column>
        <el-table-column label="时间" min-width="160" prop="last_synced_at" />
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="showSource(row)">查看</el-button>
            <el-button link @click="resync(row)">再抓一次</el-button>
            <el-button link type="danger" @click="remove(row)">移除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </SectionCard>

    <SectionCard :title="worksTitle" :icon="Notebook">
      <el-table :data="visibleItems" :empty-text="items.length ? '没有符合筛选条件的作品' : '抓取之后，作品会出现在这里'">
        <el-table-column label="标题" min-width="220">
          <template #default="{ row }">
            <a v-if="row.item_url" class="item-link" :href="row.item_url" target="_blank" rel="noreferrer">
              {{ row.title || '无标题' }}
            </a>
            <span v-else>{{ row.title || '无标题' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="类型" width="90" prop="item_type" />
        <el-table-column label="赞" width="76" align="right" class-name="num" label-class-name="num" prop="liked_count" />
        <el-table-column label="藏" width="76" align="right" class-name="num" label-class-name="num" prop="collected_count" />
        <el-table-column label="评" width="76" align="right" class-name="num" label-class-name="num" prop="comment_count" />
        <el-table-column label="转发" width="76" align="right" class-name="num" label-class-name="num" prop="share_count" />
        <el-table-column label="作者" min-width="120" prop="author" />
        <el-table-column label="创建时间" min-width="150" prop="posted_at" class-name="time-cell" />
        <el-table-column label="简介" min-width="240" show-overflow-tooltip prop="desc" />
      </el-table>
    </SectionCard>
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { InfoFilled, Notebook, Refresh, User } from '@element-plus/icons-vue'
import { accountApi } from '@/api/account'
import { captureApi } from '@/api/capture'
import { kolApi } from '@/api/kol'
import { CHANNEL_MAP } from '@/config/channels'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const syncing = ref(false)
const accounts = ref([])
const sources = ref([])
const items = ref([])
const specs = ref([])
const kols = ref([])
const selectedKolId = ref(null)
const activeTarget = ref('')
const form = reactive({
  account: '',
  profile: '',
  headless: true,
  minLiked: '',
  postedFrom: '',
  postedTo: ''
})

const platform = computed(() => {
  const id = String(route.params.platform || 'xiaohongshu')
  return CHANNEL_MAP[id] ? id : 'xiaohongshu'
})

const spec = computed(() => specs.value.find((item) => item.id === platform.value))
const supportsProfile = computed(() =>
  spec.value ? Boolean(spec.value.supports_profile) : platform.value === 'xiaohongshu'
)
const hint = computed(
  () =>
    spec.value?.profile_hint ||
    (platform.value === 'xiaohongshu'
      ? '填写小红书号、昵称、用户 ID 或主页链接后点开始抓取。可按最低点赞和创建时间筛选。留空则抓当前登录账号的笔记'
      : '用已登录 Cookie 打开创作者后台，读取作品列表的第一页。只保存标题、封面和互动数。')
)
const channelLabel = computed(() => CHANNEL_MAP[platform.value]?.name || '')
const platformAccounts = computed(() => accounts.value.filter((item) => item.platform === platform.value))
const enabledKols = computed(() => kols.value.filter((item) => item.enabled))

const minLikedNumber = computed(() => {
  const text = String(form.minLiked ?? '').trim()
  if (!text) return null
  return /^\d+$/.test(text) ? Number(text) : Number.NaN
})

const visibleItems = computed(() =>
  items.value.filter((row) => {
    if (Number.isFinite(minLikedNumber.value) && Number(row.liked_count || 0) < minLikedNumber.value) return false
    const posted = String(row.posted_at || '')
    if (form.postedFrom && (!posted || posted < form.postedFrom)) return false
    if (form.postedTo && (!posted || posted.slice(0, 10) > form.postedTo)) return false
    return true
  })
)

const worksTitle = computed(() => {
  if (!items.value.length) return '作品'
  return `作品（${visibleItems.value.length} / ${items.value.length}）`
})

const filterPayload = () => {
  if (Number.isNaN(minLikedNumber.value)) {
    throw new Error('最低点赞请填写非负整数')
  }
  if (form.postedFrom && form.postedTo && form.postedFrom > form.postedTo) {
    throw new Error('创建时间的开始不能晚于结束')
  }
  return {
    min_liked: minLikedNumber.value,
    posted_from: form.postedFrom || '',
    posted_to: form.postedTo || ''
  }
}

const applyQueryProfile = () => {
  const profile = String(route.query.profile || '').trim()
  const kolId = Number(route.query.kol || 0)
  if (profile) form.profile = profile
  if (kolId && enabledKols.value.some((item) => item.id === kolId)) {
    selectedKolId.value = kolId
  }
}

const onKolPick = (id) => {
  if (!id) return
  const hit = enabledKols.value.find((item) => item.id === id)
  if (hit) form.profile = hit.profile_url
}

const refresh = async () => {
  loading.value = true
  try {
    const [accountRes, sourceRes, platformRes] = await Promise.all([
      accountApi.getAccounts(false),
      captureApi.sources({ platform: platform.value }),
      captureApi.platforms().catch(() => ({ data: [] }))
    ])
    accounts.value = accountRes.data || []
    sources.value = sourceRes.data || []
    if (platformRes.data?.length) specs.value = platformRes.data
    if (supportsProfile.value) {
      const kolRes = await kolApi.list({ platform: platform.value, enabled: true }).catch(() => ({ data: [] }))
      kols.value = kolRes.data || []
    } else {
      kols.value = []
      selectedKolId.value = null
    }
    const current = platformAccounts.value
    if (!current.some((item) => item.account === form.account)) {
      form.account = current.length === 1 ? current[0].account : ''
    }
    applyQueryProfile()
    await loadItems()
  } finally {
    loading.value = false
  }
}

const loadItems = async () => {
  const res = await captureApi.items({
    platform: platform.value,
    account: form.account || undefined,
    target_id: activeTarget.value || undefined,
    limit: 100
  })
  items.value = res.data || []
}

const sync = async () => {
  if (!form.account) return
  let filters
  try {
    filters = filterPayload()
  } catch (error) {
    ElMessage.warning(error.message)
    return
  }
  syncing.value = true
  try {
    const res = await captureApi.sync({
      platform: platform.value,
      account: form.account,
      profile: supportsProfile.value ? form.profile.trim() : '',
      headless: form.headless,
      ...filters
    })
    activeTarget.value = res.data?.target_id || ''
    ElMessage.success(res.msg || '抓取完成')
    const sourceRes = await captureApi.sources({
      platform: platform.value,
      account: form.account
    })
    sources.value = sourceRes.data || []
    await loadItems()
  } catch {
    // 请求拦截器已经提示原因
  } finally {
    syncing.value = false
  }
}

const showSource = async (row) => {
  form.account = row.viewer_account
  form.profile = row.target_id === 'self' ? '' : row.profile_url
  activeTarget.value = row.target_id
  await loadItems()
}

const resync = async (row) => {
  form.account = row.viewer_account
  form.profile = row.target_id === 'self' ? '' : row.profile_url
  await sync()
}

const remove = async (row) => {
  const name = row.author || (row.target_id === 'self' ? '本账号' : row.target_id)
  try {
    await ElMessageBox.confirm(`移除「${name}」及其已保存的作品？`, '确认移除', { type: 'warning' })
  } catch {
    return
  }
  await captureApi.remove(row.platform, row.viewer_account, row.target_id)
  if (activeTarget.value === row.target_id) activeTarget.value = ''
  ElMessage.success('已移除')
  await refresh()
}

watch(
  () => route.params.platform,
  async (raw) => {
    const id = String(raw || '')
    if (!CHANNEL_MAP[id]) {
      await router.replace('/tools/capture/xiaohongshu')
      return
    }
    form.profile = ''
    selectedKolId.value = null
    activeTarget.value = ''
    items.value = []
    kols.value = []
    await refresh()
  },
  { immediate: true }
)
</script>

<style scoped>
.btn-icon {
  margin-right: 5px;
  font-size: 14px;
}

.w-90 {
  width: 90px;
}

.w-130 {
  width: 130px;
}

.w-190 {
  width: 190px;
}

.filter-field.is-grow {
  flex: 1 1 300px;
  max-width: 460px;
}

.range-sep {
  color: var(--sau-text-muted);
  font-size: var(--sau-fs-sm);
  flex-shrink: 0;
}

.item-link {
  color: var(--sau-primary);
  text-decoration: none;
}

.item-link:hover {
  text-decoration: underline;
}

.option-sub {
  float: right;
  margin-left: 12px;
  color: var(--sau-text-muted);
  font-size: var(--sau-fs-sm);
}
</style>

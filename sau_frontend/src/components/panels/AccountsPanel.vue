<template>
  <div class="page">
    <PageHeader :title="pageTitle" :desc="pageDesc">
      <template #actions>
        <el-button @click="refresh(false)" :loading="loading">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button :loading="validating" @click="refresh(true)">校验全部</el-button>
        <el-button type="primary" @click="openLogin()">
          <el-icon class="btn-icon"><Plus /></el-icon>
          添加 / 登录
        </el-button>
      </template>
    </PageHeader>

    <div v-if="bilibiliTip" class="hint-banner">
      <el-icon><InfoFilled /></el-icon>
      <span>
        B 站账号请在终端执行 <code class="mono">sau bilibili login --account &lt;别名&gt;</code>，完成后点刷新即可用于发布。
      </span>
    </div>

    <SectionCard title="账号列表" :icon="User" :padded="false">
      <template #extra>
        <span class="cell-sub">共 {{ filtered.length }} / {{ accounts.length }} 个账号</span>
      </template>

      <div class="toolbar">
        <div v-if="!platform && !hidePlatformFilter" class="platform-filter">
          <button
            type="button"
            class="chip"
            :class="{ active: platformFilter === 'all' }"
            @click="platformFilter = 'all'"
          >
            全部
          </button>
          <button
            v-for="p in platforms"
            :key="p.id"
            type="button"
            class="chip"
            :class="{ active: platformFilter === p.id }"
            @click="platformFilter = p.id"
          >
            {{ p.name }}
          </button>
        </div>
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索账号别名"
          class="search"
          :prefix-icon="Search"
        />
      </div>

      <PageState :loading="loading" :empty="!filtered.length">
        <template #empty>
          <EmptyState
            title="还没有账号"
            desc="扫码登录后，cookie 会写入本地并自动出现在这里"
            :icon="User"
          >
            <template #action>
              <el-button type="primary" size="small" @click="openLogin()">去登录</el-button>
            </template>
          </EmptyState>
        </template>

        <el-table :data="filtered">
          <el-table-column label="账号" min-width="180">
            <template #default="{ row }">
              <div class="account-cell">
                <span class="avatar">{{ (row.account || '?').slice(0, 1).toUpperCase() }}</span>
                <div class="account-meta">
                  <strong>{{ row.account }}</strong>
                  <span class="cell-sub">{{ row.path ? 'cookie 已写入' : '无 cookie' }}</span>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="平台" width="140">
            <template #default="{ row }">
              <span class="platform-cell">{{ row.platform_name }}</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="110">
            <template #default="{ row }">
              <el-tag :type="statusType(row.status)" effect="plain">{{ statusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="Cookie 路径" min-width="260" show-overflow-tooltip>
            <template #default="{ row }">
              <span class="path-text">{{ row.path }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="230" fixed="right">
            <template #default="{ row }">
              <div class="table-actions">
                <el-button link type="primary" size="small" @click="checkOne(row)">校验</el-button>
                <el-button link type="primary" size="small" @click="openLogin(row)">
                  {{ row.web_login === false ? 'CLI 说明' : '重新登录' }}
                </el-button>
                <el-button link type="danger" size="small" @click="remove(row)">删除</el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </PageState>
    </SectionCard>

    <el-dialog
      v-model="loginVisible"
      :title="cliOnly ? 'CLI 登录说明' : '扫码登录'"
      width="480px"
      :close-on-click-modal="false"
      @closed="stopLogin"
    >
      <template v-if="cliOnly">
        <p class="dialog-p">该平台不支持网页扫码，请在本机终端执行：</p>
        <pre class="cli mono">sau {{ loginForm.platform }} login --account {{ loginForm.account || '&lt;别名&gt;' }}</pre>
        <p class="dialog-p">完成后回到本页点击「刷新」。</p>
      </template>
      <template v-else>
        <el-form label-width="88px">
          <el-form-item label="平台">
            <el-select v-model="loginForm.platform" style="width: 100%" :disabled="loginRunning">
              <el-option
                v-for="p in platforms"
                :key="p.id"
                :label="p.name + (p.web_login === false ? '（CLI）' : '')"
                :value="p.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="账号别名">
            <el-input v-model="loginForm.account" placeholder="例如 creator" :disabled="loginRunning" />
          </el-form-item>
          <el-form-item label="无头模式">
            <el-switch v-model="loginForm.headless" :disabled="loginRunning" />
            <span class="hint">关闭后将弹出浏览器窗口</span>
          </el-form-item>
        </el-form>
        <div v-if="qrcodeUrl || loginMessage" class="qrbox">
          <img v-if="qrcodeUrl" :src="qrcodeUrl" alt="登录二维码" />
          <p class="qr-msg">{{ loginMessage }}</p>
        </div>
      </template>
      <template #footer>
        <el-button @click="loginVisible = false">关闭</el-button>
        <el-button
          v-if="!cliOnly"
          type="primary"
          :loading="loginRunning"
          :disabled="loginRunning"
          @click="startLogin"
        >
          开始登录
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { InfoFilled, Plus, Refresh, Search, User } from '@element-plus/icons-vue'
import { accountApi } from '@/api/account'
import PageState from '@/components/PageState.vue'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import { channelName } from '@/config/channels'

const props = defineProps({
  platform: { type: String, default: '' },
  hidePlatformFilter: { type: Boolean, default: false }
})

const pageTitle = computed(() => (props.platform ? '账号' : '账号授权'))
const pageDesc = computed(() =>
  props.platform
    ? '该渠道的登录状态；登录写入 cookies/{platform}_{account}.json，与 CLI 共用'
    : '全部渠道账号总表，批量校验与重新授权'
)

const accounts = ref([])
const platforms = ref([])
const loading = ref(false)
const validating = ref(false)
const keyword = ref('')
const platformFilter = ref(props.platform || 'all')
const loginVisible = ref(false)
const loginRunning = ref(false)
const qrcodeUrl = ref('')
const loginMessage = ref('')
let eventSource = null

const loginForm = reactive({ platform: 'douyin', account: '', headless: true })

const currentPlatform = computed(() => platforms.value.find((p) => p.id === loginForm.platform))
const cliOnly = computed(() => currentPlatform.value?.web_login === false)
const bilibiliTip = computed(
  () => !props.platform || props.platform === 'bilibili'
    ? platforms.value.some((p) => p.id === 'bilibili')
    : false
)

const filtered = computed(() =>
  accounts.value.filter((a) => {
    if (platformFilter.value !== 'all' && a.platform !== platformFilter.value) return false
    if (keyword.value && !String(a.account).includes(keyword.value.trim())) return false
    return true
  })
)

const statusLabel = (s) =>
  ({ valid: '有效', invalid: '无效', missing: '缺失', unknown: '未校验' }[s] || s || '未校验')
const statusType = (s) =>
  ({ valid: 'success', invalid: 'danger', missing: 'danger', unknown: 'info' }[s] || 'info')

watch(
  () => props.platform,
  (val) => {
    platformFilter.value = val || 'all'
  }
)

watch(
  () => loginForm.platform,
  () => {
    if (cliOnly.value) stopLogin()
  }
)

const refresh = async (validate = false) => {
  loading.value = true
  if (validate) validating.value = true
  try {
    const res = await accountApi.getAccounts(validate)
    accounts.value = res.data || []
  } finally {
    loading.value = false
    validating.value = false
  }
}

const checkOne = async (row) => {
  const res = await accountApi.checkAccount(row.platform, row.account)
  row.status = res.data?.status || (res.data?.valid ? 'valid' : 'invalid')
  ElMessage.success(`${row.account}: ${statusLabel(row.status)}`)
}

const remove = async (row) => {
  await ElMessageBox.confirm(`删除 ${row.platform}/${row.account} 的 cookie？`, '确认', {
    type: 'warning'
  })
  await accountApi.deleteAccount(row.platform, row.account)
  ElMessage.success('已删除')
  await refresh(false)
}

const openLogin = (row) => {
  loginForm.platform =
    row?.platform ||
    props.platform ||
    platforms.value.find((p) => p.web_login !== false)?.id ||
    platforms.value[0]?.id ||
    'douyin'
  loginForm.account = row?.account || ''
  qrcodeUrl.value = ''
  loginMessage.value = ''
  loginVisible.value = true
}

const stopLogin = () => {
  if (eventSource) {
    eventSource.close()
    eventSource = null
  }
  loginRunning.value = false
}

const startLogin = () => {
  if (!loginForm.account.trim()) {
    ElMessage.warning('请填写账号别名')
    return
  }
  if (cliOnly.value) return
  stopLogin()
  loginRunning.value = true
  qrcodeUrl.value = ''
  loginMessage.value = '正在启动登录…'
  const url = accountApi.loginStreamUrl(
    loginForm.platform,
    loginForm.account.trim(),
    loginForm.headless
  )
  eventSource = new EventSource(url)
  eventSource.addEventListener('status', (e) => {
    loginMessage.value = JSON.parse(e.data).message || '登录中'
  })
  eventSource.addEventListener('qrcode', (e) => {
    const data = JSON.parse(e.data)
    qrcodeUrl.value = data.image_data_url || ''
    loginMessage.value = qrcodeUrl.value
      ? '请使用对应 App 扫码（约 5 分钟内有效）'
      : '未拿到二维码，请在浏览器窗口扫码'
  })
  eventSource.addEventListener('success', async (e) => {
    loginMessage.value = JSON.parse(e.data).message || '登录成功'
    ElMessage.success('登录成功')
    stopLogin()
    loginVisible.value = false
    await refresh(false)
  })
  eventSource.addEventListener('error', (e) => {
    try {
      loginMessage.value = JSON.parse(e.data).message || '登录失败'
      ElMessage.error(loginMessage.value)
    } catch {
      loginMessage.value = '登录连接异常'
    }
    stopLogin()
  })
  eventSource.onerror = () => {
    if (loginRunning.value) {
      loginMessage.value = 'SSE 连接中断（可能已取消或服务重启）'
      stopLogin()
    }
  }
}

watch(
  () => props.platform,
  (val) => {
    platformFilter.value = val || 'all'
    if (val) loginForm.platform = val
    refresh(false)
  }
)

onMounted(async () => {
  const res = await accountApi.getPlatforms()
  platforms.value = res.data || []
  if (platforms.value.length) {
    loginForm.platform =
      props.platform ||
      platforms.value.find((p) => p.web_login !== false)?.id ||
      platforms.value[0].id
  }
  if (props.platform) platformFilter.value = props.platform
  await refresh(false)
})
</script>

<style scoped>
.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 8px 12px;
  border-bottom: 1px solid var(--sau-border-subtle);
}

.platform-filter {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.chip {
  height: 24px;
  padding: 0 8px;
  border: 1px solid var(--sau-border);
  border-radius: var(--sau-radius-pill);
  background: var(--sau-surface);
  color: var(--sau-text-secondary);
  font-size: var(--sau-fs-sm);
  font-weight: 500;
  cursor: pointer;
  transition: all 0.16s ease;

  &:hover {
    border-color: var(--sau-primary-border);
    color: var(--sau-primary);
  }

  &.active {
    background: var(--sau-primary-soft);
    border-color: var(--sau-primary-border);
    color: var(--sau-primary);
  }
}

.search {
  width: 220px;
}

.account-cell {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.avatar {
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  border-radius: var(--sau-radius-md);
  display: grid;
  place-items: center;
  background: var(--sau-primary-soft);
  color: var(--sau-primary);
  font-size: var(--sau-fs-sm);
  font-weight: 600;
}

.account-meta {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.4;

  strong {
    font-weight: 500;
    color: var(--sau-text);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.platform-cell {
  font-weight: 500;
  color: var(--sau-text-secondary);
}

.table-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.dialog-p {
  margin: 0 0 10px;
  color: var(--sau-text-secondary);
  font-size: var(--sau-fs-body);
}

.cli {
  background: #0c1a1c;
  color: #d7efec;
  padding: 12px 14px;
  border-radius: var(--sau-radius-md);
  white-space: pre-wrap;
  word-break: break-all;
  font-size: var(--sau-fs-sm);
  margin: 0 0 10px;
}

.hint {
  margin-left: 10px;
  color: var(--sau-text-muted);
  font-size: var(--sau-fs-sm);
}

.qrbox {
  margin-top: 4px;
  padding: 16px;
  border: 1px dashed var(--sau-border-strong);
  border-radius: var(--sau-radius-lg);
  background: var(--sau-surface-sunken);
  text-align: center;
}

.qrbox img {
  width: 200px;
  height: 200px;
  object-fit: contain;
  border: 1px solid var(--sau-border);
  border-radius: var(--sau-radius-md);
  background: #fff;
}

.qr-msg {
  margin: 10px 0 0;
  font-size: var(--sau-fs-sm);
  color: var(--sau-text-secondary);
}
</style>

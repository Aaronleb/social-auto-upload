<template>
  <div class="page">
    <div class="page-header">
      <div>
        <h1>账号管理</h1>
        <p class="desc">登录写入 cookies/{platform}_{account}.json，与 CLI 共用</p>
      </div>
      <div class="actions">
        <el-button type="primary" @click="openLogin()">添加 / 登录</el-button>
        <el-button @click="refresh(false)" :loading="loading">刷新</el-button>
        <el-button type="warning" plain :loading="validating" @click="refresh(true)">校验全部</el-button>
      </div>
    </div>

    <el-alert
      v-if="bilibiliTip"
      type="info"
      show-icon
      :closable="false"
      title="B站账号请在终端执行 sau bilibili login --account <别名>，完成后点刷新即可用于发布。"
      class="tip"
    />

    <div class="panel panel-body filters">
      <el-radio-group v-model="platformFilter" size="small">
        <el-radio-button label="all">全部</el-radio-button>
        <el-radio-button v-for="p in platforms" :key="p.id" :label="p.id">{{ p.name }}</el-radio-button>
      </el-radio-group>
      <el-input v-model="keyword" clearable placeholder="搜索账号别名" style="width: 220px" />
    </div>

    <div class="panel">
      <PageState :loading="loading" :empty="!filtered.length" empty-text="暂无账号，请先扫码登录">
        <template #empty-action>
          <el-button type="primary" @click="openLogin()">去登录</el-button>
        </template>
        <el-table :data="filtered">
          <el-table-column prop="platform_name" label="平台" width="120" />
          <el-table-column prop="account" label="账号别名" width="160" />
          <el-table-column prop="path" label="Cookie 路径" min-width="280" show-overflow-tooltip>
            <template #default="{ row }"><span class="mono">{{ row.path }}</span></template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="110">
            <template #default="{ row }">
              <el-tag :type="statusType(row.status)" effect="plain">{{ statusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="280" fixed="right">
            <template #default="{ row }">
              <el-button size="small" @click="checkOne(row)">校验</el-button>
              <el-button size="small" type="primary" @click="openLogin(row)">
                {{ row.web_login === false ? 'CLI 登录说明' : '重新登录' }}
              </el-button>
              <el-button size="small" type="danger" @click="remove(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </PageState>
    </div>

    <el-dialog
      v-model="loginVisible"
      :title="cliOnly ? 'CLI 登录说明' : '扫码登录'"
      width="480px"
      :close-on-click-modal="false"
      @closed="stopLogin"
    >
      <template v-if="cliOnly">
        <p>该平台不支持网页扫码，请在本机终端执行：</p>
        <pre class="cli mono">sau {{ loginForm.platform }} login --account {{ loginForm.account || '&lt;别名&gt;' }}</pre>
        <p>完成后回到本页点击「刷新」。</p>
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
          <img v-if="qrcodeUrl" :src="qrcodeUrl" alt="qrcode" />
          <p>{{ loginMessage }}</p>
        </div>
      </template>
      <template #footer>
        <el-button @click="loginVisible = false">关闭</el-button>
        <el-button v-if="!cliOnly" type="primary" :loading="loginRunning" :disabled="loginRunning" @click="startLogin">
          开始登录
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { accountApi } from '@/api/account'
import PageState from '@/components/PageState.vue'

const accounts = ref([])
const platforms = ref([])
const loading = ref(false)
const validating = ref(false)
const keyword = ref('')
const platformFilter = ref('all')
const loginVisible = ref(false)
const loginRunning = ref(false)
const qrcodeUrl = ref('')
const loginMessage = ref('')
let eventSource = null

const loginForm = reactive({ platform: 'douyin', account: '', headless: true })

const currentPlatform = computed(() => platforms.value.find((p) => p.id === loginForm.platform))
const cliOnly = computed(() => currentPlatform.value?.web_login === false)
const bilibiliTip = computed(() => platforms.value.some((p) => p.id === 'bilibili'))

const filtered = computed(() =>
  accounts.value.filter((a) => {
    if (platformFilter.value !== 'all' && a.platform !== platformFilter.value) return false
    if (keyword.value && !String(a.account).includes(keyword.value.trim())) return false
    return true
  })
)

const statusLabel = (s) => ({ valid: '有效', invalid: '无效', missing: '缺失', unknown: '未校验' }[s] || s || '未校验')
const statusType = (s) => ({ valid: 'success', invalid: 'danger', missing: 'danger', unknown: 'info' }[s] || 'info')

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
  await ElMessageBox.confirm(`删除 ${row.platform}/${row.account} 的 cookie？`, '确认', { type: 'warning' })
  await accountApi.deleteAccount(row.platform, row.account)
  ElMessage.success('已删除')
  await refresh(false)
}

const openLogin = (row) => {
  loginForm.platform = row?.platform || platforms.value.find((p) => p.web_login !== false)?.id || platforms.value[0]?.id || 'douyin'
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
  const url = accountApi.loginStreamUrl(loginForm.platform, loginForm.account.trim(), loginForm.headless)
  eventSource = new EventSource(url)
  eventSource.addEventListener('status', (e) => {
    loginMessage.value = JSON.parse(e.data).message || '登录中'
  })
  eventSource.addEventListener('qrcode', (e) => {
    const data = JSON.parse(e.data)
    qrcodeUrl.value = data.image_data_url || ''
    loginMessage.value = qrcodeUrl.value ? '请使用对应 App 扫码（约 5 分钟内有效）' : '未拿到二维码，请在浏览器窗口扫码'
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

onMounted(async () => {
  const res = await accountApi.getPlatforms()
  platforms.value = res.data || []
  if (platforms.value.length) {
    loginForm.platform = platforms.value.find((p) => p.web_login !== false)?.id || platforms.value[0].id
  }
  await refresh(false)
})
</script>

<style scoped>
.actions { display: flex; gap: 8px; flex-wrap: wrap; }
.filters { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; align-items: center; }
.qrbox { text-align: center; margin-top: 8px; }
.qrbox img { width: 220px; height: 220px; object-fit: contain; border: 1px solid #e2e8f0; border-radius: 12px; }
.hint { margin-left: 10px; color: #64748b; font-size: 12px; }
.tip { margin-bottom: 4px; }
.cli {
  background: #0b1220;
  color: #e2e8f0;
  padding: 12px;
  border-radius: 8px;
  white-space: pre-wrap;
}
</style>

<template>
  <div class="page">
    <div class="page-header">
      <div>
        <h1>设置</h1>
        <p class="desc">本地运行说明、API Token 与路径信息</p>
      </div>
      <el-button @click="load" :loading="loading">刷新</el-button>
    </div>

    <div class="panel panel-body" v-loading="loading">
      <h3 class="mt0">API Token</h3>
      <p class="hint">
        服务端设置 <code class="mono">{{ data.auth_env || 'SAU_WEB_TOKEN' }}</code>
        或 <code class="mono">python -m web_api --token ...</code> 后开启鉴权。
        EventSource 登录流会自动附带 <code class="mono">?token=</code>。
      </p>
      <el-alert
        :type="data.auth_required ? 'warning' : 'success'"
        :closable="false"
        show-icon
        class="mb"
        :title="data.auth_required ? '服务端已开启鉴权，请填写下方 Token' : '服务端当前未开启鉴权（仅建议本机使用）'"
      />
      <div class="token-row">
        <el-input
          v-model="localToken"
          type="password"
          show-password
          clearable
          placeholder="写入 localStorage，请求时带 Authorization: Bearer"
          style="max-width: 420px"
        />
        <el-button type="primary" @click="saveToken">保存</el-button>
        <el-button @click="clearToken">清除</el-button>
      </div>

      <el-descriptions :column="1" border class="mt">
        <el-descriptions-item label="启动命令">
          <code class="mono">{{ data.bind_hint }}</code>
        </el-descriptions-item>
        <el-descriptions-item label="API 文档">
          <el-link type="primary" :href="data.docs_url" target="_blank">{{ data.docs_url }}</el-link>
        </el-descriptions-item>
        <el-descriptions-item label="Cookie 目录">
          <code class="mono">{{ data.cookies_dir }}</code>
        </el-descriptions-item>
        <el-descriptions-item label="素材目录">
          <code class="mono">{{ data.media_dir }}</code>
        </el-descriptions-item>
        <el-descriptions-item label="任务数据库">
          <code class="mono">{{ data.jobs_db }}</code>
        </el-descriptions-item>
        <el-descriptions-item label="上传上限">
          {{ formatSize(data.max_upload_bytes) }}
        </el-descriptions-item>
        <el-descriptions-item label="默认无头">
          {{ data.default_headless ? '是' : '否' }}
        </el-descriptions-item>
      </el-descriptions>

      <h3 class="mt">已接入平台</h3>
      <el-table :data="data.platforms || []" size="small">
        <el-table-column prop="name" label="平台" width="120" />
        <el-table-column prop="id" label="ID" width="120" />
        <el-table-column label="网页登录" width="100">
          <template #default="{ row }">{{ row.web_login ? '是' : 'CLI' }}</template>
        </el-table-column>
        <el-table-column label="图文" width="80">
          <template #default="{ row }">{{ row.supports_note ? '是' : '-' }}</template>
        </el-table-column>
        <el-table-column label="定时" width="80">
          <template #default="{ row }">{{ row.supports_schedule ? '是' : '-' }}</template>
        </el-table-column>
        <el-table-column label="扩展字段" min-width="180">
          <template #default="{ row }">{{ (row.extra_fields || []).join(', ') || '-' }}</template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { settingsApi } from '@/api/settings'

const TOKEN_KEY = 'token'
const loading = ref(false)
const localToken = ref(localStorage.getItem(TOKEN_KEY) || '')
const data = reactive({
  bind_hint: '',
  docs_url: '',
  cookies_dir: '',
  media_dir: '',
  jobs_db: '',
  max_upload_bytes: 0,
  default_headless: true,
  auth_required: false,
  auth_env: 'SAU_WEB_TOKEN',
  platforms: []
})

const formatSize = (size) => {
  if (!size) return '-'
  return `${(size / 1024 / 1024).toFixed(0)} MB`
}

const saveToken = () => {
  const value = localToken.value.trim()
  if (value) localStorage.setItem(TOKEN_KEY, value)
  else localStorage.removeItem(TOKEN_KEY)
  localToken.value = value
  ElMessage.success(value ? 'Token 已保存' : 'Token 已清除')
}

const clearToken = () => {
  localToken.value = ''
  localStorage.removeItem(TOKEN_KEY)
  ElMessage.success('Token 已清除')
}

const load = async () => {
  loading.value = true
  try {
    const res = await settingsApi.get()
    Object.assign(data, res.data || {})
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.mt0 { margin: 0 0 8px; font-size: 15px; }
.mt { margin: 20px 0 10px; font-size: 15px; }
.mb { margin-bottom: 12px; }
.hint { color: #64748b; font-size: 13px; margin: 0 0 12px; line-height: 1.5; }
.token-row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 8px; }
</style>

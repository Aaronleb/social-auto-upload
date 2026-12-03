<template>
  <div class="page">
    <PageHeader title="设置" desc="本地运行信息与 API Token">
      <template #actions>
        <el-button :loading="loading" @click="load">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
      </template>
    </PageHeader>

    <div class="settings-grid" v-loading="loading">
      <SectionCard title="API Token" :icon="Lock">
        <p class="field-desc">
          服务端设置 <code class="mono">{{ data.auth_env || 'SAU_WEB_TOKEN' }}</code>
          或 <code class="mono">python -m web_api --token ...</code> 后开启鉴权；登录流会自动附带
          <code class="mono">?token=</code>。
        </p>

        <div class="auth-state" :class="data.auth_required ? 'warn' : 'ok'">
          <el-icon><component :is="data.auth_required ? WarningFilled : CircleCheckFilled" /></el-icon>
          <span>
            {{ data.auth_required ? '服务端已开启鉴权，请填写下方 Token' : '服务端当前未开启鉴权（仅建议本机使用）' }}
          </span>
        </div>

        <div class="token-row">
          <el-input
            v-model="localToken"
            type="password"
            show-password
            clearable
            placeholder="写入 localStorage，请求时带 Authorization: Bearer"
            class="token-input"
          />
          <el-button type="primary" @click="saveToken">保存</el-button>
          <el-button @click="clearToken">清除</el-button>
        </div>
      </SectionCard>

      <SectionCard title="运行信息" :icon="Monitor">
        <dl class="kv-list">
          <div class="kv-item">
            <dt>启动命令</dt>
            <dd><code class="mono">{{ data.bind_hint || '-' }}</code></dd>
          </div>
          <div class="kv-item">
            <dt>API 文档</dt>
            <dd>
              <el-link type="primary" :href="data.docs_url" target="_blank">{{ data.docs_url }}</el-link>
            </dd>
          </div>
          <div class="kv-item">
            <dt>Cookie 目录</dt>
            <dd><code class="mono">{{ data.cookies_dir || '-' }}</code></dd>
          </div>
          <div class="kv-item">
            <dt>素材目录</dt>
            <dd><code class="mono">{{ data.media_dir || '-' }}</code></dd>
          </div>
          <div class="kv-item">
            <dt>任务数据库</dt>
            <dd><code class="mono">{{ data.jobs_db || '-' }}</code></dd>
          </div>
          <div class="kv-item">
            <dt>上传上限</dt>
            <dd>{{ formatSize(data.max_upload_bytes) }}</dd>
          </div>
          <div class="kv-item">
            <dt>默认无头</dt>
            <dd>{{ data.default_headless ? '是' : '否' }}</dd>
          </div>
        </dl>
      </SectionCard>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { CircleCheckFilled, Lock, Monitor, Refresh, WarningFilled } from '@element-plus/icons-vue'
import { settingsApi } from '@/api/settings'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'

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
  auth_env: 'SAU_WEB_TOKEN'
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
.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}

.settings-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--sau-space-4);
  align-items: start;
}

@media (max-width: 1100px) {
  .settings-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.field-desc {
  margin: 0 0 12px;
  font-size: var(--sau-fs-sm);
  line-height: 1.65;
  color: var(--sau-text-muted);
}

.field-desc code,
.kv-item code {
  padding: 1px 5px;
  border-radius: var(--sau-radius-xs);
  background: var(--sau-surface-sunken);
  color: var(--sau-text-secondary);
}

.auth-state {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  margin-bottom: 12px;
  border-radius: var(--sau-radius-md);
  font-size: var(--sau-fs-sm);
}

.auth-state.ok {
  background: var(--sau-success-soft);
  color: var(--sau-success);
}

.auth-state.warn {
  background: var(--sau-warning-soft);
  color: var(--sau-warning);
}

.token-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.token-input {
  flex: 1;
  min-width: 220px;
}

.kv-list {
  display: flex;
  flex-direction: column;
  margin: 0;
}

.kv-item {
  display: grid;
  grid-template-columns: 96px minmax(0, 1fr);
  gap: 12px;
  padding: 9px 0;
  border-bottom: 1px solid var(--sau-border-subtle);
  font-size: var(--sau-fs-sm);
}

.kv-item:last-child {
  border-bottom: 0;
}

.kv-item dt {
  color: var(--sau-text-muted);
}

.kv-item dd {
  margin: 0;
  color: var(--sau-text-secondary);
  word-break: break-all;
}
</style>

<template>
  <div class="page">
    <PageHeader title="设置" desc="本地运行信息、API Token 与每日邮件汇总">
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

      <SectionCard class="mail-card" title="每日邮件汇总" :icon="Message">
        <p class="field-desc">
          在设定的本地时间之后，把<strong>昨天</strong>的发布结果、新建计划和互动同步发到邮箱。
          服务当天没开着的话，启动后会补发一次。密码请填 SMTP 授权码，QQ / 163 需要先在网页邮箱里开启 SMTP。
          配置写在本机 <code class="mono">db/web_mail.db</code>，接口不会回传密码。同名环境变量优先于这里保存的值。
          发送时间按运行后台的机器时区计算；Docker 里请设置 <code class="mono">TZ</code>，例如 <code class="mono">Asia/Shanghai</code>。
        </p>

        <div v-if="mailMeta.last_error" class="auth-state warn">
          <el-icon><WarningFilled /></el-icon>
          <span>上次发送失败：{{ mailMeta.last_error }}</span>
        </div>
        <div v-else-if="mailMeta.last_sent_at" class="auth-state ok">
          <el-icon><CircleCheckFilled /></el-icon>
          <span>最近一次汇总已于 {{ mailMeta.last_sent_at }} 发出（发送日 {{ mailMeta.last_sent_on || '-' }}）</span>
        </div>

        <el-form label-position="top" class="mail-form">
          <el-form-item label="每日发送">
            <el-switch v-model="mailForm.enabled" :disabled="isLocked('enabled')" />
            <span class="switch-label">{{ mailForm.enabled ? '已开启' : '未开启' }}</span>
          </el-form-item>
          <el-form-item label="发送时间">
            <el-time-picker
              v-model="mailForm.sendAt"
              format="HH:mm"
              value-format="HH:mm"
              :clearable="false"
              :disabled="isLocked('hour') || isLocked('minute')"
              placeholder="选择时间"
            />
          </el-form-item>
          <el-form-item label="SMTP 服务器">
            <el-input v-model="mailForm.smtp_host" :disabled="isLocked('smtp_host')" placeholder="例如 smtp.qq.com" />
          </el-form-item>
          <el-form-item label="端口">
            <el-input-number
              v-model="mailForm.smtp_port"
              :min="1"
              :max="65535"
              :disabled="isLocked('smtp_port')"
              controls-position="right"
            />
          </el-form-item>
          <el-form-item label="加密">
            <el-select v-model="mailForm.security" :disabled="isLocked('security')" @change="onSecurityChange">
              <el-option label="SSL（465）" value="ssl" />
              <el-option label="STARTTLS（587）" value="starttls" />
              <el-option label="不加密" value="none" />
            </el-select>
          </el-form-item>
          <el-form-item label="用户名">
            <el-input v-model="mailForm.username" :disabled="isLocked('username')" placeholder="通常是完整邮箱" />
          </el-form-item>
          <el-form-item label="授权码">
            <el-input
              v-model="mailForm.password"
              type="password"
              show-password
              :disabled="isLocked('password')"
              :placeholder="passwordPlaceholder"
            />
          </el-form-item>
          <el-form-item label="发件人">
            <el-input v-model="mailForm.from_addr" :disabled="isLocked('from_addr')" placeholder="name@example.com" />
          </el-form-item>
          <el-form-item label="收件人">
            <el-input
              v-model="mailForm.to_addrs"
              :disabled="isLocked('to_addrs')"
              placeholder="多个地址用逗号分隔"
            />
          </el-form-item>
        </el-form>

        <div class="token-row">
          <el-button type="primary" :loading="mailSaving" @click="saveMail">保存</el-button>
          <el-button :loading="mailTesting" @click="sendTest">发送测试信</el-button>
          <el-button :loading="mailSending" @click="sendDigest">立即发送昨日汇总</el-button>
        </div>
      </SectionCard>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { CircleCheckFilled, Lock, Message, Monitor, Refresh, WarningFilled } from '@element-plus/icons-vue'
import { mailApi, settingsApi } from '@/api/settings'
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

const mailSaving = ref(false)
const mailTesting = ref(false)
const mailSending = ref(false)
const mailForm = reactive({
  enabled: false,
  sendAt: '08:00',
  smtp_host: '',
  smtp_port: 465,
  security: 'ssl',
  username: '',
  password: '',
  from_addr: '',
  to_addrs: ''
})
const mailMeta = reactive({
  password_set: false,
  locked: [],
  last_sent_at: '',
  last_sent_on: '',
  last_error: ''
})

const isLocked = (key) => mailMeta.locked.includes(key)
const passwordPlaceholder = computed(() => {
  if (isLocked('password')) return '使用环境变量 SAU_SMTP_PASSWORD'
  if (mailMeta.password_set) return '已保存，留空则不修改'
  return 'SMTP 授权码，不是登录密码'
})

const applyMail = (payload = {}) => {
  mailForm.enabled = Boolean(payload.enabled)
  const hour = String(payload.hour ?? 8).padStart(2, '0')
  const minute = String(payload.minute ?? 0).padStart(2, '0')
  mailForm.sendAt = `${hour}:${minute}`
  mailForm.smtp_host = payload.smtp_host || ''
  mailForm.smtp_port = payload.smtp_port || 465
  mailForm.security = payload.security || 'ssl'
  mailForm.username = payload.username || ''
  mailForm.password = ''
  mailForm.from_addr = payload.from_addr || ''
  mailForm.to_addrs = payload.to_addrs || ''
  mailMeta.password_set = Boolean(payload.password_set)
  mailMeta.locked = payload.locked || []
  mailMeta.last_sent_at = payload.last_sent_at || ''
  mailMeta.last_sent_on = payload.last_sent_on || ''
  mailMeta.last_error = payload.last_error || ''
}

const onSecurityChange = (value) => {
  if (isLocked('smtp_port')) return
  if (value === 'ssl' && [587, 25].includes(mailForm.smtp_port)) mailForm.smtp_port = 465
  if (value === 'starttls' && mailForm.smtp_port === 465) mailForm.smtp_port = 587
  if (value === 'none' && [465, 587].includes(mailForm.smtp_port)) mailForm.smtp_port = 25
}

const mailPayload = () => {
  const [hourText, minuteText] = (mailForm.sendAt || '08:00').split(':')
  return {
    enabled: mailForm.enabled,
    hour: Number(hourText),
    minute: Number(minuteText),
    smtp_host: mailForm.smtp_host.trim(),
    smtp_port: mailForm.smtp_port,
    security: mailForm.security,
    username: mailForm.username.trim(),
    password: mailForm.password,
    from_addr: mailForm.from_addr.trim(),
    to_addrs: mailForm.to_addrs.trim()
  }
}

const saveMail = async () => {
  mailSaving.value = true
  try {
    const res = await mailApi.save(mailPayload())
    applyMail(res.data || {})
    ElMessage.success('邮件设置已保存')
  } catch {
    // 请求拦截器已经提示具体原因
  } finally {
    mailSaving.value = false
  }
}

const sendTest = async () => {
  mailTesting.value = true
  try {
    await mailApi.test()
    ElMessage.success('测试邮件已发送')
    const res = await mailApi.get()
    applyMail(res.data || {})
  } catch {
    // 请求拦截器已经提示具体原因
  } finally {
    mailTesting.value = false
  }
}

const sendDigest = async () => {
  mailSending.value = true
  try {
    await mailApi.sendDigest()
    ElMessage.success('昨日汇总已发送')
    const res = await mailApi.get()
    applyMail(res.data || {})
  } catch {
    // 请求拦截器已经提示具体原因
  } finally {
    mailSending.value = false
  }
}

const load = async () => {
  loading.value = true
  try {
    const settingsRes = await settingsApi.get()
    Object.assign(data, settingsRes.data || {})
    try {
      const mailRes = await mailApi.get()
      applyMail(mailRes.data || {})
    } catch {
      // 邮件接口失败时仍展示其余设置
    }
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

.mail-card {
  grid-column: 1 / -1;
}

.mail-form {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  column-gap: 16px;
}

.switch-label {
  margin-left: 10px;
  font-size: var(--sau-fs-sm);
  color: var(--sau-text-secondary);
}

@media (max-width: 800px) {
  .mail-form {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>

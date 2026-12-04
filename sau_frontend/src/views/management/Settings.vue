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

    <div class="settings-stack" v-loading="loading">
      <SectionCard title="运行信息" :icon="Monitor">
        <dl class="info-grid">
          <div class="info-item">
            <dt>启动命令</dt>
            <dd class="mono">{{ data.bind_hint || '-' }}</dd>
          </div>
          <div class="info-item">
            <dt>API 文档</dt>
            <dd>
              <el-link type="primary" :href="data.docs_url" target="_blank">{{ data.docs_url }}</el-link>
            </dd>
          </div>
          <div class="info-item">
            <dt>上传上限</dt>
            <dd>{{ formatSize(data.max_upload_bytes) }}</dd>
          </div>
          <div class="info-item">
            <dt>Cookie 目录</dt>
            <dd class="mono">{{ data.cookies_dir || '-' }}</dd>
          </div>
          <div class="info-item">
            <dt>素材目录</dt>
            <dd class="mono">{{ data.media_dir || '-' }}</dd>
          </div>
          <div class="info-item">
            <dt>任务数据库</dt>
            <dd class="mono">{{ data.jobs_db || '-' }}</dd>
          </div>
          <div class="info-item">
            <dt>默认无头</dt>
            <dd>{{ data.default_headless ? '是' : '否' }}</dd>
          </div>
        </dl>
      </SectionCard>

      <SectionCard title="API Token" :icon="Lock">
        <div class="token-card">
          <div class="token-copy">
            <p class="field-desc">
              服务端设置 <code class="mono">{{ data.auth_env || 'SAU_WEB_TOKEN' }}</code>
              或 <code class="mono">python -m web_api --token ...</code> 后开启鉴权；登录流会自动附带
              <code class="mono">?token=</code>。
            </p>
            <div class="auth-state" :class="data.auth_required ? 'warn' : 'ok'">
              <el-icon><component :is="data.auth_required ? WarningFilled : CircleCheckFilled" /></el-icon>
              <span>
                {{ data.auth_required ? '服务端已开启鉴权，请填写右侧 Token' : '服务端当前未开启鉴权（仅建议本机使用）' }}
              </span>
            </div>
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
        </div>
      </SectionCard>

      <SectionCard title="每日邮件汇总" :icon="Message">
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
          <el-form-item label="每日发送">
            <div class="switch-line">
              <el-switch v-model="mailForm.enabled" :disabled="isLocked('enabled')" />
              <span class="switch-label">{{ mailForm.enabled ? '已开启' : '未开启' }}</span>
            </div>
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
          <el-form-item label="收件人" class="span-1">
            <el-input
              v-model="mailForm.to_addrs"
              :disabled="isLocked('to_addrs')"
              placeholder="多个地址用逗号分隔"
            />
          </el-form-item>
        </el-form>

        <div class="form-actions">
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
  margin-right: 5px;
  font-size: 14px;
}

.settings-stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.field-desc {
  margin: 0 0 12px;
  font-size: var(--sau-fs-sm);
  line-height: 1.65;
  color: var(--sau-text-muted);
}

.field-desc code {
  padding: 1px 5px;
  border-radius: var(--sau-radius-xs);
  background: var(--sau-surface-sunken);
  color: var(--sau-text-secondary);
  font-size: 11px;
}

/* 运行信息：发丝线网格 */
.info-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  margin: 0;
  border: 1px solid var(--sau-border-subtle);
  border-radius: var(--sau-radius-md);
  background: var(--sau-surface);
  overflow: hidden;
}

@media (max-width: 1100px) {
  .info-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.info-item {
  min-width: 0;
  padding: 10px 12px;
  border-right: 1px solid var(--sau-border-subtle);
  border-bottom: 1px solid var(--sau-border-subtle);
}

.info-item:nth-child(3n) {
  border-right: none;
}

.info-item:nth-last-child(-n + 3) {
  border-bottom: none;
}

@media (max-width: 1100px) {
  .info-item:nth-child(3n) {
    border-right: 1px solid var(--sau-border-subtle);
  }

  .info-item:nth-child(2n) {
    border-right: none;
  }
}

.info-item dt {
  margin-bottom: 3px;
  font-size: var(--sau-fs-xs);
  font-weight: 500;
  letter-spacing: 0.03em;
  color: var(--sau-text-muted);
}

.info-item dd {
  margin: 0;
  font-size: var(--sau-fs-sm);
  color: var(--sau-text);
  word-break: break-all;
}

.info-item dd.mono {
  font-size: 11px;
  color: var(--sau-text-secondary);
}

/* Token 卡：左说明右操作 */
.token-card {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
}

.token-copy {
  flex: 1 1 420px;
  min-width: 0;
}

.token-copy .field-desc {
  margin-bottom: 10px;
}

.token-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 0 1 460px;
  min-width: 280px;
}

.token-input {
  flex: 1;
  min-width: 180px;
}

.auth-state {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 11px;
  border-radius: var(--sau-radius-sm);
  font-size: var(--sau-fs-sm);
  font-weight: 500;
}

.auth-state.ok {
  background: var(--sau-success-soft);
  color: var(--sau-success);
}

.auth-state.warn {
  background: var(--sau-warning-soft);
  color: var(--sau-warning);
}

/* 邮件表单：三列 */
.mail-form {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  column-gap: 16px;
  margin-top: 14px;
}

.mail-form :deep(.el-form-item) {
  margin-bottom: 12px;
}

.mail-form :deep(.el-select),
.mail-form :deep(.el-date-editor.el-input) {
  width: 100%;
}

.switch-line {
  display: flex;
  align-items: center;
  gap: 10px;
  height: var(--sau-control-h);
}

.switch-label {
  font-size: var(--sau-fs-sm);
  color: var(--sau-text-secondary);
}

.form-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-top: 4px;
}

@media (max-width: 1100px) {
  .mail-form {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .mail-form {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>

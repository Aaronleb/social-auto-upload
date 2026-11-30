<template>
  <div class="page">
    <div class="page-header">
      <div>
        <h1>设置</h1>
        <p class="desc">本地运行说明与路径信息（只读）</p>
      </div>
      <el-button @click="load" :loading="loading">刷新</el-button>
    </div>

    <div class="panel panel-body" v-loading="loading">
      <el-descriptions :column="1" border>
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
import { settingsApi } from '@/api/settings'

const loading = ref(false)
const data = reactive({
  bind_hint: '',
  docs_url: '',
  cookies_dir: '',
  media_dir: '',
  jobs_db: '',
  max_upload_bytes: 0,
  default_headless: true,
  platforms: []
})

const formatSize = (size) => {
  if (!size) return '-'
  return `${(size / 1024 / 1024).toFixed(0)} MB`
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
.mt { margin: 20px 0 10px; font-size: 15px; }
</style>

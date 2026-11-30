<template>
  <div class="page">
    <div class="page-header">
      <div>
        <h1>素材库</h1>
        <p class="desc">文件保存在 media/web_uploads/，可一键带入发布中心</p>
      </div>
      <div class="actions">
        <el-radio-group v-model="viewMode" size="small">
          <el-radio-button label="grid">卡片</el-radio-button>
          <el-radio-button label="table">列表</el-radio-button>
        </el-radio-group>
        <el-button @click="load" :loading="loading">刷新</el-button>
      </div>
    </div>

    <div class="panel panel-body">
      <el-upload
        drag
        multiple
        :show-file-list="false"
        :http-request="doUpload"
        accept="video/*,image/*"
      >
        <div class="upload-hero">
          <el-icon :size="28"><UploadFilled /></el-icon>
          <p>拖拽视频 / 图片到此处，或点击上传</p>
          <span>单文件上限 512MB</span>
        </div>
      </el-upload>
      <el-progress
        v-if="uploadPercent !== null"
        :percentage="uploadPercent"
        style="margin-top: 12px"
      />
    </div>

    <div class="panel panel-body filters">
      <el-radio-group v-model="kindFilter" size="small">
        <el-radio-button label="all">全部</el-radio-button>
        <el-radio-button label="video">视频</el-radio-button>
        <el-radio-button label="image">图片</el-radio-button>
        <el-radio-button label="file">其他</el-radio-button>
      </el-radio-group>
      <div class="right-actions">
        <el-input v-model="keyword" clearable placeholder="搜索文件名" style="width: 200px" />
        <el-button
          type="danger"
          plain
          :disabled="!selectedIds.length"
          @click="batchRemove"
        >批量删除</el-button>
      </div>
    </div>

    <PageState :loading="loading" :empty="!filtered.length" empty-text="暂无素材，先上传一个文件">
      <div v-if="viewMode === 'grid'" class="grid">
        <div v-for="item in filtered" :key="item.id" class="card">
          <div class="check">
            <el-checkbox :model-value="selectedIds.includes(item.id)" @change="(v) => toggleSelect(item.id, v)" />
          </div>
          <div class="thumb">
            <el-image v-if="item.kind === 'image'" :src="previewUrl(item.id)" fit="cover" />
            <div v-else class="kind-badge">{{ item.kind }}</div>
          </div>
          <div class="meta">
            <strong :title="item.name">{{ item.name }}</strong>
            <span>{{ formatSize(item.size) }}</span>
          </div>
          <div class="ops">
            <el-button size="small" type="primary" @click="useInPublish(item)">选用</el-button>
            <el-button size="small" type="danger" @click="remove(item)">删除</el-button>
          </div>
        </div>
      </div>

      <div v-else class="panel">
        <el-table :data="filtered" @selection-change="onSelectionChange">
          <el-table-column type="selection" width="48" />
          <el-table-column label="预览" width="90">
            <template #default="{ row }">
              <el-image v-if="row.kind === 'image'" :src="previewUrl(row.id)" style="width:48px;height:48px" fit="cover" />
              <span v-else>{{ row.kind }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="name" label="文件名" min-width="180" show-overflow-tooltip />
          <el-table-column prop="kind" label="类型" width="90" />
          <el-table-column label="大小" width="110">
            <template #default="{ row }">{{ formatSize(row.size) }}</template>
          </el-table-column>
          <el-table-column prop="created_at" label="上传时间" min-width="180" />
          <el-table-column label="操作" width="180">
            <template #default="{ row }">
              <el-button size="small" type="primary" @click="useInPublish(row)">选用</el-button>
              <el-button size="small" type="danger" @click="remove(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </PageState>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { materialApi } from '@/api/material'
import PageState from '@/components/PageState.vue'

const router = useRouter()
const materials = ref([])
const loading = ref(false)
const viewMode = ref('grid')
const kindFilter = ref('all')
const keyword = ref('')
const selectedIds = ref([])
const uploadPercent = ref(null)

const filtered = computed(() =>
  materials.value.filter((m) => {
    if (kindFilter.value !== 'all' && m.kind !== kindFilter.value) return false
    if (keyword.value && !String(m.name).includes(keyword.value.trim())) return false
    return true
  })
)

const formatSize = (size) => {
  if (!size && size !== 0) return '-'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(2)} MB`
}

const previewUrl = (id) => materialApi.getMaterialPreviewUrl(id)

const load = async () => {
  loading.value = true
  try {
    const res = await materialApi.getAllMaterials()
    materials.value = res.data || []
  } finally {
    loading.value = false
  }
}

const doUpload = async ({ file }) => {
  const form = new FormData()
  form.append('file', file)
  uploadPercent.value = 0
  try {
    await materialApi.uploadMaterial(form, (e) => {
      if (!e.total) return
      uploadPercent.value = Math.min(99, Math.round((e.loaded / e.total) * 100))
    })
    uploadPercent.value = 100
    ElMessage.success(`已上传 ${file.name}`)
    await load()
  } catch (err) {
    ElMessage.error(err?.message || '上传失败，可重试')
  } finally {
    setTimeout(() => {
      uploadPercent.value = null
    }, 600)
  }
}

const remove = async (row) => {
  await ElMessageBox.confirm(`删除素材 ${row.name}？`, '确认', { type: 'warning' })
  await materialApi.deleteMaterial(row.id)
  ElMessage.success('已删除')
  selectedIds.value = selectedIds.value.filter((id) => id !== row.id)
  await load()
}

const batchRemove = async () => {
  await ElMessageBox.confirm(`删除选中的 ${selectedIds.value.length} 个素材？`, '确认', { type: 'warning' })
  for (const id of [...selectedIds.value]) {
    await materialApi.deleteMaterial(id)
  }
  selectedIds.value = []
  ElMessage.success('已批量删除')
  await load()
}

const toggleSelect = (id, checked) => {
  if (checked) {
    if (!selectedIds.value.includes(id)) selectedIds.value.push(id)
  } else {
    selectedIds.value = selectedIds.value.filter((x) => x !== id)
  }
}

const onSelectionChange = (rows) => {
  selectedIds.value = rows.map((r) => r.id)
}

const useInPublish = (item) => {
  const query =
    item.kind === 'image'
      ? { action: 'upload-note', image_id: item.id }
      : { action: 'upload-video', file_id: item.id }
  router.push({ path: '/publish', query })
}

onMounted(load)
</script>

<style scoped lang="scss">
.actions { display: flex; gap: 8px; align-items: center; }
.filters { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.right-actions { display: flex; gap: 8px; align-items: center; }
.upload-hero {
  padding: 18px 0;
  color: #64748b;
  p { margin: 8px 0 4px; color: #0f172a; font-weight: 500; }
  span { font-size: 12px; }
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 12px;
}
.card {
  position: relative;
  background: #fff;
  border: 1px solid rgba(15, 23, 42, 0.06);
  border-radius: 12px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}
.check { position: absolute; top: 8px; left: 10px; z-index: 2; }
.thumb {
  height: 120px;
  background: #f8fafc;
  display: grid;
  place-items: center;
  :deep(.el-image) { width: 100%; height: 120px; }
}
.kind-badge {
  text-transform: uppercase;
  letter-spacing: 0.08em;
  font-size: 12px;
  color: #0f766e;
  font-weight: 600;
}
.meta {
  padding: 10px 12px 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
  strong {
    font-size: 13px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  span { font-size: 12px; color: #64748b; }
}
.ops {
  padding: 10px 12px 12px;
  display: flex;
  gap: 6px;
}
</style>

<template>
  <div class="page">
    <PageHeader title="素材库" desc="文件保存在 media/web_uploads/，可一键带入发布中心">
      <template #actions>
        <div class="view-toggle">
          <button
            type="button"
            class="toggle-btn"
            :class="{ active: viewMode === 'grid' }"
            @click="viewMode = 'grid'"
          >
            <el-icon><Grid /></el-icon>
            卡片
          </button>
          <button
            type="button"
            class="toggle-btn"
            :class="{ active: viewMode === 'table' }"
            @click="viewMode = 'table'"
          >
            <el-icon><List /></el-icon>
            列表
          </button>
        </div>
        <el-button :loading="loading" @click="load">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
      </template>
    </PageHeader>

    <!-- 上传区：细长投放条 -->
    <section class="panel upload-panel">
      <el-upload
        drag
        multiple
        :show-file-list="false"
        :http-request="doUpload"
        accept="video/*,image/*"
        class="uploader"
      >
        <div class="upload-hero">
          <span class="upload-icon"><el-icon><UploadFilled /></el-icon></span>
          <div class="upload-text">
            <strong>拖拽文件到此处，或点击选择</strong>
            <span>支持视频与图片，单文件上限 512MB</span>
          </div>
          <span class="upload-cta">选择文件</span>
        </div>
      </el-upload>
      <el-progress
        v-if="uploadPercent !== null"
        :percentage="uploadPercent"
        :stroke-width="4"
        class="upload-progress"
      />
    </section>

    <!-- 列表区 -->
    <SectionCard title="素材" :icon="Picture" :padded="false">
      <template #extra>
        <span class="cell-sub">共 {{ filtered.length }} 个</span>
      </template>

      <div class="toolbar" :class="{ 'is-search-only': hideKindFilter }">
        <div v-if="!hideKindFilter" class="kind-filter">
          <button
            v-for="k in kinds"
            :key="k.value"
            type="button"
            class="chip"
            :class="{ active: kindFilter === k.value }"
            @click="kindFilter = k.value"
          >
            {{ k.label }}
          </button>
        </div>
        <div class="right-actions">
          <el-input
            v-model="keyword"
            clearable
            placeholder="搜索文件名"
            class="search"
            :prefix-icon="Search"
          />
          <el-button type="danger" plain :disabled="!selectedIds.length" @click="batchRemove">
            批量删除<template v-if="selectedIds.length"> ({{ selectedIds.length }})</template>
          </el-button>
        </div>
      </div>

      <PageState :loading="loading" :empty="!filtered.length">
        <template #empty>
          <EmptyState
            title="还没有素材"
            desc="上传视频或图片后，可在发布中心直接选用"
            :icon="Picture"
          />
        </template>

        <div v-if="viewMode === 'grid'" class="grid">
          <article v-for="item in filtered" :key="item.id" class="asset-card">
            <label class="check">
              <el-checkbox
                :model-value="selectedIds.includes(item.id)"
                @change="(v) => toggleSelect(item.id, v)"
              />
            </label>
            <div class="thumb" :class="`is-${item.kind}`">
              <el-image
                v-if="item.kind === 'image'"
                :src="previewUrl(item.id)"
                fit="cover"
                class="thumb-img"
              />
              <span v-else class="kind-badge">
                <el-icon><VideoCamera /></el-icon>
                {{ item.kind }}
              </span>
            </div>
            <div class="asset-body">
              <strong class="asset-name" :title="item.name">{{ item.name }}</strong>
              <span class="asset-meta">{{ formatSize(item.size) }} · {{ shortTime(item.created_at) }}</span>
              <div class="asset-ops">
                <el-button link type="primary" @click="useInPublish(item)">选用</el-button>
                <span class="op-sep" />
                <el-button link class="op-danger" @click="remove(item)">删除</el-button>
              </div>
            </div>
          </article>
        </div>

        <el-table v-else :data="filtered" @selection-change="onSelectionChange">
          <el-table-column type="selection" width="48" />
          <el-table-column label="预览" width="86">
            <template #default="{ row }">
              <el-image
                v-if="row.kind === 'image'"
                :src="previewUrl(row.id)"
                class="row-thumb"
                fit="cover"
              />
              <span v-else class="row-kind">{{ row.kind }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="name" label="文件名" min-width="220" show-overflow-tooltip />
          <el-table-column prop="kind" label="类型" width="90" />
          <el-table-column label="大小" width="110">
            <template #default="{ row }">{{ formatSize(row.size) }}</template>
          </el-table-column>
          <el-table-column label="上传时间" min-width="170">
            <template #default="{ row }">
              <span class="cell-sub">{{ shortTime(row.created_at) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="170" fixed="right">
            <template #default="{ row }">
              <div class="table-actions">
                <el-button link type="primary" size="small" @click="useInPublish(row)">选用</el-button>
                <el-button link type="danger" size="small" @click="remove(row)">删除</el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </PageState>
    </SectionCard>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Grid,
  List,
  Picture,
  Refresh,
  Search,
  UploadFilled,
  VideoCamera
} from '@element-plus/icons-vue'
import { materialApi } from '@/api/material'
import PageState from '@/components/PageState.vue'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'
import EmptyState from '@/components/EmptyState.vue'

const props = defineProps({
  initialKind: { type: String, default: 'all' },
  hideKindFilter: { type: Boolean, default: false }
})

const router = useRouter()
const materials = ref([])
const loading = ref(false)
const viewMode = ref('grid')
const kindFilter = ref(props.initialKind || 'all')
const keyword = ref('')
const selectedIds = ref([])
const uploadPercent = ref(null)

const kinds = [
  { value: 'all', label: '全部' },
  { value: 'video', label: '视频' },
  { value: 'image', label: '图片' },
  { value: 'file', label: '其他' }
]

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

const shortTime = (t) => {
  if (!t) return '-'
  const d = new Date(t)
  if (Number.isNaN(d.getTime())) return String(t)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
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
  await ElMessageBox.confirm(`删除选中的 ${selectedIds.value.length} 个素材？`, '确认', {
    type: 'warning'
  })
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
  router.push({ path: '/promotion/summary/campaign/create', query })
}

watch(
  () => props.initialKind,
  (val) => {
    kindFilter.value = val || 'all'
  }
)

onMounted(load)
</script>

<style scoped>
.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}

.view-toggle {
  display: inline-flex;
  padding: 2px;
  border: 1px solid var(--sau-border);
  border-radius: var(--sau-radius-md);
  background: var(--sau-surface-sunken);
}

.toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 26px;
  padding: 0 10px;
  border-radius: var(--sau-radius-sm);
  background: transparent;
  color: var(--sau-text-muted);
  font-size: var(--sau-fs-sm);
  font-weight: 500;
  cursor: pointer;
  transition: all 0.16s ease;

  &.active {
    background: var(--sau-surface);
    color: var(--sau-text);
    box-shadow: var(--sau-shadow-xs);
  }
}

.upload-panel {
  padding: 8px;
}

.uploader {
  display: block;
}

.uploader :deep(.el-upload) {
  display: block;
  width: 100%;
}

.uploader :deep(.el-upload-dragger) {
  display: block;
  padding: 0;
  border: 1px dashed var(--sau-border-strong);
  border-radius: var(--sau-radius-md);
  background: var(--sau-surface-muted);
  transition: border-color 0.16s ease, background-color 0.16s ease;

  &:hover {
    border-color: var(--sau-primary);
    background: var(--sau-primary-soft);

    .upload-cta {
      border-color: var(--sau-primary);
      color: var(--sau-primary);
    }
  }
}

.upload-hero {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 10px 14px;
  text-align: left;
}

.upload-icon {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  border-radius: var(--sau-radius-md);
  background: var(--sau-surface);
  border: 1px solid var(--sau-border);
  color: var(--sau-primary);
  font-size: 16px;
}

.upload-text {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
  line-height: 1.4;

  strong {
    font-size: var(--sau-fs-body);
    font-weight: 500;
    color: var(--sau-text);
  }

  span {
    font-size: var(--sau-fs-xs);
    color: var(--sau-text-muted);
  }
}

.upload-cta {
  margin-left: auto;
  flex-shrink: 0;
  padding: 4px 10px;
  border: 1px solid var(--sau-border-strong);
  border-radius: var(--sau-radius-sm);
  background: var(--sau-surface);
  color: var(--sau-text-secondary);
  font-size: var(--sau-fs-xs);
  font-weight: 500;
  transition: all 0.16s ease;
}

.upload-progress {
  margin-top: 6px;
  padding: 0 2px;
}

.toolbar.is-search-only {
  justify-content: flex-end;
}

.kind-filter {
  display: flex;
  align-items: center;
  gap: 2px;
  flex-wrap: wrap;
}

.right-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.search {
  width: 210px;
}

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(188px, 1fr));
  gap: 12px;
  padding: 14px;
}

.asset-card {
  position: relative;
  display: flex;
  flex-direction: column;
  border: 1px solid var(--sau-border);
  border-radius: var(--sau-radius-lg);
  background: var(--sau-surface);
  overflow: hidden;
  transition: border-color 0.16s ease, box-shadow 0.16s ease;

  &:hover {
    border-color: var(--sau-border-strong);
    box-shadow: var(--sau-shadow-sm);
  }

  &:hover .check {
    opacity: 1;
  }
}

.check {
  position: absolute;
  top: 6px;
  left: 6px;
  z-index: 2;
  display: grid;
  place-items: center;
  height: 20px;
  padding: 0 2px;
  border-radius: var(--sau-radius-xs);
  background: rgba(255, 255, 255, 0.92);
  border: 1px solid var(--sau-border);
  opacity: 0;
  transition: opacity 0.15s ease;
}

.asset-card:hover .check,
.check:focus-within {
  opacity: 1;
}

.check :deep(.el-checkbox) {
  height: 16px;
}

.thumb {
  display: grid;
  place-items: center;
  aspect-ratio: 4 / 3;
  background: var(--sau-surface-sunken);
  border-bottom: 1px solid var(--sau-border-subtle);
  overflow: hidden;
}

.thumb-img {
  width: 100%;
  height: 100%;
  transition: transform 0.24s ease;
}

.asset-card:hover .thumb-img {
  transform: scale(1.02);
}

.kind-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border-radius: var(--sau-radius-pill);
  background: var(--sau-surface);
  border: 1px solid var(--sau-border);
  color: var(--sau-text-secondary);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.asset-body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 9px 10px 10px;
  min-width: 0;
}

.asset-name {
  font-size: var(--sau-fs-sm);
  font-weight: 500;
  color: var(--sau-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.asset-meta {
  font-family: var(--sau-font-mono);
  font-size: 10px;
  color: var(--sau-text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.asset-ops {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
  padding-top: 7px;
  border-top: 1px solid var(--sau-border-subtle);
}

.op-sep {
  width: 1px;
  height: 10px;
  background: var(--sau-border);
}

.op-danger {
  color: var(--sau-text-muted);
}

.op-danger:hover {
  color: var(--sau-danger);
}

.row-thumb {
  width: 44px;
  height: 44px;
  border-radius: var(--sau-radius-sm);
  border: 1px solid var(--sau-border);
}

.row-kind {
  font-size: var(--sau-fs-xs);
  font-weight: 600;
  text-transform: uppercase;
  color: var(--sau-text-muted);
}

.table-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}
</style>

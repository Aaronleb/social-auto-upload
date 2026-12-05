<template>
  <div class="page">
    <PageHeader title="功能规划" desc="按模块列出能力现状与下一步，方便人和本地助手对齐边界">
      <template #actions>
        <el-button @click="goPlatforms">
          <el-icon class="btn-icon"><Grid /></el-icon>
          平台能力
        </el-button>
      </template>
    </PageHeader>

    <div class="vision panel">
      <p class="vision-label">产品定位</p>
      <p class="vision-text">{{ ROADMAP_VISION }}</p>
      <div class="legend">
        <span v-for="(meta, key) in STATUS_META" :key="key" class="legend-item">
          <el-tag size="small" :type="meta.type || 'info'" :effect="key === 'wont' ? 'plain' : 'light'">
            {{ meta.label }}
          </el-tag>
        </span>
      </div>
    </div>

    <nav class="module-jump panel" aria-label="模块快速跳转">
      <a
        v-for="mod in ROADMAP_MODULES"
        :key="mod.id"
        class="jump-chip"
        :href="`#mod-${mod.id}`"
        @click.prevent="scrollTo(mod.id)"
      >
        {{ mod.title }}
      </a>
    </nav>

    <SectionCard
      v-for="mod in ROADMAP_MODULES"
      :id="`mod-${mod.id}`"
      :key="mod.id"
      :title="mod.title"
      :icon="moduleIcon(mod.id)"
      class="module-card"
    >
      <p class="module-summary">{{ mod.summary }}</p>
      <el-table :data="mod.items" class="roadmap-table">
        <el-table-column label="能力" min-width="160">
          <template #default="{ row }">
            <strong class="cap-name">{{ row.name }}</strong>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag
              size="small"
              :type="STATUS_META[row.status]?.type || 'info'"
              :effect="row.status === 'wont' ? 'plain' : 'light'"
            >
              {{ STATUS_META[row.status]?.label || row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="现状" min-width="260">
          <template #default="{ row }">
            <p class="cell-text">{{ row.now }}</p>
          </template>
        </el-table-column>
        <el-table-column label="下一步" min-width="260">
          <template #default="{ row }">
            <p class="cell-text next">{{ row.next }}</p>
          </template>
        </el-table-column>
      </el-table>
    </SectionCard>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import {
  ChatDotRound,
  Collection,
  Cpu,
  EditPen,
  Grid,
  Upload
} from '@element-plus/icons-vue'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'
import { ROADMAP_MODULES, ROADMAP_VISION, STATUS_META } from '@/config/roadmap'

const router = useRouter()

const ICONS = {
  publish: Upload,
  capture: Collection,
  inbox: ChatDotRound,
  agent: Cpu,
  content: EditPen
}

const moduleIcon = (id) => ICONS[id] || Grid

const goPlatforms = () => router.push('/management/platforms')

const scrollTo = (id) => {
  const el = document.getElementById(`mod-${id}`)
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
</script>

<style scoped>
.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}

.vision {
  margin-bottom: var(--sau-space-4);
  padding: 14px 16px;
}

.vision-label {
  margin: 0 0 6px;
  font-size: var(--sau-fs-sm);
  color: var(--sau-text-muted);
}

.vision-text {
  margin: 0 0 12px;
  font-size: var(--sau-fs-body);
  line-height: 1.7;
  color: var(--sau-text);
}

.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.legend-item {
  display: inline-flex;
}

.module-jump {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: var(--sau-space-4);
  padding: 10px 12px;
}

.jump-chip {
  display: inline-flex;
  align-items: center;
  height: 28px;
  padding: 0 12px;
  border: 1px solid var(--sau-border);
  border-radius: var(--sau-radius-sm);
  background: var(--sau-surface);
  color: var(--sau-text-secondary);
  font-size: var(--sau-fs-sm);
  text-decoration: none;
}

.jump-chip:hover {
  border-color: var(--sau-primary-border);
  color: var(--sau-primary);
  background: var(--sau-primary-soft);
}

.module-card {
  margin-bottom: var(--sau-space-4);
  scroll-margin-top: 72px;
}

.module-summary {
  margin: 0 0 12px;
  font-size: var(--sau-fs-sm);
  line-height: 1.6;
  color: var(--sau-text-secondary);
}

.cap-name {
  font-weight: 600;
  color: var(--sau-text);
}

.cell-text {
  margin: 0;
  font-size: var(--sau-fs-sm);
  line-height: 1.65;
  color: var(--sau-text-secondary);
  white-space: normal;
}

.cell-text.next {
  color: var(--sau-text);
}
</style>

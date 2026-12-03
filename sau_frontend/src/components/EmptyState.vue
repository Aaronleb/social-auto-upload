<template>
  <div class="empty-state">
    <div class="empty-icon">
      <el-icon><component :is="icon || Box" /></el-icon>
    </div>
    <p class="empty-title">{{ title }}</p>
    <p v-if="desc" class="empty-desc">{{ desc }}</p>
    <div v-if="$slots.action" class="empty-action">
      <slot name="action" />
    </div>
  </div>
</template>

<script setup>
import { Box } from '@element-plus/icons-vue'

defineProps({
  title: { type: String, default: '暂无数据' },
  desc: { type: String, default: '' },
  icon: { type: [Object, Function], default: null }
})
</script>

<style scoped>
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 40px 20px;
  text-align: center;
}

.empty-icon {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  margin-bottom: 4px;
  border-radius: var(--sau-radius-lg);
  background: var(--sau-surface-sunken);
  border: 1px solid var(--sau-border);
  color: var(--sau-text-muted);
  font-size: 20px;
}

.empty-title {
  margin: 0;
  font-size: var(--sau-fs-body);
  font-weight: 500;
  color: var(--sau-text-secondary);
}

.empty-desc {
  margin: 0;
  max-width: 44ch;
  font-size: var(--sau-fs-sm);
  line-height: 1.6;
  color: var(--sau-text-muted);
}

.empty-action {
  margin-top: 8px;
}
</style>

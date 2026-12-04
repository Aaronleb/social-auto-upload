<template>
  <div class="empty-state" :class="{ 'is-boxed': boxed }">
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
  icon: { type: [Object, Function], default: null },
  boxed: { type: Boolean, default: false }
})
</script>

<style scoped>
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 44px 24px;
  text-align: center;
}

.empty-state.is-boxed {
  margin: 4px;
  padding: 36px 24px;
  border: 1px dashed var(--sau-border-strong);
  border-radius: var(--sau-radius-md);
  background: var(--sau-surface-muted);
}

.empty-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  margin-bottom: 5px;
  border-radius: var(--sau-radius-md);
  background: var(--sau-surface-sunken);
  color: var(--sau-text-muted);
  font-size: 17px;
}

.is-boxed .empty-icon {
  background: var(--sau-surface);
  border: 1px solid var(--sau-border);
}

.empty-title {
  margin: 0;
  font-size: var(--sau-fs-body);
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--sau-text-secondary);
}

.empty-desc {
  margin: 0;
  max-width: 46ch;
  font-size: var(--sau-fs-sm);
  line-height: 1.6;
  color: var(--sau-text-muted);
}

.empty-action {
  margin-top: 10px;
}
</style>

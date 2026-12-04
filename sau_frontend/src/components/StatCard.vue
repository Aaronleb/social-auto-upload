<template>
  <div class="stat-card" :class="`tone-${tone}`">
    <div class="stat-head">
      <span class="label">{{ label }}</span>
      <el-icon v-if="icon" class="stat-icon"><component :is="icon" /></el-icon>
    </div>
    <div class="value">{{ value }}</div>
    <div v-if="hint || $slots.hint" class="hint">
      <slot name="hint">{{ hint }}</slot>
    </div>
  </div>
</template>

<script setup>
defineProps({
  label: { type: String, required: true },
  value: { type: [String, Number], default: 0 },
  hint: { type: String, default: '' },
  icon: { type: [Object, Function], default: null },
  tone: { type: String, default: 'primary' } // primary | success | warning | danger | info
})
</script>

<style scoped>
.stat-card {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  padding: 12px 14px 13px;
}

.stat-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}

.stat-icon {
  font-size: 15px;
  color: var(--sau-primary);
  flex-shrink: 0;
  opacity: 0.8;
}

.value {
  margin-top: 8px;
}

.tone-success .stat-icon {
  color: var(--sau-success);
}

.tone-warning .stat-icon {
  color: var(--sau-warning);
}

.tone-danger .stat-icon {
  color: var(--sau-danger);
}

.tone-info .stat-icon {
  color: var(--sau-text-muted);
}
</style>

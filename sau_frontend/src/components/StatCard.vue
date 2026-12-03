<template>
  <div class="stat-card">
    <div v-if="icon" class="stat-icon" :class="`tone-${tone}`">
      <el-icon><component :is="icon" /></el-icon>
    </div>
    <div class="stat-main">
      <div class="label">{{ label }}</div>
      <div class="value" :class="`tone-${tone}`">{{ value }}</div>
      <div v-if="hint || $slots.hint" class="hint">
        <slot name="hint">{{ hint }}</slot>
      </div>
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
.stat-icon.tone-success {
  background: var(--sau-success-soft);
  color: var(--sau-success);
}

.stat-icon.tone-warning {
  background: var(--sau-warning-soft);
  color: var(--sau-warning);
}

.stat-icon.tone-danger {
  background: var(--sau-danger-soft);
  color: var(--sau-danger);
}

.stat-icon.tone-info {
  background: var(--sau-info-soft);
  color: var(--sau-info);
}
</style>

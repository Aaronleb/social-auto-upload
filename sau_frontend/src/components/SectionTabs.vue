<template>
  <nav class="section-tabs" :aria-label="label">
    <router-link
      v-for="tab in tabs"
      :key="tab.to"
      :to="tab.to"
      class="section-tab"
      :class="{ active: isActive(tab) }"
    >
      {{ tab.label }}
    </router-link>
  </nav>
</template>

<script setup>
import { useRoute } from 'vue-router'

defineProps({
  label: { type: String, default: '分区' },
  tabs: { type: Array, required: true }
})

const route = useRoute()

function isActive(tab) {
  if (typeof tab.active === 'function') return tab.active(route.path)
  return route.path === tab.to
}
</script>

<style scoped>
.section-tabs {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--sau-border);
  border-radius: var(--sau-radius-md);
  background: var(--sau-surface-sunken);
  overflow-x: auto;
  scrollbar-width: none;

  &::-webkit-scrollbar {
    display: none;
  }
}

.section-tab {
  position: relative;
  padding: 0 11px;
  height: 24px;
  display: inline-flex;
  align-items: center;
  flex-shrink: 0;
  border-radius: var(--sau-radius-sm);
  color: var(--sau-text-muted);
  font-size: var(--sau-fs-sm);
  font-weight: 500;
  white-space: nowrap;
  transition: color 0.15s ease, background-color 0.15s ease;

  &:hover {
    color: var(--sau-text);
  }

  &.active {
    background: var(--sau-surface);
    color: var(--sau-text);
    font-weight: 600;
    box-shadow: var(--sau-shadow-xs), inset 0 0 0 1px var(--sau-border);
  }
}
</style>

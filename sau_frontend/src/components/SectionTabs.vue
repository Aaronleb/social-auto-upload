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
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 0 2px;
  border-bottom: 1px solid var(--sau-border);
  overflow-x: auto;
  scrollbar-width: none;

  &::-webkit-scrollbar {
    display: none;
  }
}

.section-tab {
  position: relative;
  padding: 4px 10px 6px;
  flex-shrink: 0;
  color: var(--sau-text-secondary);
  font-size: var(--sau-fs-body);
  font-weight: 500;
  border-radius: var(--sau-radius-sm) var(--sau-radius-sm) 0 0;
  transition: color 0.16s ease, background-color 0.16s ease;

  &:hover {
    color: var(--sau-text);
    background: var(--sau-surface-sunken);
  }

  &.active {
    color: var(--sau-primary);

    &::after {
      content: '';
      position: absolute;
      left: 10px;
      right: 10px;
      bottom: -1px;
      height: 2px;
      border-radius: 2px 2px 0 0;
      background: var(--sau-primary);
    }
  }
}
</style>

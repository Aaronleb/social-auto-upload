<template>
  <section class="panel section-card">
    <header v-if="title || $slots.extra" class="panel-head">
      <div class="head-title">
        <el-icon v-if="icon" class="head-icon"><component :is="icon" /></el-icon>
        <h3>{{ title }}</h3>
        <slot name="title-extra" />
      </div>
      <div v-if="$slots.extra" class="head-extra">
        <slot name="extra" />
      </div>
    </header>
    <div class="panel-body" :class="{ 'is-flush': !padded, 'is-tight': tight }">
      <slot />
    </div>
  </section>
</template>

<script setup>
defineProps({
  title: { type: String, default: '' },
  icon: { type: [Object, Function], default: null },
  padded: { type: Boolean, default: true },
  tight: { type: Boolean, default: false }
})
</script>

<style scoped>
.section-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.head-title {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}

.head-icon {
  font-size: 14px;
  color: var(--sau-text-muted);
  flex-shrink: 0;
}

.head-title h3 {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>

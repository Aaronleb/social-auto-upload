<template>
  <div class="page-header">
    <div class="page-heading">
      <p v-if="eyebrow" class="page-eyebrow">{{ eyebrow }}</p>
      <div class="title-row">
        <h1>{{ title }}</h1>
        <slot name="badge" />
      </div>
      <p v-if="desc" class="desc">{{ desc }}</p>
    </div>
    <div class="head-right">
      <slot name="sub" />
      <div v-if="$slots.actions" class="actions">
        <slot name="actions" />
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  title: { type: String, required: true },
  desc: { type: String, default: '' },
  eyebrow: { type: String, default: '' }
})
</script>

<style scoped>
.page-eyebrow {
  margin: 0 0 5px;
  font-size: var(--sau-fs-xs);
  font-weight: 600;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--sau-text-muted);
}

.head-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: flex-end;
}
</style>

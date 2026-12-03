<template>
  <div class="page-header">
    <div class="page-heading">
      <div class="title-row">
        <h1>{{ title }}</h1>
        <slot name="badge" />
      </div>
      <p v-if="desc" class="desc">{{ desc }}</p>
    </div>
    <div v-if="$slots.actions" class="actions">
      <slot name="actions" />
    </div>
  </div>
</template>

<script setup>
defineProps({
  title: { type: String, required: true },
  desc: { type: String, default: '' }
})
</script>

<style scoped>
.title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
</style>

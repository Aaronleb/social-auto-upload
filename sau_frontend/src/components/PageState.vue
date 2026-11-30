<template>
  <div v-if="loading" class="state">
    <el-skeleton :rows="4" animated />
  </div>
  <el-alert
    v-else-if="error"
    :title="error"
    type="error"
    show-icon
    :closable="false"
    class="state"
  />
  <el-empty v-else-if="empty" :description="emptyText" class="state">
    <slot name="empty-action" />
  </el-empty>
  <slot v-else />
</template>

<script setup>
defineProps({
  loading: Boolean,
  error: { type: String, default: '' },
  empty: Boolean,
  emptyText: { type: String, default: '暂无数据' }
})
</script>

<style scoped>
.state {
  margin: 8px 0 12px;
}
</style>

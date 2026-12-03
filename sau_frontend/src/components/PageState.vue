<template>
  <div v-if="loading" class="state state-pad">
    <el-skeleton :rows="4" animated />
  </div>
  <el-alert
    v-else-if="error"
    :title="error"
    type="error"
    show-icon
    :closable="false"
    class="state state-pad"
  />
  <div v-else-if="empty" class="state">
    <slot name="empty">
      <el-empty :description="emptyText" />
    </slot>
  </div>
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
.state-pad {
  margin: 12px 18px;
}
</style>

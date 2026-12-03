<template>
  <el-popover placement="bottom-end" :width="208" trigger="click">
    <template #reference>
      <el-button size="small">
        <el-icon class="cs-icon"><SetUp /></el-icon>
        列设置
      </el-button>
    </template>

    <div class="cs-head">显示列</div>
    <div class="cs-list">
      <label
        v-for="col in columns"
        :key="col.key"
        class="cs-item"
        :class="{ locked: col.locked }"
      >
        <el-checkbox
          :model-value="isVisible(col.key)"
          :disabled="col.locked"
          @change="toggle(col.key)"
        />
        <span>{{ col.title }}</span>
      </label>
    </div>
    <div class="cs-foot">
      <el-button link type="primary" size="small" @click="reset">重置</el-button>
    </div>
  </el-popover>
</template>

<script setup>
import { SetUp } from '@element-plus/icons-vue'

defineProps({
  columns: { type: Array, required: true },
  isVisible: { type: Function, required: true },
  toggle: { type: Function, required: true },
  reset: { type: Function, required: true }
})
</script>

<style scoped>
.cs-icon {
  margin-right: 4px;
  font-size: 13px;
}

.cs-head {
  font-size: var(--sau-fs-xs);
  color: var(--sau-text-muted);
  letter-spacing: 0.06em;
  text-transform: uppercase;
  padding-bottom: 6px;
  border-bottom: 1px solid var(--sau-border-subtle);
}

.cs-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 6px 0;
  max-height: 260px;
  overflow: auto;
}

.cs-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 3px 2px;
  border-radius: var(--sau-radius-sm);
  font-size: var(--sau-fs-body);
  color: var(--sau-text-secondary);
  cursor: pointer;
}

.cs-item:hover {
  background: var(--sau-surface-sunken);
}

.cs-item.locked {
  color: var(--sau-text-muted);
  cursor: default;
}

.cs-foot {
  display: flex;
  justify-content: flex-end;
  padding-top: 4px;
  border-top: 1px solid var(--sau-border-subtle);
}
</style>

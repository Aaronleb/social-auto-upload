import { computed, ref, watch } from 'vue'

/**
 * 表格列显隐（按 storageKey 持久化到 localStorage）
 * @param {string} storageKey 例如 'columns:campaign'
 * @param {Array<{key:string,title:string,locked?:boolean}>} allColumns
 */
export function useColumns(storageKey, allColumns) {
  const defaults = allColumns.map((c) => !c.locked)

  const read = () => {
    try {
      const raw = localStorage.getItem(storageKey)
      if (!raw) return defaults
      const saved = JSON.parse(raw)
      if (!Array.isArray(saved) || saved.length !== allColumns.length) return defaults
      // locked 列强制可见
      return allColumns.map((c, i) => (c.locked ? true : Boolean(saved[i])))
    } catch {
      return defaults
    }
  }

  const visible = ref(read())

  const visibleMap = computed(() =>
    Object.fromEntries(allColumns.map((c, i) => [c.key, visible.value[i]]))
  )

  const isVisible = (key) => visibleMap.value[key] !== false
  const lockedOf = (key) => Boolean(allColumns.find((c) => c.key === key)?.locked)

  const toggle = (key) => {
    const idx = allColumns.findIndex((c) => c.key === key)
    if (idx === -1 || allColumns[idx].locked) return
    const next = [...visible.value]
    next[idx] = !next[idx]
    // 至少保留一列
    if (!next.some(Boolean)) return
    visible.value = next
  }

  const reset = () => {
    visible.value = defaults
  }

  watch(
    visible,
    (val) => {
      try {
        localStorage.setItem(storageKey, JSON.stringify(val))
      } catch {
        /* 忽略隐私模式写入失败 */
      }
    },
    { deep: true }
  )

  const visibleColumns = computed(() =>
    allColumns.filter((c, i) => visible.value[i])
  )

  return { isVisible, toggle, reset, visibleColumns, lockedOf }
}

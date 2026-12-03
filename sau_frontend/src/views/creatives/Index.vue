<template>
  <MaterialsPanel :initial-kind="kind" hide-kind-filter />
</template>

<script setup>
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MaterialsPanel from '@/components/panels/MaterialsPanel.vue'

const route = useRoute()
const router = useRouter()

const LIB_KINDS = ['all', 'video', 'image', 'file']
const kind = computed(() => {
  const lib = String(route.params.lib || 'all')
  return LIB_KINDS.includes(lib) ? lib : 'all'
})

watch(
  () => route.params.lib,
  (lib) => {
    if (lib && !LIB_KINDS.includes(String(lib))) {
      router.replace('/creatives/all')
    }
  },
  { immediate: true }
)
</script>

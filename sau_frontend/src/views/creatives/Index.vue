<template>
  <PostsLibrary v-if="isPosts" />
  <MaterialsPanel v-else :initial-kind="kind" hide-kind-filter />
</template>

<script setup>
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MaterialsPanel from '@/components/panels/MaterialsPanel.vue'
import PostsLibrary from '@/views/creatives/PostsLibrary.vue'

const route = useRoute()
const router = useRouter()

const LIB_KINDS = ['all', 'video', 'image', 'file', 'posts']
const isPosts = computed(() => String(route.params.lib || 'all') === 'posts')
const kind = computed(() => {
  const lib = String(route.params.lib || 'all')
  return LIB_KINDS.includes(lib) && lib !== 'posts' ? lib : 'all'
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

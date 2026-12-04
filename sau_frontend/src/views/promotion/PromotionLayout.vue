<template>
  <div class="module-shell">
    <router-view :platform="platform" />
  </div>
</template>

<script setup>
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { CHANNEL_MAP, isSummary } from '@/config/channels'

const route = useRoute()
const router = useRouter()

const channel = computed(() => String(route.params.channel || 'summary'))
const platform = computed(() => (isSummary(channel.value) ? '' : channel.value))

watch(
  channel,
  (val) => {
    if (!isSummary(val) && !CHANNEL_MAP[val]) {
      router.replace('/promotion/summary/post')
    }
  },
  { immediate: true }
)
</script>

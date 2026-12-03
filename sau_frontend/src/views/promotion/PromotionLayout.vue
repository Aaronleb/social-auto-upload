<template>
  <div class="module-shell">
    <SectionTabs v-if="showSections" label="推广" :tabs="sectionTabs" />
    <router-view :platform="platform" />
  </div>
</template>

<script setup>
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import SectionTabs from '@/components/SectionTabs.vue'
import { CHANNEL_MAP, isSummary } from '@/config/channels'

const route = useRoute()
const router = useRouter()

const channel = computed(() => String(route.params.channel || 'summary'))
const platform = computed(() => (isSummary(channel.value) ? '' : channel.value))
const section = computed(() => {
  const prefix = `/promotion/${channel.value}/`
  const rest = route.path.startsWith(prefix) ? route.path.slice(prefix.length) : 'post'
  return rest || 'post'
})

const showSections = computed(() => section.value === 'post' || section.value === 'campaign')

const sectionTabs = computed(() => [
  {
    label: '已发布',
    to: `/promotion/${channel.value}/post`,
    active: (path) => /\/promotion\/[^/]+\/post(?:\/|$)/.test(path)
  },
  {
    label: '发布任务',
    to: `/promotion/${channel.value}/campaign`,
    active: (path) => path.includes('/campaign')
  }
])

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

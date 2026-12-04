<template>
  <SectionTabs label="发布" :tabs="tabs" />
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import SectionTabs from '@/components/SectionTabs.vue'

const route = useRoute()

const channel = computed(() => String(route.params.channel || 'summary'))

const tabs = computed(() => [
  {
    label: '平台作品',
    to: `/promotion/${channel.value}/post`,
    active: (path) => /\/promotion\/[^/]+\/post(?:\/|$)/.test(path)
  },
  {
    label: '发布批次',
    to: `/promotion/${channel.value}/campaign`,
    active: (path) => /\/promotion\/[^/]+\/campaign(?:\/|$)/.test(path)
  }
])
</script>

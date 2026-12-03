<template>
  <JobsPanel :platform="platform" />
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import JobsPanel from '@/components/panels/JobsPanel.vue'

const route = useRoute()
const platform = computed(() => String(route.query.platform || ''))
</script>

<template>
  <PublishForm :platform="platform" />
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { isSummary } from '@/config/channels'
import PublishForm from '@/components/panels/PublishForm.vue'

const route = useRoute()
const platform = computed(() => (isSummary(route.params.channel) ? '' : String(route.params.channel)))
</script>

<template>
  <AccountsPanel :platform="platform" />
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { isSummary } from '@/config/channels'
import AccountsPanel from '@/components/panels/AccountsPanel.vue'

const route = useRoute()
const platform = computed(() => (isSummary(route.params.channel) ? '' : String(route.params.channel)))
</script>

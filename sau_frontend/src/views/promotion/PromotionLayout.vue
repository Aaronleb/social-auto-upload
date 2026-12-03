<template>
  <div class="promo">
    <div class="channel-head">
      <div class="ch-left">
        <span class="ch-mark" :style="{ background: mark.color }">{{ mark.short }}</span>
        <div class="ch-titles">
          <h2>{{ mark.name }}</h2>
          <span class="cell-sub">{{ subtitle }}</span>
        </div>
      </div>
    </div>

    <nav class="dim-tabs" aria-label="渠道内视图">
      <router-link
        v-for="t in PROMOTION_TABS"
        :key="t.key"
        :to="`/promotion/${channel}/${t.key}`"
        class="dim-tab"
        :class="{ active: isActive(t.key) }"
      >
        {{ t.title }}
      </router-link>
    </nav>

    <router-view :platform="platform" />
  </div>
</template>

<script setup>
import { computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  CHANNEL_MAP,
  PROMOTION_TABS,
  SUMMARY_CHANNEL,
  channelName,
  channelShort,
  channelColor,
  isSummary
} from '@/config/channels'

const route = useRoute()

const channel = computed(() => String(route.params.channel || 'summary'))
const platform = computed(() => (isSummary(channel.value) ? '' : channel.value))

const mark = computed(() => ({
  name: channelName(channel.value),
  short: channelShort(channel.value),
  color: channelColor(channel.value)
}))

const subtitle = computed(() =>
  isSummary(channel.value) ? '所有渠道汇总' : '渠道视图'
)

const isActive = (key) => String(route.path).includes(`/${key}`)

/* 非法渠道回落到汇总 */
watch(
  channel,
  (val) => {
    if (!isSummary(val) && !CHANNEL_MAP[val]) {
      router.replace('/promotion/summary/overview')
    }
  },
  { immediate: true }
)
</script>

<style scoped>
.promo {
  display: flex;
  flex-direction: column;
  gap: var(--sau-space-4);
  min-width: 0;
}

.channel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.ch-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.ch-mark {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  border-radius: var(--sau-radius-md);
  color: #fff;
  font-size: var(--sau-fs-sm);
  font-weight: 600;
}

.ch-titles {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;

  h2 {
    margin: 0;
    font-size: 18px;
    font-weight: 600;
    letter-spacing: -0.01em;
    color: var(--sau-text);
  }
}

.dim-tabs {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 0 2px;
  border-bottom: 1px solid var(--sau-border);
  overflow-x: auto;
  scrollbar-width: none;

  &::-webkit-scrollbar {
    display: none;
  }
}

.dim-tab {
  position: relative;
  padding: 8px 12px 10px;
  flex-shrink: 0;
  color: var(--sau-text-secondary);
  font-size: var(--sau-fs-body);
  font-weight: 500;
  border-radius: var(--sau-radius-sm) var(--sau-radius-sm) 0 0;
  transition: color 0.16s ease, background-color 0.16s ease;

  &:hover {
    color: var(--sau-text);
    background: var(--sau-surface-sunken);
  }

  &.active {
    color: var(--sau-primary);

    &::after {
      content: '';
      position: absolute;
      left: 10px;
      right: 10px;
      bottom: -1px;
      height: 2px;
      border-radius: 2px 2px 0 0;
      background: var(--sau-primary);
    }
  }
}

.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}
</style>

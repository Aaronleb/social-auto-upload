<template>
  <div class="page">
    <PageHeader title="平台能力" desc="已接入渠道的登录方式、内容类型与扩展字段">
      <template #actions>
        <el-button :loading="loading" @click="load">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          刷新
        </el-button>
      </template>
    </PageHeader>

    <SectionCard title="能力矩阵" :icon="Grid" :padded="false">
      <template #extra>
        <span class="cell-sub">共 {{ platforms.length }} 个渠道</span>
      </template>

      <PageState :loading="loading" :empty="!platforms.length" empty-text="暂无平台数据">
        <el-table :data="platforms">
          <el-table-column label="渠道" min-width="170">
            <template #default="{ row }">
              <div class="platform-cell">
                <span class="p-dot" :style="{ background: channelColor(row.id) }" />
                <div class="p-meta">
                  <strong>{{ row.name }}</strong>
                  <span class="cell-sub mono">{{ row.id }}</span>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="网页登录" width="110">
            <template #default="{ row }">
              <el-tag size="small" :type="row.web_login ? 'success' : 'info'">
                {{ row.web_login ? '支持' : 'CLI' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="视频" width="90">
            <template #default="{ row }">
              <span class="cap" :class="{ on: row.supports_video }">
                <i />
                {{ row.supports_video ? '支持' : '—' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="图文" width="90">
            <template #default="{ row }">
              <span class="cap" :class="{ on: row.supports_note }">
                <i />
                {{ row.supports_note ? '支持' : '—' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="定时" width="90">
            <template #default="{ row }">
              <span class="cap" :class="{ on: row.supports_schedule }">
                <i />
                {{ row.supports_schedule ? '支持' : '—' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="扩展字段" min-width="260">
            <template #default="{ row }">
              <div class="field-tags">
                <el-tag
                  v-for="f in row.extra_fields || []"
                  :key="f"
                  size="small"

                  type="info"
                >
                  {{ f }}
                </el-tag>
                <span v-if="!(row.extra_fields || []).length" class="cell-sub">-</span>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </PageState>
    </SectionCard>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { Grid, Refresh } from '@element-plus/icons-vue'
import { accountApi } from '@/api/account'
import { channelColor } from '@/config/channels'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'
import PageState from '@/components/PageState.vue'

const platforms = ref([])
const loading = ref(false)

const load = async () => {
  loading.value = true
  try {
    const res = await accountApi.getPlatforms()
    platforms.value = res.data || []
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.btn-icon {
  margin-right: 4px;
  font-size: 14px;
}

.cap {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: var(--sau-fs-sm);
  color: var(--sau-text-muted);
}

.cap i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #cfccc3;
  flex-shrink: 0;
}

.cap.on {
  color: var(--sau-text-secondary);
}

.cap.on i {
  background: var(--sau-success);
}

.platform-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}

.p-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.p-meta {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.p-meta strong {
  font-weight: 500;
  color: var(--sau-text);
}

.field-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
</style>

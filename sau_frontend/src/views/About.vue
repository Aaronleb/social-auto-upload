<template>
  <div class="page">
    <PageHeader title="关于" desc="Web 控制台与 sau CLI 共用同一套发布实现" />

    <div class="about-grid">
      <SectionCard title="构成" :icon="InfoFilled">
        <p class="about-p">
          本后台基于 <code class="mono">sau_commands</code> / <code class="mono">uploader</code>，
          界面为控制台式侧栏布局（Vue 3 + Element Plus），与 CLI 共用 cookie 与素材目录。
        </p>
        <ul class="about-list">
          <li><span>Cookie</span><code class="mono">cookies/{platform}_{account}.json</code></li>
          <li><span>素材</span><code class="mono">media/web_uploads/</code></li>
          <li><span>任务</span><code class="mono">db/web_jobs.db</code></li>
          <li><span>互动</span><code class="mono">db/web_inbox.db</code></li>
        </ul>
      </SectionCard>

      <SectionCard title="入口与文档" :icon="Link">
        <ul class="link-list">
          <li>
            <div class="link-meta">
              <strong>API 文档</strong>
              <span class="cell-sub">FastAPI 自动生成的 OpenAPI 页面</span>
            </div>
            <el-link type="primary" href="http://127.0.0.1:5409/docs" target="_blank">打开</el-link>
          </li>
          <li>
            <div class="link-meta">
              <strong>运行命令</strong>
              <span class="cell-sub">本机启动 API 服务</span>
            </div>
            <code class="mono">python -m web_api</code>
          </li>
          <li>
            <div class="link-meta">
              <strong>使用说明</strong>
              <span class="cell-sub">后台功能与安全说明</span>
            </div>
            <code class="mono">docs/web-admin.md</code>
          </li>
        </ul>
        <p class="about-note">
          支持平台：抖音 / 快手 / 小红书 / 视频号 / B站 / 微博 / 百家号 / 支付宝生活号 / 虎扑，
          其中 B 站登录需走 CLI。
        </p>
      </SectionCard>
    </div>
  </div>
</template>

<script setup>
import { InfoFilled, Link } from '@element-plus/icons-vue'
import PageHeader from '@/components/PageHeader.vue'
import SectionCard from '@/components/SectionCard.vue'
</script>

<style scoped>
.about-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--sau-space-4);
  align-items: start;
}

@media (max-width: 1100px) {
  .about-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.about-p {
  margin: 0 0 14px;
  font-size: var(--sau-fs-body);
  line-height: 1.7;
  color: var(--sau-text-secondary);
}

code.mono {
  padding: 1px 5px;
  border-radius: var(--sau-radius-xs);
  background: var(--sau-surface-sunken);
  color: var(--sau-text-secondary);
  font-size: var(--sau-fs-sm);
}

.about-list {
  display: flex;
  flex-direction: column;
}

.about-list li {
  display: grid;
  grid-template-columns: 64px minmax(0, 1fr);
  align-items: center;
  gap: 12px;
  padding: 8px 0;
  border-bottom: 1px solid var(--sau-border-subtle);
  font-size: var(--sau-fs-sm);

  &:last-child {
    border-bottom: 0;
  }

  span {
    color: var(--sau-text-muted);
  }

  code.mono {
    justify-self: start;
    font-size: 11px;
  }
}

.link-list {
  display: flex;
  flex-direction: column;
}

.link-list li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--sau-border-subtle);

  &:last-child {
    border-bottom: 0;
  }
}

.link-meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;

  strong {
    font-size: var(--sau-fs-body);
    font-weight: 500;
    color: var(--sau-text);
  }
}

.about-note {
  margin: 14px 0 0;
  padding-top: 12px;
  border-top: 1px solid var(--sau-border-subtle);
  font-size: var(--sau-fs-sm);
  line-height: 1.7;
  color: var(--sau-text-muted);
}
</style>

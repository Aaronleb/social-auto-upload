<template>
  <div class="page">
    <div class="page-header">
      <div>
        <h1>关于</h1>
        <p class="desc">Web 控制台与 sau CLI 共用同一套发布实现</p>
      </div>
    </div>

    <div class="panel panel-body about">
      <p>本后台基于 <code>sau_commands</code> / <code>uploader</code>，界面为 Vben 风格侧栏布局（Element Plus）。</p>
      <ul>
        <li>Cookie：<code>cookies/{platform}_{account}.json</code></li>
        <li>素材：<code>media/web_uploads/</code></li>
        <li>任务：<code>db/web_jobs.db</code>（重启不丢历史）</li>
        <li>API：<code>python -m web_api</code> → <a href="http://127.0.0.1:5409/docs" target="_blank">/docs</a></li>
        <li>说明：<code>docs/web-admin.md</code></li>
      </ul>
      <p class="note">支持平台：抖音 / 快手 / 小红书 / 视频号 / B站（B 站登录需 CLI）。</p>
    </div>
  </div>
</template>

<style scoped>
.about { line-height: 1.75; }
ul { padding-left: 18px; }
.note { margin-top: 16px; color: #64748b; font-size: 13px; }
</style>

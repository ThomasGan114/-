<template>
  <div class="ui-page notfound-page">
    <div class="ui-empty notfound-box">
      <span class="notfound-code">404</span>
      <p class="ui-empty-title">页面走丢了</p>
      <p class="ui-empty-sub">你访问的页面不存在，或者已经被删除。</p>
      <div class="notfound-actions">
        <router-link to="/" class="ui-btn ui-btn--primary ui-btn--sm">
          <i class="bi bi-house-door" aria-hidden="true"></i>
          返回首页
        </router-link>
        <router-link to="/wall" class="ui-btn ui-btn--sm">去校园墙看看</router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
// 纯展示页面，不需要额外逻辑
</script>

<style scoped>
.notfound-page {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 60vh;
  padding-top: 24px;
}

.notfound-box {
  width: 100%;
  padding: 56px 24px;
}

.notfound-code {
  font-size: 56px;
  line-height: 1;
  font-weight: 800;
  letter-spacing: -0.04em;
  color: var(--ui-brand-text);
  font-variant-numeric: tabular-nums;
}

.notfound-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: center;
  margin-top: 6px;
}

@media (max-width: 480px) {
  .notfound-code {
    font-size: 44px;
  }
}
</style>

<template>
  <header class="ui-page-header">
    <div class="ui-page-header-main">
      <h1 class="ui-page-title">{{ title }}</h1>
      <p v-if="subtitle" class="ui-page-sub">{{ subtitle }}</p>
    </div>
    <div v-if="$slots.actions" class="ui-page-actions">
      <slot name="actions" />
    </div>
  </header>
</template>

<script setup>
defineProps({
  title: { type: String, default: '' },
  subtitle: { type: String, default: '' }
})
</script>

<style scoped>
.ui-page-header-main {
  min-width: 0;
}

.ui-page-actions :deep(> *) {
  flex-shrink: 0;
}

@media (max-width: 480px) {
  .ui-page-actions :deep(.ui-btn) {
    height: 34px;
    padding: 0 12px;
    font-size: 13px;
  }
}
</style>

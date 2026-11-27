<template>
  <div class="ui-page admin-error-log-page">
    <UiPageHeader title="错误日志" subtitle="用于排查后端异常。前端加载或接口出错时也请先看这里。">
      <template #actions>
        <button type="button" class="ui-btn ui-btn--sm" :disabled="loading" @click="loadLogs">
          <i class="bi bi-arrow-clockwise" :class="{ spin: loading }"></i>
          刷新
        </button>
      </template>
    </UiPageHeader>

    <AdminNav />

    <section class="error-stats">
      <div class="ui-card error-stat">
        <strong>{{ logs.length }}</strong>
        <span>错误日志数</span>
      </div>
      <div class="ui-card error-stat">
        <strong>{{ todayErrors }}</strong>
        <span>今日错误</span>
      </div>
      <div class="ui-card error-stat">
        <strong>{{ httpErrors }}</strong>
        <span>HTTP 错误</span>
      </div>
      <div class="ui-card error-stat">
        <strong>{{ systemErrors }}</strong>
        <span>系统错误</span>
      </div>
    </section>

    <div class="error-toolbar ui-card">
      <form class="ui-search error-search" role="search" @submit.prevent="loadLogs">
        <i class="bi bi-search" aria-hidden="true"></i>
        <input v-model="searchQuery" type="search" placeholder="搜索错误内容…" aria-label="搜索错误日志">
      </form>
      <button type="button" class="ui-btn ui-btn--primary ui-btn--sm" @click="loadLogs">
        <i class="bi bi-search" aria-hidden="true"></i>
        搜索
      </button>
    </div>

    <div class="ui-card error-card">
      <div v-if="loading" class="error-loading">
        <span class="ui-spinner" aria-hidden="true"></span>
        <span>加载中…</span>
      </div>
      <div v-else-if="logs.length === 0" class="ui-empty error-empty">
        <i class="bi bi-check-circle" aria-hidden="true"></i>
        <p class="ui-empty-title">暂无错误日志</p>
        <p class="ui-empty-sub">{{ searchQuery ? '换个关键词试试。' : '服务运行正常。' }}</p>
      </div>
      <ul v-else class="error-list">
        <li v-for="(log, index) in logs" :key="`${index}-${String(log).slice(0, 40)}`" class="error-item">
          <span class="error-index">{{ index + 1 }}</span>
          <span class="error-content">{{ log }}</span>
        </li>
      </ul>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import api from '../services/api'
import { toast } from '../utils/toast'
import UiPageHeader from '../components/UiPageHeader.vue'
import AdminNav from '../components/AdminNav.vue'

const loading = ref(false)
const logs = ref([])
const searchQuery = ref('')

const todayErrors = computed(() => {
  // 后端日志时间戳是本地时间，用本地日期统计（toISOString 是 UTC，会差 8 小时）
  const now = new Date()
  const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
  return logs.value.filter((log) => log.includes(today)).length
})

const httpErrors = computed(() => logs.value.filter((log) =>
  log.includes('HTTP') || log.includes('404') || log.includes('500') || log.includes('403')
).length)

const systemErrors = computed(() => logs.value.filter((log) =>
  log.includes('Error') || log.includes('Exception') || log.includes('Traceback')
).length)

const loadLogs = async () => {
  loading.value = true
  try {
    const res = await api.adminGetLog(searchQuery.value)
    if (res.data) {
      logs.value = res.data.log_content || []
    }
  } catch (error) {
    toast.error('加载错误日志失败: ' + (error?.message || '未知错误'))
  } finally {
    loading.value = false
  }
}

onMounted(loadLogs)
</script>

<style scoped>
.admin-error-log-page {
  padding-top: 36px;
}

.error-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 14px;
}

.error-stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 16px;
}

.error-stat strong {
  font-size: 22px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.error-stat span {
  font-size: 12.5px;
  color: var(--ui-ink-3);
}

.error-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  margin-bottom: 12px;
}

.error-search {
  flex: 1;
  min-width: 0;
  height: 40px;
  border: none;
  background: var(--ui-surface-2);
  box-shadow: none;
}

.error-card {
  overflow: hidden;
}

.error-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.error-item {
  display: flex;
  gap: 14px;
  padding: 11px 16px;
  border-bottom: 1px solid var(--ui-line);
  font-family: var(--ui-mono);
  font-size: 12.5px;
  line-height: 1.6;
}

.error-item:last-child {
  border-bottom: none;
}

.error-item:hover {
  background: var(--ui-surface-2);
}

.error-index {
  flex-shrink: 0;
  min-width: 30px;
  color: var(--ui-bad);
  font-weight: 700;
}

.error-content {
  flex: 1;
  min-width: 0;
  color: var(--ui-ink-2);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.error-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 48px 0;
  color: var(--ui-ink-3);
  font-size: 13.5px;
}

.error-empty {
  padding: 52px 20px;
}

.error-empty > i {
  color: var(--ui-ok);
}

.spin {
  animation: ui-spin 900ms linear infinite;
}

@media (max-width: 1024px) {
  .admin-error-log-page {
    padding-top: 22px;
  }
}

@media (max-width: 720px) {
  .error-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }

  .error-toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .error-search {
    width: 100%;
  }
}

@media (max-width: 480px) {
  .admin-error-log-page {
    padding-top: 16px;
  }

  .error-stat {
    padding: 12px;
  }

  .error-stat strong {
    font-size: 19px;
  }
}
</style>

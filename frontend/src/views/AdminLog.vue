<template>
  <div class="ui-page admin-log-page">
    <UiPageHeader title="管理员日志" subtitle="记录审核、删除、公告等管理操作。">
      <template #actions>
        <button type="button" class="ui-btn ui-btn--sm" :disabled="loading" @click="loadLogs">
          <i class="bi bi-arrow-clockwise" :class="{ spin: loading }"></i>
          刷新
        </button>
      </template>
    </UiPageHeader>

    <AdminNav />

    <section class="log-stats">
      <div class="ui-card log-stat">
        <strong>{{ logs.length }}</strong>
        <span>显示日志数</span>
      </div>
      <div class="ui-card log-stat">
        <strong>{{ todayActions }}</strong>
        <span>今日操作</span>
      </div>
      <div class="ui-card log-stat">
        <strong>{{ uniqueAdmins }}</strong>
        <span>活跃管理员</span>
      </div>
    </section>

    <div class="log-toolbar ui-card">
      <form class="ui-search log-search" role="search" @submit.prevent="loadLogs">
        <i class="bi bi-search" aria-hidden="true"></i>
        <input v-model="searchQuery" type="search" placeholder="搜索日志内容…" aria-label="搜索日志">
      </form>
      <button type="button" class="ui-btn ui-btn--primary ui-btn--sm" @click="loadLogs">
        <i class="bi bi-search" aria-hidden="true"></i>
        搜索
      </button>
    </div>

    <div class="ui-card log-card">
      <div v-if="loading" class="log-loading">
        <span class="ui-spinner" aria-hidden="true"></span>
        <span>加载中…</span>
      </div>
      <div v-else-if="logs.length === 0" class="ui-empty log-empty">
        <i class="bi bi-journal" aria-hidden="true"></i>
        <p class="ui-empty-title">暂无日志记录</p>
        <p class="ui-empty-sub">{{ searchQuery ? '换个关键词试试。' : '有管理操作后会记录在这里。' }}</p>
      </div>
      <ul v-else class="log-list">
        <li v-for="(log, index) in logs" :key="`${index}-${String(log).slice(0, 40)}`" class="log-item">
          <span class="log-time">{{ extractTime(log) }}</span>
          <span class="log-content">{{ extractContent(log) }}</span>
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

const todayActions = computed(() => {
  // 后端日志时间戳是本地时间，用本地日期统计（toISOString 是 UTC，会差 8 小时）
  const now = new Date()
  const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
  return logs.value.filter((log) => log.includes(today)).length
})

const uniqueAdmins = computed(() => {
  const admins = new Set()
  logs.value.forEach((log) => {
    const match = log.match(/管理员(\S+)/)
    if (match) admins.add(match[1])
  })
  return admins.size
})

const extractTime = (log) => {
  const match = log.match(/(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})/)
  return match ? match[1] : ''
}

const extractContent = (log) => {
  const match = log.match(/\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\s+(.+)/)
  return match ? match[1] : log
}

const loadLogs = async () => {
  loading.value = true
  try {
    const res = await api.adminGetAdminLog(searchQuery.value)
    if (res.data) {
      logs.value = res.data.log_content || []
    }
  } catch (error) {
    toast.error('加载日志失败: ' + (error?.message || '未知错误'))
  } finally {
    loading.value = false
  }
}

onMounted(loadLogs)
</script>

<style scoped>
.admin-log-page {
  padding-top: 36px;
}

.log-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 14px;
}

.log-stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 16px;
}

.log-stat strong {
  font-size: 22px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.log-stat span {
  font-size: 12.5px;
  color: var(--ui-ink-3);
}

.log-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  margin-bottom: 12px;
}

.log-search {
  flex: 1;
  min-width: 0;
  height: 40px;
  border: none;
  background: var(--ui-surface-2);
  box-shadow: none;
}

.log-card {
  overflow: hidden;
}

.log-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.log-item {
  display: flex;
  gap: 16px;
  padding: 11px 16px;
  border-bottom: 1px solid var(--ui-line);
  font-family: var(--ui-mono);
  font-size: 12.5px;
  line-height: 1.6;
}

.log-item:last-child {
  border-bottom: none;
}

.log-item:hover {
  background: var(--ui-surface-2);
}

.log-time {
  flex-shrink: 0;
  min-width: 142px;
  color: var(--ui-ink-3);
  font-variant-numeric: tabular-nums;
}

.log-content {
  flex: 1;
  min-width: 0;
  color: var(--ui-ink-2);
  overflow-wrap: anywhere;
}

.log-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 48px 0;
  color: var(--ui-ink-3);
  font-size: 13.5px;
}

.log-empty {
  padding: 52px 20px;
}

.spin {
  animation: ui-spin 900ms linear infinite;
}

@media (max-width: 1024px) {
  .admin-log-page {
    padding-top: 22px;
  }
}

@media (max-width: 720px) {
  .log-stats {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
  }

  .log-item {
    flex-direction: column;
    gap: 2px;
  }

  .log-time {
    min-width: 0;
  }

  .log-toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .log-search {
    width: 100%;
  }
}

@media (max-width: 480px) {
  .admin-log-page {
    padding-top: 16px;
  }

  .log-stat {
    padding: 12px;
  }

  .log-stat strong {
    font-size: 19px;
  }

  .log-stat span {
    font-size: 11.5px;
  }
}
</style>

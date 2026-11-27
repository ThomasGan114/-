<template>
  <div class="ui-page admin-page">
    <UiPageHeader title="仪表盘" :subtitle="`欢迎回来，${username}。这里是深高园校园墙的管理后台。`">
      <template #actions>
        <button type="button" class="ui-btn ui-btn--sm" @click="refreshAll">
          <i class="bi bi-arrow-clockwise" :class="{ 'spin': refreshing }"></i>
          刷新
        </button>
      </template>
    </UiPageHeader>

    <AdminNav />

    <!-- 数据统计 -->
    <section class="admin-stats">
      <div class="ui-card admin-stat">
        <span class="admin-stat-icon admin-stat-icon--brand"><i class="bi bi-chat-dots" aria-hidden="true"></i></span>
        <div class="admin-stat-body">
          <span class="admin-stat-label">总留言数</span>
          <strong class="admin-stat-value">{{ stats.totalMessages }}</strong>
        </div>
      </div>
      <div class="ui-card admin-stat">
        <span class="admin-stat-icon admin-stat-icon--ok"><i class="bi bi-calendar-check" aria-hidden="true"></i></span>
        <div class="admin-stat-body">
          <span class="admin-stat-label">今日留言</span>
          <strong class="admin-stat-value">{{ stats.todayMessages }}</strong>
        </div>
      </div>
      <div class="ui-card admin-stat">
        <span class="admin-stat-icon admin-stat-icon--warn"><i class="bi bi-patch-check" aria-hidden="true"></i></span>
        <div class="admin-stat-body">
          <span class="admin-stat-label">已审核</span>
          <strong class="admin-stat-value">{{ stats.approvedMessages }}</strong>
        </div>
      </div>
    </section>

    <!-- 快捷入口 -->
    <section class="admin-section">
      <h2 class="ui-section-title">快捷入口</h2>
      <div class="admin-quick-grid">
        <router-link to="/admin/wall" class="ui-card admin-quick">
          <span class="admin-quick-icon"><i class="bi bi-chat-square-text" aria-hidden="true"></i></span>
          <span class="admin-quick-text">
            <strong>留言管理</strong>
            <small>审核、删除、清理附件</small>
          </span>
          <i class="bi bi-chevron-right admin-quick-arrow" aria-hidden="true"></i>
        </router-link>
        <router-link to="/admin/notice" class="ui-card admin-quick">
          <span class="admin-quick-icon"><i class="bi bi-megaphone" aria-hidden="true"></i></span>
          <span class="admin-quick-text">
            <strong>公告管理</strong>
            <small>发布首页公告</small>
          </span>
          <i class="bi bi-chevron-right admin-quick-arrow" aria-hidden="true"></i>
        </router-link>
        <router-link to="/admin/log" class="ui-card admin-quick">
          <span class="admin-quick-icon"><i class="bi bi-journal-text" aria-hidden="true"></i></span>
          <span class="admin-quick-text">
            <strong>操作日志</strong>
            <small>查看管理操作记录</small>
          </span>
          <i class="bi bi-chevron-right admin-quick-arrow" aria-hidden="true"></i>
        </router-link>
        <router-link to="/admin/error_log" class="ui-card admin-quick">
          <span class="admin-quick-icon"><i class="bi bi-exclamation-triangle" aria-hidden="true"></i></span>
          <span class="admin-quick-text">
            <strong>错误日志</strong>
            <small>排查服务端异常</small>
          </span>
          <i class="bi bi-chevron-right admin-quick-arrow" aria-hidden="true"></i>
        </router-link>
      </div>
    </section>

    <!-- 最近操作 -->
    <section class="admin-section">
      <div class="admin-section-head">
        <h2 class="ui-section-title">最近操作</h2>
        <router-link to="/admin/log" class="admin-section-more">
          全部日志
          <i class="bi bi-chevron-right" aria-hidden="true"></i>
        </router-link>
      </div>
      <div class="ui-card admin-table-card">
        <div v-if="loadingLogs" class="admin-loading">
          <span class="ui-spinner" aria-hidden="true"></span>
          <span>加载中…</span>
        </div>
        <div v-else-if="recentLogs.length === 0" class="ui-empty admin-empty">
          <i class="bi bi-journal" aria-hidden="true"></i>
          <p class="ui-empty-title">暂无操作记录</p>
        </div>
        <div v-else class="admin-table-scroll">
          <table class="table table-hover admin-table">
            <thead>
              <tr>
                <th class="admin-col-time">时间</th>
                <th>操作内容</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(log, index) in recentLogs" :key="`${index}-${String(log).slice(0, 40)}`">
                <td class="admin-col-time"><span class="admin-log-time">{{ String(log).slice(0, 19) }}</span></td>
                <td>{{ String(log).slice(20) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '../services/api'
import UiPageHeader from '../components/UiPageHeader.vue'
import AdminNav from '../components/AdminNav.vue'

const username = ref('管理员')
const stats = ref({ totalMessages: 0, todayMessages: 0, approvedMessages: 0 })
const recentLogs = ref([])
const loadingLogs = ref(false)
const refreshing = ref(false)

const loadAdminIdentity = async () => {
  try {
    const res = await api.adminVerify()
    if (res.data && res.data.success && res.data.username) {
      username.value = res.data.username
    }
  } catch (error) {
    console.error('获取登录身份失败:', error)
  }
}

const loadStats = async () => {
  try {
    const res = await api.adminGetStats()
    if (res.data && res.data.success) {
      stats.value.totalMessages = res.data.total_messages ?? 0
      stats.value.todayMessages = res.data.today_messages ?? 0
      stats.value.approvedMessages = res.data.approved_messages ?? 0
    }
  } catch (error) {
    console.error('加载统计数据失败:', error)
  }
}

const loadRecentLogs = async () => {
  loadingLogs.value = true
  try {
    const res = await api.adminGetAdminLog()
    if (res.data && res.data.log_content) {
      recentLogs.value = res.data.log_content.slice(-10).reverse()
    }
  } catch (error) {
    console.error('加载日志失败:', error)
  } finally {
    loadingLogs.value = false
  }
}

const refreshAll = async () => {
  refreshing.value = true
  await Promise.all([loadStats(), loadRecentLogs()])
  refreshing.value = false
}

onMounted(() => {
  loadAdminIdentity()
  loadStats()
  loadRecentLogs()
})
</script>

<style scoped>
.admin-page {
  padding-top: 36px;
}

/* 统计卡 */
.admin-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 26px;
}

.admin-stat {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 18px;
}

.admin-stat-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  flex-shrink: 0;
  border-radius: 13px;
  font-size: 19px;
}

.admin-stat-icon--brand {
  background: var(--ui-brand-soft);
  color: var(--ui-brand-text);
}

.admin-stat-icon--ok {
  background: var(--ui-ok-soft);
  color: var(--ui-ok);
}

.admin-stat-icon--warn {
  background: var(--ui-warn-soft);
  color: var(--ui-warn);
}

.admin-stat-body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.admin-stat-label {
  font-size: 12.5px;
  color: var(--ui-ink-3);
}

.admin-stat-value {
  font-size: 24px;
  font-weight: 800;
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}

/* 区块 */
.admin-section {
  margin-bottom: 26px;
}

.admin-section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.admin-section .ui-section-title {
  margin-bottom: 12px;
}

.admin-section-head .ui-section-title {
  margin-bottom: 0;
}

.admin-section-more {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 13px;
  color: var(--ui-ink-3);
}

.admin-section-more:hover {
  color: var(--ui-brand-text);
}

/* 快捷入口 */
.admin-quick-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.admin-quick {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  color: var(--ui-ink);
}

.admin-quick:hover {
  border-color: var(--ui-line-strong);
  background: var(--ui-surface-2);
}

.admin-quick-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  flex-shrink: 0;
  border-radius: 12px;
  background: var(--ui-brand-soft);
  color: var(--ui-brand-text);
  font-size: 18px;
}

.admin-quick-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.4;
}

.admin-quick-text strong {
  font-size: 14.5px;
  font-weight: 650;
}

.admin-quick-text small {
  font-size: 12px;
  color: var(--ui-ink-3);
}

.admin-quick-arrow {
  margin-left: auto;
  color: var(--ui-ink-3);
  font-size: 13px;
}

/* 表格 */
.admin-table-card {
  overflow: hidden;
}

.admin-table-scroll {
  overflow-x: auto;
}

.admin-table {
  margin: 0;
  font-size: 13.5px;
}

.admin-table th {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ui-ink-3);
  border-bottom-color: var(--ui-line) !important;
  white-space: nowrap;
}

.admin-table td {
  color: var(--ui-ink-2);
  vertical-align: top;
  border-bottom-color: var(--ui-line) !important;
  padding-top: 10px;
  padding-bottom: 10px;
}

.admin-table tbody tr:last-child td {
  border-bottom: none !important;
}

.admin-col-time {
  width: 156px;
  white-space: nowrap;
}

.admin-log-time {
  font-family: var(--ui-mono);
  font-size: 12px;
  color: var(--ui-ink-3);
}

.admin-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 40px 0;
  color: var(--ui-ink-3);
  font-size: 13.5px;
}

.admin-empty {
  padding: 40px 20px;
}

.spin {
  animation: ui-spin 900ms linear infinite;
}

@media (max-width: 1024px) {
  .admin-page {
    padding-top: 22px;
  }
}

@media (max-width: 900px) {
  .admin-stats {
    grid-template-columns: 1fr;
  }

  .admin-quick-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 480px) {
  .admin-page {
    padding-top: 16px;
  }

  .admin-stat {
    padding: 14px;
  }

  .admin-stat-value {
    font-size: 21px;
  }
}
</style>

<template>
  <nav class="admin-nav ui-card" aria-label="后台导航">
    <div class="admin-nav-tabs">
      <router-link
        v-for="item in items"
        :key="item.path"
        :to="item.path"
        class="admin-nav-tab"
        :class="{ 'is-active': isActive(item.path) }"
      >
        <i :class="item.icon" aria-hidden="true"></i>
        <span>{{ item.label }}</span>
      </router-link>
    </div>
    <div class="admin-nav-actions">
      <router-link to="/wall" class="ui-btn ui-btn--ghost ui-btn--sm">
        <i class="bi bi-box-arrow-up-right" aria-hidden="true"></i>
        前台
      </router-link>
      <button type="button" class="ui-btn ui-btn--ghost ui-btn--sm" @click="handleLogout">
        <i class="bi bi-box-arrow-right" aria-hidden="true"></i>
        退出登录
      </button>
    </div>
  </nav>
</template>

<script setup>
import { useRoute, useRouter } from 'vue-router'
import api from '@/services/api'
import { toast } from '@/utils/toast'

const route = useRoute()
const router = useRouter()

const items = [
  { path: '/admin', label: '仪表盘', icon: 'bi bi-speedometer2' },
  { path: '/admin/wall', label: '留言', icon: 'bi bi-chat-square-text' },
  { path: '/admin/polls', label: '投票', icon: 'bi bi-bar-chart' },
  { path: '/admin/notice', label: '公告', icon: 'bi bi-megaphone' },
  { path: '/admin/log', label: '日志', icon: 'bi bi-journal-text' },
  { path: '/admin/error_log', label: '错误日志', icon: 'bi bi-exclamation-triangle' }
]

const isActive = (path) => (path === '/admin' ? route.path === '/admin' : route.path.startsWith(path))

const handleLogout = async () => {
  try {
    await api.adminLogout()
  } catch (error) {
    /* 登出失败也继续清理本地状态 */
  }
  try {
    localStorage.removeItem('admin_user')
    localStorage.removeItem('admin_password')
  } catch (error) {
    /* 忽略隐私模式存储错误 */
  }
  toast.success('已退出登录')
  router.push('/admin/login')
}
</script>

<style scoped>
.admin-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 6px 8px;
  margin-bottom: 20px;
}

.admin-nav-tabs {
  display: flex;
  align-items: center;
  gap: 2px;
  overflow-x: auto;
  scrollbar-width: none;
}

.admin-nav-tabs::-webkit-scrollbar {
  display: none;
}

.admin-nav-tab {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 34px;
  padding: 0 12px;
  border-radius: 10px;
  color: var(--ui-ink-2);
  font-size: 13.5px;
  font-weight: 500;
  white-space: nowrap;
  transition: background-color var(--ui-transition), color var(--ui-transition);
}

.admin-nav-tab i {
  font-size: 15px;
}

.admin-nav-tab:hover {
  background: var(--ui-surface-2);
  color: var(--ui-ink);
}

.admin-nav-tab.is-active {
  background: var(--ui-brand-soft);
  color: var(--ui-brand-text);
  font-weight: 650;
}

.admin-nav-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

@media (max-width: 720px) {
  .admin-nav {
    flex-direction: column;
    align-items: stretch;
    gap: 6px;
    padding: 8px 10px;
  }

  .admin-nav-actions {
    justify-content: flex-end;
    border-top: 1px solid var(--ui-line);
    padding-top: 6px;
  }

  .admin-nav-tab span {
    font-size: 13px;
  }
}
</style>

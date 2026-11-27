import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import * as bootstrap from 'bootstrap'
import App from './App.vue'
import 'bootstrap/dist/css/bootstrap.min.css'
import 'bootstrap-icons/font/bootstrap-icons.css'
import './style.css'
import api from './services/api'
import { initTheme } from './composables/useTheme'


// 旧版本曾把管理员账号/密码明文存进 localStorage，启动时清理这些历史遗留凭据
try {
  localStorage.removeItem('admin_user')
  localStorage.removeItem('admin_password')
} catch (e) {
  // 隐私模式/禁用存储时 localStorage 可能抛错，忽略
}


// 路由配置：所有页面按需懒加载，首屏只加载 Home
const routes = [
  { path: '/', name: 'Home', component: () => import('./views/Home.vue') },
  { path: '/wall', name: 'Wall', component: () => import('./views/Wall.vue') },
  { path: '/wall/message/:id', name: 'MessageDetail', component: () => import('./views/MessageDetail.vue'), props: true },
  { path: '/p/:tag?', name: 'Partition', component: () => import('./views/Partition.vue'), props: true },
  { path: '/vote', name: 'Vote', component: () => import('./views/Vote.vue') },

  { path: '/admin', name: 'Admin', component: () => import('./views/Admin.vue'), meta: { requiresAuth: true } },
  { path: '/admin/login', name: 'AdminLogin', component: () => import('./views/AdminLogin.vue') },
  { path: '/admin/wall', name: 'AdminWall', component: () => import('./views/AdminWall.vue'), meta: { requiresAuth: true } },
  { path: '/admin/polls', name: 'AdminPolls', component: () => import('./views/AdminPolls.vue'), meta: { requiresAuth: true } },
  { path: '/admin/notice', name: 'AdminNotice', component: () => import('./views/AdminNotice.vue'), meta: { requiresAuth: true } },
  { path: '/admin/log', name: 'AdminLog', component: () => import('./views/AdminLog.vue'), meta: { requiresAuth: true } },
  { path: '/admin/error_log', name: 'AdminErrorLog', component: () => import('./views/AdminErrorLog.vue'), meta: { requiresAuth: true } },

  { path: '/:pathMatch(.*)*', name: 'NotFound', component: () => import('./views/NotFound.vue') }
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, savedPosition) {
    // 总是滚动到页面顶部
    return { top: 0 }
  }
})

// 导航守卫：是否登录只能以后端 /api/admin/verify 为准（会话由 HttpOnly 签名 cookie 承载）
router.beforeEach(async (to) => {
  if (!to.meta.requiresAuth) return true
  try {
    const res = await api.adminVerify()
    if (res.data && res.data.success) return true
  } catch (e) {
    // 未登录/网络异常都按未登录处理
  }
  return { path: '/admin/login', query: { redirect: to.fullPath } }
})

// 去掉 CDN 后由 npm 包提供全局 bootstrap（AdminWall.vue 的 `new bootstrap.Modal(...)` 依赖它）
window.bootstrap = bootstrap

// 主题：index.html 已先设置 data-theme，这里同步一次并监听系统主题变化
initTheme()

const app = createApp(App)
app.use(router)


app.mount('#app')

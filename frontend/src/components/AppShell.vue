<template>
  <div class="app-shell">
    <!-- ==================== 桌面端左侧栏 ==================== -->
    <aside class="shell-sidebar" aria-label="主导航">
      <router-link to="/" class="shell-brand">
        <img class="shell-brand-mark" src="/favicon.png" alt="深高园校园墙" />
        <span class="shell-brand-text">
          <strong>深高园校园墙</strong>
          <small>SENIOR HIGH CAMPUS</small>
        </span>
      </router-link>

      <button type="button" class="ui-btn ui-btn--primary shell-publish" @click="openPublish">
        <i class="bi bi-plus-lg" aria-hidden="true"></i>
        发布动态
      </button>

      <nav class="shell-nav">
        <router-link
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="shell-nav-item"
          :class="{ 'is-active': isActive(item.path) }"
        >
          <i :class="item.icon" aria-hidden="true"></i>
          <span>{{ item.label }}</span>
        </router-link>
      </nav>

      <div class="shell-sidebar-foot">
        <div class="shell-theme" role="group" aria-label="主题设置">
          <button
            v-for="option in themeOptions"
            :key="option.value"
            type="button"
            class="shell-theme-btn"
            :class="{ 'is-active': preference === option.value }"
            :title="option.label"
            :aria-label="option.label"
            @click="setPreference(option.value)"
          >
            <i :class="option.icon" aria-hidden="true"></i>
          </button>
        </div>
        <div class="shell-sidebar-meta">
          <p class="shell-school">深圳市高级中学高中园 · 匿名学生社区</p>
          <p class="shell-links">
            <a href="mailto:thomasgan@126.com">联系站长</a>
            <span aria-hidden="true">·</span>
            <router-link to="/admin">管理入口</router-link>
          </p>
        </div>
      </div>
    </aside>

    <!-- ==================== 移动端顶栏 ==================== -->
    <header class="shell-topbar">
      <router-link to="/" class="shell-brand shell-brand--compact">
        <img class="shell-brand-mark" src="/favicon.png" alt="深高园校园墙" />
        <strong>深高园校园墙</strong>
      </router-link>
      <div class="shell-topbar-actions">
        <button
          type="button"
          class="ui-icon-btn"
          :title="isDark ? '切换到浅色模式' : '切换到深色模式'"
          :aria-label="isDark ? '切换到浅色模式' : '切换到深色模式'"
          @click="toggle"
        >
          <i :class="isDark ? 'bi bi-sun' : 'bi bi-moon-stars'" aria-hidden="true"></i>
        </button>
      </div>
    </header>

    <!-- ==================== 主内容 ==================== -->
    <main class="shell-main">
      <div class="shell-content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </div>
    </main>

    <!-- ==================== 移动端底部标签栏 ==================== -->
    <nav class="shell-bottomnav" aria-label="底部导航">
      <router-link
        :to="navItems[0].path"
        class="shell-tab"
        :class="{ 'is-active': isActive(navItems[0].path) }"
      >
        <i :class="navItems[0].icon" aria-hidden="true"></i>
        <span>{{ navItems[0].label }}</span>
      </router-link>
      <router-link
        :to="navItems[1].path"
        class="shell-tab"
        :class="{ 'is-active': isActive(navItems[1].path) }"
      >
        <i :class="navItems[1].icon" aria-hidden="true"></i>
        <span>{{ navItems[1].label }}</span>
      </router-link>

      <div class="shell-fab-slot">
        <button type="button" class="shell-fab" aria-label="发布动态" @click="openPublish">
          <i class="bi bi-plus-lg" aria-hidden="true"></i>
        </button>
        <span class="shell-fab-label">发布</span>
      </div>

      <router-link
        :to="navItems[2].path"
        class="shell-tab"
        :class="{ 'is-active': isActive(navItems[2].path) }"
      >
        <i :class="navItems[2].icon" aria-hidden="true"></i>
        <span>{{ navItems[2].label }}</span>
      </router-link>
      <router-link
        :to="navItems[3].path"
        class="shell-tab"
        :class="{ 'is-active': isActive(navItems[3].path) }"
      >
        <i :class="navItems[3].icon" aria-hidden="true"></i>
        <span>{{ navItems[3].label }}</span>
      </router-link>
    </nav>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useTheme } from '@/composables/useTheme'

const route = useRoute()
const router = useRouter()
const { preference, isDark, setPreference, toggle, options: themeOptions } = useTheme()

const navItems = [
  { path: '/', label: '首页', icon: 'bi bi-house-door' },
  { path: '/wall', label: '校园墙', icon: 'bi bi-chat-quote' },
  { path: '/vote', label: '投票', icon: 'bi bi-bar-chart' },
  { path: '/admin', label: '管理', icon: 'bi bi-shield-check' }
]

const isActive = (path) => {
  if (path === '/') return route.path === '/'
  if (path === '/wall') return route.path === '/wall' || route.path.startsWith('/wall/') || route.path.startsWith('/p/')
  return route.path === path || route.path.startsWith(`${path}/`)
}

const dispatchPublish = () => {
  window.dispatchEvent(new CustomEvent('open-publish-modal'))
}

const openPublish = () => {
  if (route.path === '/wall') {
    dispatchPublish()
    return
  }
  // 其它页面：跳转时带上 publish=1，Wall 挂载后会读取它并自动打开弹窗
  // （用路由参数而不是“跳转后再派发事件”，避免 lazy chunk 还没挂载导致事件丢失）
  router.push({ path: '/wall', query: { ...route.query, publish: '1' } })
}
</script>

<style scoped>
.app-shell {
  min-height: 100vh;
  min-height: 100dvh;
  background: var(--ui-bg);
  color: var(--ui-ink);
}

/* ============================ 桌面侧栏 ============================ */
.shell-sidebar {
  position: fixed;
  inset: 0 auto 0 0;
  z-index: 60;
  display: flex;
  flex-direction: column;
  width: var(--ui-sidebar-width);
  padding: 18px 14px 16px;
  background: var(--ui-bg);
  border-right: 1px solid var(--ui-line);
}

.shell-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 8px;
  color: var(--ui-ink);
}

.shell-brand-mark {
  width: 38px;
  height: 38px;
  flex-shrink: 0;
  border-radius: 999px;
  background: var(--ui-surface);
  box-shadow: 0 0 0 1px var(--ui-line);
  object-fit: contain;
}

.shell-brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
  min-width: 0;
}

.shell-brand-text strong {
  font-size: 15.5px;
  font-weight: 700;
  letter-spacing: -0.01em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.shell-brand-text small {
  font-size: 9.5px;
  letter-spacing: 0.06em;
  font-weight: 600;
  color: var(--ui-ink-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.shell-publish {
  margin: 18px 4px 14px;
  height: 42px;
  border-radius: 14px;
  font-size: 14.5px;
}

.shell-nav {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.shell-nav-item {
  display: flex;
  align-items: center;
  gap: 12px;
  height: 42px;
  padding: 0 14px;
  border-radius: 999px;
  color: var(--ui-ink-2);
  font-size: 14.5px;
  font-weight: 500;
  transition: background-color var(--ui-transition), color var(--ui-transition);
}

.shell-nav-item i {
  font-size: 17px;
  width: 20px;
  text-align: center;
}

.shell-nav-item:hover {
  background: var(--ui-surface-2);
  color: var(--ui-ink);
}

.shell-nav-item.is-active {
  background: var(--ui-surface);
  border: 1px solid var(--ui-line);
  color: var(--ui-ink);
  font-weight: 650;
  box-shadow: var(--ui-shadow-sm);
  padding: 0 13px;
}

.shell-sidebar-foot {
  margin-top: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 0 4px;
}

.shell-theme {
  display: inline-flex;
  gap: 2px;
  padding: 3px;
  border: 1px solid var(--ui-line);
  border-radius: 12px;
  background: var(--ui-surface-2);
}

.shell-theme-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 28px;
  border: none;
  border-radius: 9px;
  background: transparent;
  color: var(--ui-ink-3);
  font-size: 14px;
  transition: background-color var(--ui-transition), color var(--ui-transition);
}

.shell-theme-btn:hover {
  color: var(--ui-ink);
}

.shell-theme-btn.is-active {
  background: var(--ui-surface);
  color: var(--ui-brand-text);
  box-shadow: var(--ui-shadow-sm);
}

.shell-sidebar-meta {
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--ui-ink-3);
}

.shell-school {
  margin: 0;
}

.shell-links {
  display: flex;
  gap: 8px;
  align-items: center;
  margin: 2px 0 0;
}

.shell-links a {
  color: var(--ui-ink-3);
}

.shell-links a:hover {
  color: var(--ui-brand-text);
}

/* ============================ 主内容区 ============================ */
.shell-main {
  margin-left: var(--ui-sidebar-width);
  min-height: 100vh;
  min-height: 100dvh;
}

.shell-content {
  max-width: var(--ui-content-width);
  margin: 0 auto;
  padding: 36px 24px 72px;
}

/* 手机顶栏 / 底部栏默认隐藏 */
.shell-topbar,
.shell-bottomnav {
  display: none;
}

/* ============================ 平板 & 手机 ============================ */
@media (max-width: 1024px) {
  .shell-sidebar {
    display: none;
  }

  .shell-main {
    margin-left: 0;
    padding-top: calc(var(--ui-topbar-height) + env(safe-area-inset-top, 0px));
    padding-bottom: calc(var(--ui-bottomnav-height) + env(safe-area-inset-bottom, 0px) + 8px);
  }

  .shell-content {
    max-width: 720px;
    padding: 20px 16px 32px;
  }

  .shell-topbar {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    z-index: 80;
    display: flex;
    align-items: center;
    justify-content: space-between;
    height: calc(var(--ui-topbar-height) + env(safe-area-inset-top, 0px));
    padding: env(safe-area-inset-top, 0px) 14px 0 16px;
    background: var(--ui-glass);
    -webkit-backdrop-filter: blur(20px);
    backdrop-filter: blur(20px);
    border-bottom: 1px solid var(--ui-line);
  }

  .shell-brand--compact {
    padding: 0;
    gap: 9px;
  }

  .shell-brand--compact .shell-brand-mark {
    width: 30px;
    height: 30px;
  }

  .shell-brand--compact strong {
    font-size: 15px;
    font-weight: 700;
  }

  .shell-topbar-actions {
    display: flex;
    align-items: center;
    gap: 4px;
  }

  .shell-bottomnav {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 80;
    display: flex;
    align-items: flex-end;
    justify-content: space-around;
    height: calc(var(--ui-bottomnav-height) + env(safe-area-inset-bottom, 0px));
    padding: 0 6px env(safe-area-inset-bottom, 0px);
    background: var(--ui-glass);
    -webkit-backdrop-filter: blur(24px);
    backdrop-filter: blur(24px);
    border-top: 1px solid var(--ui-line);
  }

  .shell-tab {
    display: flex;
    flex: 1;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 3px;
    height: var(--ui-bottomnav-height);
    color: var(--ui-ink-3);
    font-size: 10.5px;
    font-weight: 500;
    padding-bottom: 2px;
  }

  .shell-tab i {
    font-size: 19px;
    line-height: 1;
  }

  .shell-tab.is-active {
    color: var(--ui-brand-text);
    font-weight: 650;
  }

  .shell-fab-slot {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-end;
    width: 64px;
    height: var(--ui-bottomnav-height);
    padding-bottom: 2px;
  }

  .shell-fab {
    position: absolute;
    top: -18px;
    left: 50%;
    transform: translateX(-50%);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 54px;
    height: 54px;
    border: 4px solid var(--ui-bg);
    border-radius: 999px;
    background: var(--ui-brand);
    color: #fff;
    font-size: 22px;
    box-shadow: 0 8px 20px -6px rgba(255, 0, 115, 0.7);
    transition: transform var(--ui-transition), background-color var(--ui-transition);
  }

  .shell-fab:hover {
    transform: translateX(-50%) translateY(-1px);
  }

  .shell-fab:active {
    transform: translateX(-50%) scale(0.96);
  }

  .shell-fab-label {
    color: var(--ui-ink-3);
    font-size: 10.5px;
    font-weight: 500;
  }
}

/* 小屏细节 */
@media (max-width: 380px) {
  .shell-content {
    padding-left: 12px;
    padding-right: 12px;
  }

  .shell-brand--compact strong {
    font-size: 14px;
  }
}

/* 支持动态视口高度时，避免手机浏览器地址栏收起时的跳动 */
@supports (height: 100dvh) {
  .shell-main {
    min-height: 100dvh;
  }
}
</style>

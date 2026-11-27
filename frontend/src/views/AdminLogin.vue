<template>
  <div class="ui-page admin-login-page">
    <div class="ui-card login-card">
      <div class="login-brand">
        <img src="/favicon.png" alt="深高园校园墙" class="login-mark" />
        <h1 class="login-title">管理后台登录</h1>
        <p class="login-sub">仅限管理员使用</p>
      </div>

      <form class="login-form" @submit.prevent="handleLogin">
        <label class="login-field">
          <span class="login-label">用户名</span>
          <input
            id="username"
            v-model="formData.username"
            type="text"
            class="ui-input"
            placeholder="请输入用户名"
            autocomplete="username"
            required
          >
        </label>
        <label class="login-field">
          <span class="login-label">密码</span>
          <input
            id="password"
            v-model="formData.password"
            type="password"
            class="ui-input"
            placeholder="请输入密码"
            autocomplete="current-password"
            required
          >
        </label>

        <p v-if="error" class="login-error" role="alert">{{ error }}</p>

        <button type="submit" class="ui-btn ui-btn--primary ui-btn--block ui-btn--lg" :disabled="loading">
          <span v-if="loading" class="ui-spinner login-spinner" aria-hidden="true"></span>
          {{ loading ? '登录中…' : '登录' }}
        </button>
      </form>

      <router-link to="/" class="login-back">
        <i class="bi bi-arrow-left" aria-hidden="true"></i>
        返回首页
      </router-link>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import api from '../services/api'

const router = useRouter()

const formData = ref({ username: '', password: '' })
const loading = ref(false)
const error = ref('')

const handleLogin = async () => {
  loading.value = true
  error.value = ''

  try {
    const response = await api.adminLogin(formData.value)
    if (response.data && response.data.success) {
      // 会话由后端 HttpOnly 签名 cookie 承载，前端不保存任何管理员凭据
      const redirect = router.currentRoute.value.query.redirect
      const target = (typeof redirect === 'string' && redirect.startsWith('/') && !redirect.startsWith('//'))
        ? redirect
        : '/admin'
      router.push(target)
    } else {
      error.value = (response.data && response.data.error) || '用户名或密码错误'
    }
  } catch (err) {
    const backendMessage = err?.response?.data?.error || err?.message
    error.value = (typeof backendMessage === 'string' && backendMessage.trim())
      ? backendMessage
      : '用户名或密码错误'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.admin-login-page {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: calc(100dvh - 140px);
  padding-top: 24px;
}

.login-card {
  width: 100%;
  max-width: 400px;
  padding: 30px 26px 24px;
}

.login-brand {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  margin-bottom: 22px;
}

.login-mark {
  width: 54px;
  height: 54px;
  object-fit: contain;
  border-radius: 999px;
  background: var(--ui-surface-2);
  box-shadow: 0 0 0 1px var(--ui-line);
  margin-bottom: 12px;
}

.login-title {
  font-size: 20px;
  font-weight: 750;
}

.login-sub {
  margin-top: 4px;
  font-size: 13px;
  color: var(--ui-ink-3);
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.login-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.login-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--ui-ink-2);
}

.login-error {
  padding: 9px 12px;
  border-radius: 10px;
  background: var(--ui-bad-soft);
  color: var(--ui-bad);
  font-size: 13px;
}

.login-spinner {
  width: 15px;
  height: 15px;
  border-width: 2px;
  border-top-color: currentColor;
}

.login-back {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  margin-top: 18px;
  font-size: 13px;
  color: var(--ui-ink-3);
}

.login-back:hover {
  color: var(--ui-brand-text);
}

@media (max-width: 480px) {
  .admin-login-page {
    min-height: auto;
    padding-top: 12px;
  }

  .login-card {
    padding: 24px 18px 20px;
  }
}
</style>

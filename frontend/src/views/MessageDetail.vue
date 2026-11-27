<template>
  <div class="ui-page message-detail-page">
    <div class="detail-topbar">
      <router-link to="/wall" class="ui-btn ui-btn--ghost ui-btn--sm">
        <i class="bi bi-arrow-left" aria-hidden="true"></i>
        返回校园墙
      </router-link>
    </div>

    <div v-if="loading" class="detail-loading">
      <span class="ui-spinner" aria-hidden="true"></span>
      <span>正在加载留言…</span>
    </div>

    <MessageCard
      v-else-if="message"
      :message="message"
      :show-all-comment="true"
    />

    <div v-else class="ui-empty detail-error">
      <i class="bi bi-exclamation-triangle" aria-hidden="true"></i>
      <p class="ui-empty-title">无法打开这条留言</p>
      <p class="ui-empty-sub">{{ errorMessage || '加载留言失败，请稍后重试' }}</p>
      <div class="detail-error-actions">
        <button type="button" class="ui-btn ui-btn--sm" @click="loadMessage">重试</button>
        <router-link to="/wall" class="ui-btn ui-btn--primary ui-btn--sm">返回校园墙</router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import api from '../services/api'
import MessageCard from '../components/MessageCard.vue'

const route = useRoute()

const message = ref(null)
const loading = ref(true)
const errorMessage = ref('')

const loadMessage = async () => {
  loading.value = true
  errorMessage.value = ''
  try {
    const response = await api.getMessageDetail(route.params.id)
    if (response.data && response.data.success && response.data.message) {
      message.value = response.data.message
    } else {
      message.value = null
      errorMessage.value = (response.data && (response.data.error || response.data.message)) || '留言不存在或已被删除'
    }
  } catch (error) {
    message.value = null
    errorMessage.value = (error && error.message) || '网络异常，加载留言失败'
  } finally {
    loading.value = false
  }
}

onMounted(loadMessage)
</script>

<style scoped>
.message-detail-page {
  padding-top: 36px;
}

.detail-topbar {
  margin-bottom: 14px;
}

.detail-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 80px 16px;
  color: var(--ui-ink-3);
  font-size: 14px;
}

.detail-error {
  padding: 64px 24px;
}

.detail-error-actions {
  display: flex;
  gap: 10px;
}

@media (max-width: 1024px) {
  .message-detail-page {
    padding-top: 20px;
  }
}

@media (max-width: 480px) {
  .message-detail-page {
    padding-top: 14px;
  }
}
</style>

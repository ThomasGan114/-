<template>
  <div class="ui-page admin-notice-page">
    <UiPageHeader title="公告管理" subtitle="发布后会在首页公告弹窗中展示，访客每月第一次访问时弹出。" />

    <AdminNav />

    <!-- 发布公告 -->
    <section class="notice-section">
      <div class="ui-card ui-card--pad">
        <h2 class="ui-section-title">发布新公告</h2>
        <form class="notice-form" @submit.prevent="submitNotice">
          <textarea
            v-model="noticeContent"
            class="ui-textarea notice-textarea"
            rows="5"
            placeholder="请输入公告内容…"
            maxlength="2000"
            required
          ></textarea>
          <div class="notice-form-actions">
            <span class="ui-faint">{{ noticeContent.length }}/2000</span>
            <button type="submit" class="ui-btn ui-btn--primary" :disabled="submitting || !noticeContent.trim()">
              <span v-if="submitting" class="ui-spinner notice-spinner" aria-hidden="true"></span>
              <i v-else class="bi bi-send" aria-hidden="true"></i>
              {{ submitting ? '发布中…' : '发布公告' }}
            </button>
          </div>
        </form>
      </div>
    </section>

    <!-- 历史公告 -->
    <section class="notice-section">
      <div class="notice-section-head">
        <h2 class="ui-section-title">历史公告</h2>
        <button type="button" class="ui-btn ui-btn--sm" :disabled="loading" @click="loadNotices">
          <i class="bi bi-arrow-clockwise" :class="{ spin: loading }" aria-hidden="true"></i>
          刷新
        </button>
      </div>

      <div v-if="loading" class="notice-loading">
        <span class="ui-spinner" aria-hidden="true"></span>
        <span>加载中…</span>
      </div>

      <div v-else-if="notices.length === 0" class="ui-empty notice-empty">
        <i class="bi bi-inbox" aria-hidden="true"></i>
        <p class="ui-empty-title">暂无公告</p>
        <p class="ui-empty-sub">发布第一条公告吧。</p>
      </div>

      <div v-else class="notice-list">
        <article
          v-for="(notice, index) in notices"
          :key="`${index}-${notice.timestamp || ''}-${String(notice.content || '').slice(0, 40)}`"
          class="ui-card notice-item"
        >
          <div class="notice-item-head">
            <span class="ui-badge ui-badge--brand">{{ notice.user }}</span>
            <span class="notice-time">{{ notice.timestamp }}</span>
          </div>
          <p class="notice-body">{{ notice.content }}</p>
        </article>
      </div>
    </section>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '../services/api'
import { toast } from '../utils/toast'
import UiPageHeader from '../components/UiPageHeader.vue'
import AdminNav from '../components/AdminNav.vue'

const noticeContent = ref('')
const submitting = ref(false)
const loading = ref(false)
const notices = ref([])

const submitNotice = async () => {
  const text = noticeContent.value.trim()
  if (!text) return

  submitting.value = true
  try {
    const res = await api.adminPostNotice(text)
    if (res.data && res.data.success !== false) {
      toast.success('公告发布成功！')
      noticeContent.value = ''
      loadNotices()
    } else {
      toast.error('发布失败: ' + ((res.data && res.data.error) || '未知错误'))
    }
  } catch (error) {
    toast.error('发布失败: ' + (error?.message || '未知错误'))
  } finally {
    submitting.value = false
  }
}

const loadNotices = async () => {
  loading.value = true
  try {
    const res = await api.getNotice()
    const list = (res.data && Array.isArray(res.data.content)) ? res.data.content : []
    notices.value = [...list].reverse()
  } catch (error) {
    toast.error('加载公告失败: ' + (error?.message || '未知错误'))
  } finally {
    loading.value = false
  }
}

onMounted(loadNotices)
</script>

<style scoped>
.admin-notice-page {
  padding-top: 36px;
}

.notice-section {
  margin-bottom: 26px;
}

.notice-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 12px;
}

.notice-textarea {
  min-height: 110px;
  font-size: 14.5px;
  line-height: 1.65;
}

.notice-form-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.notice-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.notice-section-head .ui-section-title {
  margin: 0;
}

.notice-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 40px 0;
  color: var(--ui-ink-3);
  font-size: 13.5px;
}

.notice-empty {
  padding: 44px 20px;
}

.notice-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.notice-item {
  padding: 16px 18px;
  border-left: 3px solid var(--ui-brand);
}

.notice-item-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
  flex-wrap: wrap;
}

.notice-time {
  font-size: 12px;
  color: var(--ui-ink-3);
  font-variant-numeric: tabular-nums;
}

.notice-body {
  font-size: 14px;
  line-height: 1.7;
  color: var(--ui-ink-2);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.notice-spinner {
  width: 14px;
  height: 14px;
  border-width: 2px;
  border-top-color: currentColor;
}

.spin {
  animation: ui-spin 900ms linear infinite;
}

@media (max-width: 1024px) {
  .admin-notice-page {
    padding-top: 22px;
  }
}

@media (max-width: 480px) {
  .admin-notice-page {
    padding-top: 16px;
  }

  .notice-form-actions {
    flex-direction: column-reverse;
    align-items: stretch;
  }
}
</style>

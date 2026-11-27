<template>
  <div class="ui-page partition-page">
    <div class="partition-topbar">
      <router-link to="/wall" class="ui-btn ui-btn--ghost ui-btn--sm">
        <i class="bi bi-arrow-left" aria-hidden="true"></i>
        返回校园墙
      </router-link>
    </div>

    <header class="ui-page-header">
      <div class="ui-page-header-main">
        <h1 class="ui-page-title">{{ tag ? `#${tag}` : '分区' }}</h1>
        <p class="ui-page-sub">{{ tag ? '按标签浏览校园墙内容' : '请选择一个分区' }}</p>
      </div>
      <div class="ui-page-actions">
        <router-link to="/wall" class="ui-btn ui-btn--sm">全部动态</router-link>
      </div>
    </header>

    <div v-if="loading" class="partition-loading">
      <span class="ui-spinner" aria-hidden="true"></span>
      <span>正在加载…</span>
    </div>

    <div v-else-if="loadError" class="ui-empty partition-empty">
      <i class="bi bi-exclamation-triangle" aria-hidden="true"></i>
      <p class="ui-empty-title">加载失败</p>
      <p class="ui-empty-sub">{{ loadError }}</p>
      <button type="button" class="ui-btn ui-btn--primary ui-btn--sm" @click="loadMessages">重试</button>
    </div>

    <div v-else-if="messages.length === 0" class="ui-empty partition-empty">
      <i class="bi bi-tag" aria-hidden="true"></i>
      <p class="ui-empty-title">{{ tag ? `暂无 #${tag} 的留言` : '暂无留言' }}</p>
      <p class="ui-empty-sub">换个标签，或者去校园墙看看全部动态。</p>
    </div>

    <div v-else class="partition-list">
      <MessageCard
        v-for="message in messages"
        :key="message.id"
        :message="message"
      />
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import api from '../services/api'
import MessageCard from '../components/MessageCard.vue'
import { toast } from '../utils/toast'

// 一次最多拉取 200 条，避免过去 end=1000 的全量请求
const FETCH_LIMIT = 200

const route = useRoute()

const tag = ref('')
const messages = ref([])
const loading = ref(true)
const loadError = ref('')

// 快速切换分区时旧请求可能后返回，用序号丢弃过期响应，避免列表串台
let requestSeq = 0

const loadMessages = async () => {
  const seq = ++requestSeq

  loading.value = true
  loadError.value = ''
  // 切换分区先清空旧列表，避免新分区加载期间仍显示上一个分区的留言
  messages.value = []
  tag.value = route.params.tag || ''

  try {
    if (!tag.value) {
      return
    }

    const response = await api.getPartitionMessages(tag.value)
    if (seq !== requestSeq) return

    const messageIds = (response.data && response.data.success && Array.isArray(response.data.data))
      ? response.data.data
      : []

    // 分区里没有留言：直接显示空态，不再请求全量列表
    if (messageIds.length === 0) {
      return
    }

    // 只拉最新的一页，再按分区 id 过滤（后端没有按分区翻页的接口）
    const allMessages = await api.getMessages({
      s: 'newest',
      w: '',
      f: 'all',
      start: 0,
      end: FETCH_LIMIT
    })
    if (seq !== requestSeq) return

    const list = (allMessages.data && Array.isArray(allMessages.data.data))
      ? allMessages.data.data
      : []
    const idSet = new Set(messageIds)
    messages.value = list.filter((message) => idSet.has(message.id))

    // 分区留言数超过本轮拉取量时，明确提示只显示了其中一部分
    if (messageIds.length > FETCH_LIMIT) {
      toast.warning(`该分区共 ${messageIds.length} 条留言，仅显示前 ${messages.value.length} 条`)
    } else if (messages.value.length < messageIds.length) {
      toast.info(`该分区共 ${messageIds.length} 条留言，部分不在最新 ${FETCH_LIMIT} 条中，当前显示 ${messages.value.length} 条`)
    }
  } catch (err) {
    if (seq === requestSeq) {
      loadError.value = err?.message || '加载留言失败，请稍后重试'
    }
  } finally {
    if (seq === requestSeq) {
      loading.value = false
    }
  }
}

onMounted(loadMessages)

watch(() => route.params.tag, loadMessages)
</script>

<style scoped>
.partition-page {
  padding-top: 36px;
}

.partition-topbar {
  margin-bottom: 14px;
}

.partition-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.partition-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 72px 16px;
  color: var(--ui-ink-3);
  font-size: 14px;
}

.partition-empty {
  padding: 64px 24px;
}

@media (max-width: 1024px) {
  .partition-page {
    padding-top: 20px;
  }
}

@media (max-width: 480px) {
  .partition-page {
    padding-top: 14px;
  }

  .partition-list {
    gap: 12px;
  }
}
</style>

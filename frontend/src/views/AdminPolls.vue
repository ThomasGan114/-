<template>
  <div class="ui-page admin-polls-page">
    <UiPageHeader title="投票管理" subtitle="查看全部投票，可结束 / 重新开启 / 删除。删除后不可恢复。">
      <template #actions>
        <button type="button" class="ui-btn ui-btn--sm" :disabled="loading" @click="loadPolls">
          <i class="bi bi-arrow-clockwise" :class="{ spin: loading }"></i>
          刷新
        </button>
      </template>
    </UiPageHeader>

    <AdminNav />

    <div v-if="loading" class="poll-admin-loading">
      <span class="ui-spinner" aria-hidden="true"></span>
      <span>加载中…</span>
    </div>

    <div v-else-if="loadError" class="ui-empty poll-admin-empty">
      <i class="bi bi-exclamation-triangle" aria-hidden="true"></i>
      <p class="ui-empty-title">加载失败</p>
      <p class="ui-empty-sub">{{ loadError }}</p>
      <button type="button" class="ui-btn ui-btn--primary ui-btn--sm" @click="loadPolls">重试</button>
    </div>

    <div v-else-if="polls.length === 0" class="ui-empty poll-admin-empty">
      <i class="bi bi-bar-chart" aria-hidden="true"></i>
      <p class="ui-empty-title">还没有投票</p>
      <p class="ui-empty-sub">用户可在「投票」页发起投票。</p>
    </div>

    <div v-else class="admin-poll-list">
      <article v-for="poll in polls" :key="poll.id" class="ui-card admin-poll">
        <div class="admin-poll-head">
          <div class="admin-poll-title-wrap">
            <p class="admin-poll-title">{{ poll.title }}</p>
            <p class="admin-poll-meta">
              <span>{{ poll.createdAt || '时间未知' }}</span>
              <span class="admin-poll-dot">·</span>
              <span>{{ poll.total }} 人参与</span>
            </p>
          </div>
          <span class="ui-badge" :class="poll.ended ? '' : 'ui-badge--ok'">
            {{ poll.ended ? '已结束' : '进行中' }}
          </span>
        </div>

        <ul class="admin-poll-options">
          <li v-for="option in poll.options" :key="option.id" class="admin-poll-option">
            <span class="admin-option-bar" :style="{ width: percentOf(poll, option) + '%' }" aria-hidden="true"></span>
            <span class="admin-option-text">{{ option.text }}</span>
            <span class="admin-option-count">{{ option.count }} 票 · {{ percentOf(poll, option) }}%</span>
          </li>
        </ul>

        <div class="admin-poll-actions">
          <button
            type="button"
            class="ui-btn ui-btn--sm"
            :disabled="busyPollId === poll.id"
            @click="toggleEnded(poll)"
          >
            <i class="bi" :class="poll.ended ? 'bi-play-circle' : 'bi-stop-circle'" aria-hidden="true"></i>
            {{ poll.ended ? '重新开启' : '结束投票' }}
          </button>
          <button
            type="button"
            class="ui-btn ui-btn--sm ui-btn--danger"
            :disabled="busyPollId === poll.id"
            @click="askDeletePoll(poll)"
          >
            <i class="bi bi-trash" aria-hidden="true"></i>
            删除投票
          </button>
        </div>
      </article>
    </div>

    <Modal
      :visible="deleteVisible"
      title="确认删除投票"
      :show-footer="true"
      max-width="420px"
      @close="deleteVisible = false"
      @update:visible="deleteVisible = $event"
    >
      <p class="delete-tip">删除后该投票与全部票数都会消失，且不可恢复。</p>
      <div class="delete-target">{{ pendingDelete?.title }}</div>
      <template #footer>
        <button type="button" class="ui-btn ui-btn--sm" @click="deleteVisible = false">取消</button>
        <button
          type="button"
          class="ui-btn ui-btn--primary ui-btn--sm"
          :disabled="deleting"
          @click="confirmDelete"
        >
          <span v-if="deleting" class="ui-spinner delete-spinner" aria-hidden="true"></span>
          确认删除
        </button>
      </template>
    </Modal>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '../services/api'
import { toast } from '../utils/toast'
import UiPageHeader from '../components/UiPageHeader.vue'
import AdminNav from '../components/AdminNav.vue'
import Modal from '../components/Modal.vue'

const polls = ref([])
const loading = ref(true)
const loadError = ref('')
const busyPollId = ref('')

const deleteVisible = ref(false)
const pendingDelete = ref(null)
const deleting = ref(false)

const percentOf = (poll, option) => {
  const total = Number(poll.total) || 0
  if (total <= 0) return 0
  return Math.round((Number(option.count || 0) / total) * 100)
}

const loadPolls = async () => {
  loading.value = true
  loadError.value = ''
  try {
    const res = await api.adminGetPolls()
    const data = res.data || {}
    if (data.success === false) {
      loadError.value = data.error || '加载投票失败'
      return
    }
    polls.value = Array.isArray(data.polls) ? data.polls : []
  } catch (error) {
    loadError.value = error?.message || '加载投票失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

const toggleEnded = async (poll) => {
  if (busyPollId.value) return
  busyPollId.value = poll.id
  try {
    const res = await api.adminSetPollEnded(poll.id, !poll.ended)
    const data = res.data || {}
    if (!data.success) {
      toast.error(data.error || '操作失败')
      return
    }
    toast.success(poll.ended ? '已重新开启投票' : '已结束投票')
    await loadPolls()
  } catch (error) {
    toast.error(error?.message || '操作失败')
  } finally {
    busyPollId.value = ''
  }
}

const askDeletePoll = (poll) => {
  pendingDelete.value = poll
  deleteVisible.value = true
}

const confirmDelete = async () => {
  if (deleting.value || !pendingDelete.value) return
  deleting.value = true
  try {
    const res = await api.adminDeletePoll(pendingDelete.value.id)
    const data = res.data || {}
    if (!data.success) {
      toast.error(data.error || '删除失败')
      return
    }
    deleteVisible.value = false
    pendingDelete.value = null
    toast.success('投票已删除')
    await loadPolls()
  } catch (error) {
    toast.error(error?.message || '删除失败')
  } finally {
    deleting.value = false
  }
}

onMounted(loadPolls)
</script>

<style scoped>
.admin-polls-page {
  padding-top: 36px;
}

.poll-admin-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 56px 0;
  color: var(--ui-ink-3);
  font-size: 13.5px;
}

.poll-admin-empty {
  padding: 56px 20px;
}

.admin-poll-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.admin-poll {
  padding: 16px;
}

.admin-poll-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.admin-poll-title-wrap {
  min-width: 0;
}

.admin-poll-title {
  font-size: 15px;
  font-weight: 650;
  line-height: 1.5;
  color: var(--ui-ink);
  overflow-wrap: anywhere;
}

.admin-poll-meta {
  margin-top: 4px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 12px;
  color: var(--ui-ink-3);
  font-variant-numeric: tabular-nums;
}

.admin-poll-dot {
  opacity: 0.6;
}

.admin-poll-options {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 12px 0;
  padding: 0;
  list-style: none;
}

.admin-poll-option {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 32px;
  padding: 4px 10px;
  border-radius: 8px;
  background: var(--ui-surface-2);
  overflow: hidden;
  font-size: 13px;
}

.admin-option-bar {
  position: absolute;
  inset: 0 auto 0 0;
  background: var(--ui-brand-soft-2);
  pointer-events: none;
}

.admin-option-text,
.admin-option-count {
  position: relative;
  z-index: 1;
}

.admin-option-text {
  color: var(--ui-ink);
  overflow-wrap: anywhere;
}

.admin-option-count {
  flex-shrink: 0;
  color: var(--ui-ink-3);
  font-variant-numeric: tabular-nums;
}

.admin-poll-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding-top: 10px;
  border-top: 1px solid var(--ui-line);
}

.delete-tip {
  font-size: 14px;
  color: var(--ui-ink-2);
  margin-bottom: 10px;
}

.delete-target {
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--ui-surface-2);
  font-size: 13.5px;
  color: var(--ui-ink);
  overflow-wrap: anywhere;
}

.delete-spinner {
  width: 14px;
  height: 14px;
  border-width: 2px;
  border-top-color: currentColor;
}

.spin {
  animation: ui-spin 900ms linear infinite;
}

@media (max-width: 1024px) {
  .admin-polls-page {
    padding-top: 22px;
  }
}

@media (max-width: 480px) {
  .admin-polls-page {
    padding-top: 16px;
  }

  .admin-poll {
    padding: 14px;
  }

  .admin-poll-actions .ui-btn {
    flex: 1;
  }
}
</style>

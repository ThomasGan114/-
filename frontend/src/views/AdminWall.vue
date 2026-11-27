<template>
  <div class="ui-page admin-wall-page">
    <UiPageHeader title="留言管理" subtitle="审核、删除留言；删除时会自动清理不再被引用的附件。">
      <template #actions>
        <button type="button" class="ui-btn ui-btn--sm" :disabled="loading" @click="loadMessages">
          <i class="bi bi-arrow-clockwise" :class="{ spin: loading }"></i>
          刷新
        </button>
      </template>
    </UiPageHeader>

    <AdminNav />

    <!-- 工具栏 -->
    <div class="wall-toolbar ui-card">
      <form class="ui-search wall-search" role="search" @submit.prevent="handleSearch">
        <i class="bi bi-search" aria-hidden="true"></i>
        <input v-model="searchQuery" type="search" placeholder="搜索留言内容…" aria-label="搜索留言">
      </form>
      <button type="button" class="ui-btn ui-btn--primary ui-btn--sm" @click="handleSearch">搜索</button>
      <label class="wall-showall">
        <input
          type="checkbox"
          :checked="showAll"
          @change="handleShowAllChange"
        >
        <span>显示全部</span>
      </label>
    </div>

    <!-- 列表 -->
    <div v-if="loading" class="wall-loading">
      <span class="ui-spinner" aria-hidden="true"></span>
      <span>加载中…</span>
    </div>

    <div v-else-if="messages.length === 0" class="ui-empty wall-empty">
      <i class="bi bi-inbox" aria-hidden="true"></i>
      <p class="ui-empty-title">暂无留言</p>
      <p class="ui-empty-sub">{{ searchQuery ? '换个关键词试试。' : '当前筛选条件下没有留言。' }}</p>
    </div>

    <div v-else class="admin-msg-list">
      <article v-for="msg in messages" :key="msg.id" class="ui-card admin-msg">
        <div class="admin-msg-main">
          <div class="admin-msg-head">
            <span class="ui-badge">#{{ msg.id }}</span>
            <span class="admin-msg-time">{{ msg.timestamp }}</span>
            <span v-if="msg.is_approved" class="ui-badge ui-badge--ok">已审核</span>
          </div>
          <p class="admin-msg-text">{{ msg.text || '（无正文）' }}</p>
          <div v-if="msg.files && msg.files.length > 0" class="admin-msg-files">
            <span class="ui-faint">附件：</span>
            <span v-for="file in msg.files.slice(0, 3)" :key="file" class="ui-tag admin-file-tag">{{ displayFileName(file) }}</span>
            <span v-if="msg.files.length > 3" class="ui-faint">+{{ msg.files.length - 3 }}</span>
          </div>
          <div class="admin-msg-stats">
            <span><i class="bi bi-hand-thumbs-up" aria-hidden="true"></i>{{ msg.likes || 0 }}</span>
            <span><i class="bi bi-chat" aria-hidden="true"></i>{{ msg.comment_count || (msg.comments ? msg.comments.length : 0) }}</span>
          </div>
        </div>
        <div class="admin-msg-actions">
          <button
            type="button"
            class="ui-btn ui-btn--sm"
            :class="msg.is_approved ? '' : 'ui-btn--soft'"
            :disabled="msg.is_approving"
            @click="approveMessage(msg.id)"
          >
            <span v-if="msg.is_approving" class="ui-spinner action-spinner" aria-hidden="true"></span>
            <i v-else class="bi" :class="msg.is_approved ? 'bi-x-circle' : 'bi-check-lg'" aria-hidden="true"></i>
            {{ msg.is_approved ? '取消审核' : '审核' }}
          </button>
          <button type="button" class="ui-btn ui-btn--sm" @click="viewDetail(msg)">
            <i class="bi bi-eye" aria-hidden="true"></i>
            详情
          </button>
          <button type="button" class="ui-btn ui-btn--sm ui-btn--danger" :disabled="msg.is_deleting" @click="confirmDelete(msg)">
            <i class="bi bi-trash" aria-hidden="true"></i>
            删除
          </button>
        </div>
      </article>
    </div>

    <!-- 分页 -->
    <div v-if="totalPages > 1" class="admin-pager">
      <button type="button" class="ui-btn ui-btn--sm" :disabled="currentPage === 1" @click="changePage(currentPage - 1)">
        上一页
      </button>
      <button
        v-for="page in displayPages"
        :key="page"
        type="button"
        class="ui-btn ui-btn--sm admin-page-btn"
        :class="{ 'admin-page-btn--active': page === currentPage }"
        @click="changePage(page)"
      >
        {{ page }}
      </button>
      <button type="button" class="ui-btn ui-btn--sm" :disabled="currentPage === totalPages" @click="changePage(currentPage + 1)">
        下一页
      </button>
    </div>

    <!-- 详情弹窗 -->
    <div class="modal fade" id="detailModal" tabindex="-1" ref="detailModal">
      <div class="modal-dialog modal-lg modal-dialog-centered">
        <div class="modal-content">
          <div class="modal-header">
            <h5 class="modal-title">留言详情 #{{ selectedMessage?.id }}</h5>
            <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="关闭"></button>
          </div>
          <div class="modal-body" v-if="selectedMessage">
            <div class="detail-row">
              <span class="detail-label">ID</span>
              <span>#{{ selectedMessage.id }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">时间</span>
              <span>{{ selectedMessage.timestamp || '未知' }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">正文</span>
              <p class="detail-text mb-0">{{ selectedMessage.text || '（无正文）' }}</p>
            </div>
            <div class="detail-row">
              <span class="detail-label">点赞 / 点踩</span>
              <span>
                <i class="bi bi-hand-thumbs-up me-1" aria-hidden="true"></i>{{ selectedMessage.likes || 0 }}
                <i class="bi bi-hand-thumbs-down ms-3 me-1" aria-hidden="true"></i>{{ selectedMessage.dislikes || 0 }}
              </span>
            </div>
            <div class="detail-row">
              <span class="detail-label">评论数</span>
              <span>{{ selectedMessage.comments ? selectedMessage.comments.length : 0 }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">附件</span>
              <div v-if="selectedMessage.files && selectedMessage.files.length > 0" class="detail-files">
                <span v-for="file in selectedMessage.files" :key="file" class="ui-tag">{{ displayFileName(file) }}</span>
              </div>
              <span v-else class="ui-faint">无</span>
            </div>
          </div>
          <div class="modal-footer">
            <button type="button" class="ui-btn ui-btn--sm" data-bs-dismiss="modal">关闭</button>
          </div>
        </div>
      </div>
    </div>

    <!-- 删除确认 -->
    <div class="modal fade" id="deleteModal" tabindex="-1" ref="deleteModal">
      <div class="modal-dialog modal-dialog-centered">
        <div class="modal-content">
          <div class="modal-header">
            <h5 class="modal-title">确认删除</h5>
            <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="关闭"></button>
          </div>
          <div class="modal-body">
            <p class="delete-tip">确定要删除这条留言吗？此操作不可恢复，不再被引用的附件会一并清理。</p>
            <div class="delete-target">
              <span class="ui-badge">#{{ messageToDelete?.id }}</span>
              <span class="ui-faint">{{ messageToDelete?.timestamp }}</span>
              <p class="delete-text">{{ messageToDelete?.text }}</p>
            </div>
          </div>
          <div class="modal-footer">
            <button type="button" class="ui-btn ui-btn--sm" data-bs-dismiss="modal">取消</button>
            <button type="button" class="ui-btn ui-btn--primary ui-btn--sm" :disabled="isDeleting" @click="deleteMessage">
              <span v-if="isDeleting" class="ui-spinner action-spinner" aria-hidden="true"></span>
              确认删除
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import api from '../services/api'
import { displayFileName } from '../utils/fileTypes'
import { toast } from '../utils/toast'
import UiPageHeader from '../components/UiPageHeader.vue'
import AdminNav from '../components/AdminNav.vue'

const Alert = inject('Alert', null)

const notifyCleaned = (cleaned) => {
  const count = Array.isArray(cleaned) ? cleaned.length : 0
  if (count > 0 && Alert && typeof Alert.showTopRightAlert === 'function') {
    Alert.showTopRightAlert(`已同时清理 ${count} 个附件文件`, 'success', '删除成功')
  }
}

const messages = ref([])
const loading = ref(false)
const currentPage = ref(1)
const totalPages = ref(0)
const searchQuery = ref('')
const showAll = ref(false)
const approvedIds = ref([])

const selectedMessage = ref(null)
const messageToDelete = ref(null)
const isDeleting = ref(false)

const displayPages = computed(() => {
  const pages = []
  const start = Math.max(1, currentPage.value - 2)
  const end = Math.min(totalPages.value, currentPage.value + 2)
  for (let i = start; i <= end; i++) pages.push(i)
  return pages
})

const hideModal = (id) => {
  const el = document.getElementById(id)
  const modal = el ? bootstrap.Modal.getInstance(el) : null
  if (modal) modal.hide()
}

const loadApprovedIds = async () => {
  try {
    const res = await api.adminGetApprovedIds()
    approvedIds.value = Array.isArray(res.data) ? res.data : []
  } catch (error) {
    toast.error('加载审核状态失败: ' + (error?.message || '未知错误'))
  }
}

const loadMessages = async () => {
  loading.value = true
  try {
    const res = await api.adminGetMessages({
      q: searchQuery.value,
      page: currentPage.value,
      show_all: showAll.value
    })
    if (res.data) {
      messages.value = (res.data.messages || []).map((msg) => ({
        ...msg,
        is_approved: approvedIds.value.includes(msg.id),
        is_approving: false,
        is_deleting: false
      }))
      totalPages.value = res.data.total_pages || 0
    }
  } catch (error) {
    toast.error('加载留言失败: ' + (error?.message || '未知错误'))
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  currentPage.value = 1
  loadMessages()
}

const handleShowAllChange = (event) => {
  showAll.value = event.target.checked
  currentPage.value = 1
  loadMessages()
}

const changePage = (page) => {
  if (page >= 1 && page <= totalPages.value) {
    currentPage.value = page
    loadMessages()
  }
}

const approveMessage = async (messageId) => {
  const msg = messages.value.find((m) => m.id === messageId)
  if (!msg) return
  msg.is_approving = true
  try {
    const res = await api.adminApproveMessage(messageId)
    if (res.data && res.data.success) {
      const index = approvedIds.value.indexOf(messageId)
      if (res.data.action) {
        if (index >= 0) approvedIds.value.splice(index, 1)
        msg.is_approved = false
        toast.success('已取消审核')
      } else {
        if (index < 0) approvedIds.value.push(messageId)
        msg.is_approved = true
        toast.success('审核成功')
      }
    } else {
      toast.error(res.data?.error || '审核失败')
    }
  } catch (error) {
    toast.error('审核失败: ' + (error?.message || '未知错误'))
  } finally {
    msg.is_approving = false
  }
}

const confirmDelete = (msg) => {
  messageToDelete.value = msg
  const modal = new bootstrap.Modal(document.getElementById('deleteModal'))
  modal.show()
}

const deleteMessage = async () => {
  if (!messageToDelete.value) return

  isDeleting.value = true
  try {
    const deletedId = messageToDelete.value.id
    const res = await api.adminDeleteMessage(deletedId)
    if (res.data && res.data.success) {
      notifyCleaned(res.data.cleaned_files)
      hideModal('deleteModal')
      messageToDelete.value = null
      if (messages.value.length === 1 && currentPage.value > 1) {
        currentPage.value -= 1
      }
      await loadMessages()
      toast.success('删除成功')
    } else {
      toast.error(res.data?.error || '删除失败')
    }
  } catch (error) {
    toast.error('删除失败: ' + (error?.message || '未知错误'))
  } finally {
    isDeleting.value = false
  }
}

const viewDetail = async (msg) => {
  try {
    const res = await api.adminGetMessage(msg.id)
    if (res.data) {
      selectedMessage.value = res.data
      const modal = new bootstrap.Modal(document.getElementById('detailModal'))
      modal.show()
    } else {
      toast.error('未获取到留言详情')
    }
  } catch (error) {
    toast.error('获取详情失败: ' + (error?.message || '未知错误'))
  }
}

onMounted(async () => {
  await loadApprovedIds()
  await loadMessages()
})
</script>

<style scoped>
.admin-wall-page {
  padding-top: 36px;
}

.wall-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.wall-search {
  flex: 1;
  min-width: 200px;
  height: 40px;
  border: none;
  background: var(--ui-surface-2);
  box-shadow: none;
}

.wall-showall {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 34px;
  padding: 0 12px;
  border: 1px solid var(--ui-line);
  border-radius: 10px;
  font-size: 13px;
  color: var(--ui-ink-2);
  cursor: pointer;
  white-space: nowrap;
}

.wall-showall input {
  accent-color: var(--ui-brand);
}

.admin-msg-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.admin-msg {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 16px;
}

.admin-msg-main {
  min-width: 0;
  flex: 1;
}

.admin-msg-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}

.admin-msg-time {
  font-size: 12px;
  color: var(--ui-ink-3);
  font-variant-numeric: tabular-nums;
}

.admin-msg-text {
  font-size: 14px;
  line-height: 1.62;
  color: var(--ui-ink);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.admin-msg-files {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
  font-size: 12px;
}

.admin-file-tag {
  height: 22px;
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  background: var(--ui-surface-2);
}

.admin-msg-stats {
  display: flex;
  gap: 14px;
  margin-top: 8px;
  font-size: 12.5px;
  color: var(--ui-ink-3);
}

.admin-msg-stats span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.admin-msg-actions {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex-shrink: 0;
}

.action-spinner {
  width: 13px;
  height: 13px;
  border-width: 2px;
  border-top-color: currentColor;
}

.admin-pager {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 18px;
}

.admin-page-btn {
  min-width: 36px;
  padding: 0 8px;
}

.admin-page-btn--active {
  border-color: transparent;
  background: var(--ui-brand);
  color: var(--ui-brand-contrast);
}

/* 弹窗内容 */
.detail-row {
  display: flex;
  gap: 12px;
  padding: 8px 0;
  border-bottom: 1px solid var(--ui-line);
  font-size: 13.5px;
}

.detail-row:last-child {
  border-bottom: none;
}

.detail-label {
  flex: 0 0 92px;
  color: var(--ui-ink-3);
}

.detail-text {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.detail-files {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.delete-tip {
  font-size: 14px;
  color: var(--ui-ink-2);
  margin-bottom: 10px;
}

.delete-target {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--ui-surface-2);
}

.delete-text {
  width: 100%;
  font-size: 13px;
  color: var(--ui-ink-2);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.wall-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 48px 0;
  color: var(--ui-ink-3);
  font-size: 13.5px;
}

.wall-empty {
  padding: 56px 20px;
}

.spin {
  animation: ui-spin 900ms linear infinite;
}

@media (max-width: 1024px) {
  .admin-wall-page {
    padding-top: 22px;
  }
}

@media (max-width: 720px) {
  .admin-msg {
    flex-direction: column;
    gap: 10px;
  }

  .admin-msg-actions {
    flex-direction: row;
    flex-wrap: wrap;
    width: 100%;
  }

  .admin-msg-actions .ui-btn {
    flex: 1;
  }
}

@media (max-width: 480px) {
  .admin-wall-page {
    padding-top: 16px;
  }
}
</style>

<template>
  <div class="ui-page wall-page">
    <!-- 页头 -->
    <header class="ui-page-header">
      <div class="ui-page-header-main">
        <h1 class="ui-page-title">校园墙</h1>
        <p class="ui-page-sub">看看大家在聊什么。无需登录即可匿名发布。</p>
      </div>
      <div class="ui-page-actions">
        <button type="button" class="ui-btn ui-btn--sm" :disabled="loading" @click="refreshAll">
          <i class="bi bi-arrow-clockwise" :class="{ 'spin': loading }"></i>
          刷新
        </button>
      </div>
    </header>

    <!-- 搜索 -->
    <div class="wall-search">
      <form class="ui-search" role="search" @submit.prevent="handleSearch">
        <i class="bi bi-search" aria-hidden="true"></i>
        <input
          v-model="searchWord"
          type="search"
          placeholder="搜索动态内容或标签"
          enterkeyhint="search"
          aria-label="搜索留言"
        >
        <button v-if="searchWord" type="button" class="search-clear" aria-label="清空搜索" @click="clearSearch">
          <i class="bi bi-x-circle-fill"></i>
        </button>
      </form>
    </div>

    <!-- 筛选 -->
    <div class="wall-filters">
      <div class="ui-chip-group" role="group" aria-label="内容类型">
        <button
          v-for="option in typeFilters"
          :key="option.value"
          type="button"
          class="ui-chip"
          :class="{ 'is-active': filter === option.value }"
          @click="setFilter(option.value)"
        >
          <i :class="option.icon" aria-hidden="true"></i>
          {{ option.label }}
        </button>
      </div>
      <div class="ui-chip-group" role="group" aria-label="排序方式">
        <button
          v-for="option in sortOptions"
          :key="option.value"
          type="button"
          class="ui-chip"
          :class="{ 'is-active': sortBy === option.value }"
          @click="setSort(option.value)"
        >
          <i :class="option.icon" aria-hidden="true"></i>
          {{ option.label }}
        </button>
      </div>
    </div>

    <!-- 结果提示 -->
    <p v-if="searchWord.trim()" class="wall-search-hint">
      搜索「{{ searchWord.trim() }}」：{{ feedItems.length }} 条结果
    </p>

    <!-- 信息流 -->
    <div class="wall-feed">
      <div v-if="!wallReady" class="wall-loading">
        <span class="ui-spinner" aria-hidden="true"></span>
        <span>正在加载…</span>
      </div>

      <div v-else-if="loadError && feedItems.length === 0" class="ui-empty wall-empty">
        <i class="bi bi-exclamation-triangle" aria-hidden="true"></i>
        <p class="ui-empty-title">加载失败</p>
        <p class="ui-empty-sub">{{ loadError }}</p>
        <button type="button" class="ui-btn ui-btn--primary ui-btn--sm" @click="refreshAll">重试</button>
      </div>

      <div v-else-if="feedItems.length === 0" class="ui-empty wall-empty">
        <i class="bi" :class="emptyIcon" aria-hidden="true"></i>
        <p class="ui-empty-title">{{ emptyTitle }}</p>
        <p class="ui-empty-sub">{{ emptySubtitle }}</p>
        <button
          v-if="!searchWord.trim()"
          type="button"
          class="ui-btn ui-btn--primary ui-btn--sm"
          @click="filter === 'poll' ? $router.push('/vote') : openPublishModal()"
        >
          <i class="bi bi-plus-lg" aria-hidden="true"></i>
          {{ filter === 'poll' ? '去发起投票' : '发布第一条留言' }}
        </button>
      </div>

      <template v-else>
        <div class="wall-list" ref="messageList">
          <template v-for="item in feedItems" :key="`${item.kind}-${item.id}`">
            <PollCard
              v-if="item.kind === 'poll'"
              :poll="item.data"
              :pending="votingPollId === item.data.id"
              :disabled="!!votingPollId && votingPollId !== item.data.id"
              @vote="handlePollVote"
            />
            <MessageCard
              v-else
              :message="item.data"
              @refresh="refreshSpecificMessage"
            />
          </template>
        </div>

        <div v-if="hasMore && filter !== 'poll'" class="wall-load-more">
          <button type="button" class="ui-btn" :disabled="loadingMore" @click="loadMore">
            <span v-if="loadingMore" class="ui-spinner wall-load-spinner" aria-hidden="true"></span>
            {{ loadingMore ? '加载中…' : '加载更多' }}
          </button>
        </div>
        <p v-else-if="wallReady && feedItems.length > 0" class="wall-end">
          已经到底啦
        </p>
      </template>
    </div>

    <!-- 发布弹窗 -->
    <Modal
      :visible="showPublishModal"
      :show-close="true"
      :show-footer="true"
      title="发布动态"
      @close="closePublishModal"
      @update:visible="handlePublishModalUpdate"
    >
      <template #default>
        <form class="publish-form" @submit.prevent="handlePublish">
          <textarea
            v-model="publishText"
            class="ui-textarea publish-textarea"
            placeholder="想说什么就说什么…"
            rows="4"
            maxlength="5000"
          ></textarea>

          <!-- 已选标签 -->
          <div class="publish-block">
            <div v-if="publishTags.length > 0" class="publish-tags">
              <span v-for="(tag, index) in publishTags" :key="tag" class="publish-tag">
                #{{ tag }}
                <button type="button" class="publish-tag-remove" :aria-label="`移除标签 ${tag}`" @click="removeTag(index)">
                  <i class="bi bi-x-lg"></i>
                </button>
              </span>
            </div>
            <input
              v-model="tagInput"
              type="text"
              class="ui-input publish-tag-input"
              placeholder="添加标签（回车或逗号分隔）"
              maxlength="20"
              @keydown="handleTagInput"
            >
            <div v-if="tagSuggestions.length > 0" class="publish-suggestions">
              <button
                v-for="tag in tagSuggestions"
                :key="tag"
                type="button"
                class="ui-chip publish-suggestion"
                @click="addTag(tag)"
              >
                #{{ tag }}
              </button>
            </div>
          </div>

          <!-- 附件工具条 -->
          <div class="publish-toolbar">
            <label for="publish-file" class="ui-btn ui-btn--soft ui-btn--sm publish-tool">
              <i class="bi bi-paperclip" aria-hidden="true"></i>
              添加文件
            </label>
            <input
              id="publish-file"
              ref="fileInput"
              type="file"
              multiple
              :accept="FILE_ACCEPT_ATTRIBUTE"
              hidden
              @change="handleFileSelect"
            >
            <button
              type="button"
              class="ui-btn ui-btn--sm publish-tool record-btn"
              :class="{ 'is-recording': isRecording, 'is-busy': recordBusy && !isRecording }"
              :disabled="uploading || (recordBusy && !isRecording)"
              @pointerdown.prevent="startRecord"
              @contextmenu.prevent
              @dragstart.prevent
            >
              <i :class="isRecording ? 'bi bi-mic-mute-fill' : 'bi bi-mic-fill'" aria-hidden="true"></i>
              <span v-if="isRecording">录音中 {{ recordSeconds.toFixed(1) }}s</span>
              <span v-else-if="recordBusy">生成 MP3 中…</span>
              <span v-else>长按录音</span>
            </button>
            <span class="publish-toolbar-hint">{{ recordTip }}</span>
          </div>

          <div v-if="isRecording" class="record-meter" aria-hidden="true">
            <div class="record-meter-bar" :style="{ width: recordPercent + '%' }"></div>
          </div>

          <!-- 待上传文件 -->
          <ul v-if="uploadFiles.length > 0" class="publish-file-list">
            <li v-for="(file, index) in uploadFiles" :key="`${file.name}-${index}`" class="publish-file-item">
              <i class="bi bi-file-earmark" aria-hidden="true"></i>
              <span class="publish-file-name">{{ file.name }}</span>
              <span class="publish-file-size">{{ formatFileSize(file.size) }}</span>
              <button type="button" class="publish-file-remove" :aria-label="`移除 ${file.name}`" @click="removeFile(index)">
                <i class="bi bi-x-lg"></i>
              </button>
            </li>
          </ul>

          <!-- 上传进度 -->
          <div v-if="uploading" class="publish-progress">
            <div class="publish-progress-bar">
              <span :style="{ width: uploadProgress + '%' }"></span>
            </div>
            <p class="publish-progress-text">{{ statusText }}</p>
          </div>
        </form>
      </template>

      <template #footer>
        <button type="button" class="ui-btn" :disabled="publishing" @click="closePublishModal">取消</button>
        <button
          type="button"
          class="ui-btn ui-btn--primary"
          :disabled="publishing || (!publishText.trim() && uploadFiles.length === 0)"
          @click="handlePublish"
        >
          <span v-if="publishing" class="ui-spinner publish-btn-spinner" aria-hidden="true"></span>
          {{ publishing ? '发布中…' : '发布' }}
        </button>
      </template>
    </Modal>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api from '../services/api'
import MessageCard from '../components/MessageCard.vue'
import PollCard from '../components/PollCard.vue'
import Modal from '../components/Modal.vue'
import { fetchPolls, submitVote } from '../services/polls'
import { toast } from '../utils/toast'
import { FILE_ACCEPT_ATTRIBUTE } from '../utils/fileTypes'
import {
  MIN_DURATION,
  MAX_DURATION,
  isRecordingSupported,
  startRecording,
  encodeToMp3,
  buildRecordingFile
} from '../utils/audioRecorder'

const route = useRoute()
const router = useRouter()

/* ============================ 信息流状态 ============================ */
const messages = ref([])
const polls = ref([])
const loading = ref(true)
const loadingMore = ref(false)
const hasMore = ref(true)
const loadError = ref('')
const searchWord = ref('')
const filter = ref('all')
const sortBy = ref('newest')
const pageStart = ref(0)
const pageSize = 15
const requestSeq = ref(0)
const votingPollId = ref('')
const messageList = ref(null)

const typeFilters = [
  { value: 'all', label: '全部', icon: 'bi bi-grid' },
  { value: 'files', label: '图片/视频', icon: 'bi bi-image' },
  { value: 'poll', label: '投票', icon: 'bi bi-bar-chart' }
]

const sortOptions = [
  { value: 'newest', label: '最新', icon: 'bi bi-clock' },
  { value: 'likes', label: '最热', icon: 'bi bi-fire' },
  { value: 'dislikes', label: '争议', icon: 'bi bi-chat-square-dots' }
]

/* ============================ 发布弹窗状态 ============================ */
const publishText = ref('')
const publishTags = ref([])
const tagInput = ref('')
const tagSuggestions = ref([])
const uploadFiles = ref([])
const uploading = ref(false)
const uploadProgress = ref(0)
const statusText = ref('')
const publishing = ref(false)
const uploadedFilenames = ref([])
let pendingUploadFiles = null

const showPublishModal = ref(false)
const fileInput = ref(null)
const availableTags = ref([])

/* ============================ 浏览位置 ============================ */
const STORAGE_KEY_OF_SCROLL_POSITION = 'wall_scroll_position'
let scrollRaf = 0

const saveScrollPosition = () => {
  if (scrollRaf) return
  scrollRaf = requestAnimationFrame(() => {
    scrollRaf = 0
    try {
      const scrollTop = window.pageYOffset || document.documentElement.scrollTop || 0
      localStorage.setItem(STORAGE_KEY_OF_SCROLL_POSITION, String(scrollTop))
    } catch (error) {
      /* localStorage 不可用时忽略 */
    }
  })
}

const restoreScrollPosition = () => {
  let savedPosition = null
  try {
    savedPosition = localStorage.getItem(STORAGE_KEY_OF_SCROLL_POSITION)
  } catch (error) {
    savedPosition = null
  }
  if (savedPosition == null) return
  const top = parseInt(savedPosition, 10)
  if (Number.isFinite(top) && top > 0) {
    requestAnimationFrame(() => window.scrollTo(0, top))
  }
  try {
    localStorage.removeItem(STORAGE_KEY_OF_SCROLL_POSITION)
  } catch (error) {
    /* 忽略 */
  }
}

/* ============================ 数据加载 ============================ */
const wallReady = computed(() => !loading.value || messages.value.length > 0 || polls.value.length > 0)

const feedItems = computed(() => {
  const keyword = String(searchWord.value || '').trim().toLowerCase()

  const items = []

  for (const message of messages.value) {
    if (!message) continue
    if (filter.value === 'poll') continue
    if (filter.value === 'files' && !(Array.isArray(message.files) && message.files.length > 0)) continue
    items.push({
      kind: 'message',
      id: message.id,
      data: message,
      createdAt: message.timestamp,
      hot: Number(message.likes || 0),
      controversial: Number(message.dislikes || 0)
    })
  }

  for (const poll of polls.value) {
    if (!poll) continue
    if (filter.value === 'files') continue
    const participants = (Number(poll.approve) || 0) + (Number(poll.oppose) || 0)
    items.push({
      kind: 'poll',
      id: poll.id,
      data: poll,
      createdAt: poll.createdAt,
      hot: participants,
      controversial: participants
    })
  }

  const matched = keyword
    ? items.filter((item) => {
        if (item.kind === 'message') {
          const text = String(item.data.text || '').toLowerCase()
          const tags = Array.isArray(item.data.tags) ? item.data.tags : []
          return text.includes(keyword) || tags.some((tag) => String(tag).toLowerCase().includes(keyword))
        }
        return String(item.data.title || '').toLowerCase().includes(keyword)
      })
    : items

  const timestamp = (item) => {
    const raw = String(item.createdAt || '').replace(' ', 'T')
    const value = Date.parse(raw)
    return Number.isFinite(value) ? value : 0
  }

  if (sortBy.value === 'likes') {
    matched.sort((a, b) => b.hot - a.hot || timestamp(b) - timestamp(a))
  } else if (sortBy.value === 'dislikes') {
    matched.sort((a, b) => b.controversial - a.controversial || timestamp(b) - timestamp(a))
  } else {
    matched.sort((a, b) => timestamp(b) - timestamp(a))
  }

  return matched
})

const emptyTitle = computed(() => {
  if (searchWord.value.trim()) return '没有找到相关内容'
  if (filter.value === 'poll') return '还没有人发起投票'
  return '还没有动态'
})

const emptySubtitle = computed(() => {
  if (searchWord.value.trim()) return '换个关键词试试，或先发布一条动态。'
  if (filter.value === 'poll') return '来发起第一个校园投票吧。'
  return '来发布第一条留言，抢占第一楼。'
})

const emptyIcon = computed(() => {
  if (searchWord.value.trim()) return 'bi-search'
  if (filter.value === 'poll') return 'bi-bar-chart'
  return 'bi-inbox'
})

const loadMessages = async ({ start = 0, replace = false } = {}) => {
  const seq = ++requestSeq.value
  try {
    const response = await api.getMessages({
      s: sortBy.value,
      w: searchWord.value,
      f: filter.value === 'files' ? 'files' : 'all',
      start,
      end: start + pageSize
    })
    if (seq !== requestSeq.value) return false

    const payload = response.data && Array.isArray(response.data.data) ? response.data.data : []
    const existingIds = replace ? new Set() : new Set(messages.value.map((msg) => msg.id))
    const fresh = payload.filter((msg) => msg && !existingIds.has(msg.id))
    messages.value = replace ? fresh : [...messages.value, ...fresh]
    pageStart.value = start

    const total = Number(response.data && response.data.total)
    hasMore.value = Number.isFinite(total) ? messages.value.length < total : payload.length === pageSize
    loadError.value = ''
    return true
  } catch (error) {
    if (seq !== requestSeq.value) return false
    loadError.value = (error && error.message) || '加载失败，请稍后重试'
    toast.error(loadError.value)
    return false
  } finally {
    if (seq === requestSeq.value) {
      loading.value = false
      loadingMore.value = false
    }
  }
}

const loadPolls = async () => {
  try {
    polls.value = await fetchPolls()
  } catch (error) {
    console.error('加载投票失败:', error)
  }
}

const refreshMessages = async () => {
  loading.value = true
  loadingMore.value = false
  loadError.value = ''
  pageStart.value = 0
  await loadMessages({ start: 0, replace: true })
}

const refreshAll = async () => {
  loading.value = true
  await Promise.all([loadMessages({ start: 0, replace: true }), loadPolls()])
}

const refreshSpecificMessage = async (messageId) => {
  try {
    const response = await api.getMessageDetail(messageId)
    const data = response.data || {}
    if (!data.success || !data.message) {
      toast.error('刷新失败: ' + (data.error || '未获取到留言数据'))
      return
    }
    const targetMessage = messages.value.find((msg) => msg.id === messageId)
    if (!targetMessage) return
    Object.assign(targetMessage, data.message)
  } catch (error) {
    toast.error('刷新失败: ' + ((error && error.message) || '网络异常'))
  }
}

const loadMore = async () => {
  if (loading.value || loadingMore.value || !hasMore.value) return
  loadingMore.value = true
  await loadMessages({ start: pageStart.value + pageSize })
}

const handleSearch = () => {
  searchWord.value = searchWord.value.trim()
  refreshMessages()
}

const clearSearch = () => {
  searchWord.value = ''
  refreshMessages()
}

const setFilter = (value) => {
  if (filter.value === value) return
  filter.value = value
  refreshMessages()
}

const setSort = (value) => {
  if (sortBy.value === value) return
  sortBy.value = value
  refreshMessages()
}

const handlePollVote = async (pollId, choice) => {
  if (votingPollId.value) return
  votingPollId.value = pollId
  try {
    const updated = await submitVote(pollId, choice)
    const index = polls.value.findIndex((poll) => poll.id === pollId)
    if (index >= 0) polls.value[index] = updated
    toast.success('投票成功')
  } catch (error) {
    toast.error((error && error.message) || '投票失败')
  } finally {
    votingPollId.value = ''
  }
}

/* ============================ 标签 ============================ */
const handleTagInput = (event) => {
  if (event.key === 'Enter' || event.key === ',') {
    event.preventDefault()
    const tag = tagInput.value.trim().replace(',', '')
    if (tag && !publishTags.value.includes(tag)) {
      publishTags.value.push(tag)
      tagInput.value = ''
      tagSuggestions.value = []
    }
  } else {
    showSuggestionTags(tagInput.value)
  }
}

const applyTagSuggestions = (input) => {
  const keyword = String(input || '').trim().toLowerCase()
  if (!keyword) {
    tagSuggestions.value = []
    return
  }
  tagSuggestions.value = availableTags.value
    .filter((tag) => typeof tag === 'string' &&
      tag.toLowerCase().includes(keyword) &&
      !publishTags.value.includes(tag))
    .slice(0, 5)
}

let tagSuggestTimer = null
let tagSuggestErrorNotified = false

const showSuggestionTags = (input) => {
  const keyword = String(input || '').trim()
  if (tagSuggestTimer) {
    clearTimeout(tagSuggestTimer)
    tagSuggestTimer = null
  }
  if (!keyword) {
    tagSuggestions.value = []
    return
  }
  if (availableTags.value.length > 0) {
    applyTagSuggestions(keyword)
    return
  }
  tagSuggestTimer = setTimeout(async () => {
    tagSuggestTimer = null
    try {
      const response = await api.getTags()
      availableTags.value = Array.isArray(response.data) ? response.data : []
      applyTagSuggestions(keyword)
    } catch (error) {
      if (!tagSuggestErrorNotified) {
        tagSuggestErrorNotified = true
        toast.error('标签联想加载失败，可继续手动输入标签')
      }
    }
  }, 250)
}

const addTag = (tag) => {
  if (!publishTags.value.includes(tag)) {
    publishTags.value.push(tag)
    tagInput.value = ''
    tagSuggestions.value = []
  }
}

const removeTag = (index) => {
  publishTags.value.splice(index, 1)
}

/* ============================ 上传 ============================ */
const CHUNK_SIZE = 5 * 1024 * 1024
const MAX_FILE_SIZE = 100 * 1024 * 1024
const MAX_UPLOAD_FILES = 9

const resetUploadCache = () => {
  uploadedFilenames.value = []
  pendingUploadFiles = null
}

const formatFileSize = (size) => {
  if (!Number.isFinite(size)) return ''
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(0)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}

const handleFileSelect = (event) => {
  const input = event.target
  const files = Array.from((input && input.files) || [])
  if (input) input.value = ''
  if (files.length === 0) return

  const accepted = []
  let rejectedBySize = 0
  let rejectedByCount = 0
  for (const file of files) {
    if (uploadFiles.value.length + accepted.length >= MAX_UPLOAD_FILES) {
      rejectedByCount += 1
      continue
    }
    if (file.size > MAX_FILE_SIZE) {
      rejectedBySize += 1
      continue
    }
    accepted.push(file)
  }

  if (rejectedBySize > 0) {
    toast.warning(`${rejectedBySize} 个文件超过 ${Math.round(MAX_FILE_SIZE / 1024 / 1024)}MB，已跳过`)
  }
  if (rejectedByCount > 0) {
    toast.warning(`一次最多上传 ${MAX_UPLOAD_FILES} 个文件，${rejectedByCount} 个已跳过`)
  }
  if (accepted.length > 0) {
    uploadFiles.value = [...uploadFiles.value, ...accepted]
    resetUploadCache()
  }
}

const removeFile = (index) => {
  uploadFiles.value.splice(index, 1)
  resetUploadCache()
}

const updateUploadProgress = (doneBytes, totalBytes, fileName) => {
  const percent = totalBytes > 0 ? Math.min(99, Math.round((doneBytes / totalBytes) * 100)) : 0
  uploadProgress.value = percent
  statusText.value = fileName ? `上传 ${fileName}: ${percent}%` : `上传中: ${percent}%`
}

const uploadChunkWithRetry = async (formData) => {
  const MAX_RETRIES = 2
  for (let attempt = 0; ; attempt++) {
    try {
      const response = await api.chunkedUpload(formData, { timeout: 120000 })
      if (!response.data || !response.data.success) {
        throw new Error((response.data && response.data.error) || '分片上传失败')
      }
      return response
    } catch (error) {
      if (attempt >= MAX_RETRIES) throw error
      await new Promise((resolve) => setTimeout(resolve, attempt === 0 ? 1000 : 2000))
    }
  }
}

const uploadFileChunked = async (file, uploadedBeforeBytes = 0, totalBytes = 0) => {
  const fileKey = `${Date.now()}_${file.name}`
  const totalChunks = Math.ceil(file.size / CHUNK_SIZE)
  const mergedFilenames = []
  const bytesTotal = totalBytes > 0 ? totalBytes : file.size

  for (let i = 0; i < totalChunks; i++) {
    const start = i * CHUNK_SIZE
    const end = Math.min(start + CHUNK_SIZE, file.size)
    const chunk = file.slice(start, end)

    const formData = new FormData()
    formData.append('chunk', chunk)
    formData.append('chunkIndex', i)
    formData.append('totalChunks', totalChunks)
    formData.append('fileKey', fileKey)
    formData.append('originalName', file.name)

    await uploadChunkWithRetry(formData)

    const doneBytes = uploadedBeforeBytes + Math.min((i + 1) * CHUNK_SIZE, file.size)
    updateUploadProgress(doneBytes, bytesTotal, file.name)
  }

  const mergeResponse = await api.mergeChunks({ fileKey })
  if (mergeResponse.data && mergeResponse.data.success) {
    mergedFilenames.push(...(mergeResponse.data.filenames || []))
  } else {
    throw new Error((mergeResponse.data && mergeResponse.data.error) || '合并文件失败')
  }

  return mergedFilenames
}

const uploadFileDirect = async (file, uploadedBeforeBytes = 0, totalBytes = 0) => {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('originalName', file.name)

  const response = await api.directUpload(formData, { timeout: 120000 })
  if (response.data && response.data.success) {
    updateUploadProgress(
      uploadedBeforeBytes + file.size,
      totalBytes > 0 ? totalBytes : file.size,
      file.name
    )
    return response.data.filenames || []
  }
  throw new Error((response.data && response.data.error) || '文件上传失败')
}

const uploadAllFiles = async () => {
  if (uploadFiles.value.length === 0) return []

  uploading.value = true
  uploadProgress.value = 0
  uploadedFilenames.value = []

  const totalBytes = uploadFiles.value.reduce((sum, file) => sum + file.size, 0)
  let uploadedBytes = 0

  try {
    for (let i = 0; i < uploadFiles.value.length; i++) {
      const file = uploadFiles.value[i]
      statusText.value = `正在上传 ${i + 1}/${uploadFiles.value.length}: ${file.name}`

      const filenames = file.size > CHUNK_SIZE
        ? await uploadFileChunked(file, uploadedBytes, totalBytes)
        : await uploadFileDirect(file, uploadedBytes, totalBytes)

      uploadedBytes += file.size
      uploadedFilenames.value.push(...(filenames || []))
    }

    uploadProgress.value = 100
    statusText.value = '上传完成'
    return uploadedFilenames.value
  } catch (error) {
    statusText.value = '上传失败: ' + ((error && error.message) || '未知错误')
    throw error
  } finally {
    uploading.value = false
  }
}

/* ============================ 一键录音 ============================ */
const isRecording = ref(false)
const recordSeconds = ref(0)
const recordBusy = ref(false)
let recorderHandle = null
let recordTicker = null
let recordAutoStop = null

const recordPercent = computed(() =>
  Math.min(100, (recordSeconds.value / MAX_DURATION) * 100)
)

const recordTip = computed(() => {
  if (isRecording.value) {
    return `松开结束 · 最长 ${MAX_DURATION} 秒（${recordSeconds.value.toFixed(1)} / ${MAX_DURATION}）`
  }
  return `长按录音，松开自动生成 MP3（${MIN_DURATION}–${MAX_DURATION} 秒）`
})

const detachRecordListeners = () => {
  window.removeEventListener('pointerup', handleGlobalPointerUp, true)
  window.removeEventListener('pointercancel', handleGlobalPointerUp, true)
  window.removeEventListener('blur', handleGlobalPointerUp, true)
}

const clearRecordTimers = () => {
  if (recordTicker) {
    clearInterval(recordTicker)
    recordTicker = null
  }
  if (recordAutoStop) {
    clearTimeout(recordAutoStop)
    recordAutoStop = null
  }
}

let pointerReleased = false

function handleGlobalPointerUp () {
  pointerReleased = true
  if (isRecording.value) finishRecording(false)
}

const startRecord = async () => {
  if (isRecording.value || recordBusy.value || uploading.value) return
  if (!isRecordingSupported()) {
    toast.warning('当前浏览器不支持录音，请用最新版 Chrome / Edge / Safari')
    return
  }

  pointerReleased = false
  window.addEventListener('pointerup', handleGlobalPointerUp, true)
  window.addEventListener('pointercancel', handleGlobalPointerUp, true)
  window.addEventListener('blur', handleGlobalPointerUp, true)

  recordBusy.value = true
  try {
    recorderHandle = await startRecording()
  } catch (error) {
    detachRecordListeners()
    recorderHandle = null
    recordBusy.value = false
    const denied = error && (error.name === 'NotAllowedError' || error.name === 'SecurityError')
    toast.error(
      denied ? '麦克风权限被拒绝，请在浏览器里允许麦克风后重试' : `无法开始录音：${(error && error.message) || '未知错误'}`
    )
    return
  }

  if (pointerReleased) {
    cancelRecording()
    toast.warning('录音已取消（松开太快）')
    return
  }

  recordBusy.value = false
  isRecording.value = true
  recordSeconds.value = 0
  recordTicker = setInterval(() => {
    recordSeconds.value = recorderHandle ? recorderHandle.elapsed : 0
  }, 100)
  recordAutoStop = setTimeout(() => finishRecording(true), MAX_DURATION * 1000)
}

const finishRecording = async (autoStopped) => {
  if (!isRecording.value || !recorderHandle) return

  isRecording.value = false
  clearRecordTimers()
  detachRecordListeners()

  const handle = recorderHandle
  recorderHandle = null
  recordBusy.value = true
  try {
    const { blob, duration } = await handle.stop()
    if (duration < MIN_DURATION) {
      toast.warning(`录音太短（${duration.toFixed(1)} 秒），至少需要 ${MIN_DURATION} 秒`)
      return
    }
    const mp3 = await encodeToMp3(blob)
    uploadFiles.value = [...uploadFiles.value, buildRecordingFile(mp3)]
    resetUploadCache()
    toast.success(
      autoStopped
        ? `已录满 ${MAX_DURATION} 秒并自动停止，录音已加入文件列表`
        : `录音已加入文件列表（${duration.toFixed(1)} 秒）`
    )
  } catch (error) {
    toast.error(`录音处理失败：${(error && error.message) || '未知错误'}`)
  } finally {
    recordBusy.value = false
    recordSeconds.value = 0
  }
}

const cancelRecording = () => {
  clearRecordTimers()
  detachRecordListeners()
  if (recorderHandle) {
    recorderHandle.cancel()
    recorderHandle = null
  }
  isRecording.value = false
  recordBusy.value = false
  recordSeconds.value = 0
}

/* ============================ 发布 ============================ */
const sameFileList = (a, b) => {
  if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false
  return a.every((file, index) => file === b[index])
}

const handlePublish = async () => {
  if (publishing.value) return
  if (!publishText.value.trim() && uploadFiles.value.length === 0) {
    toast.warning('请输入留言内容或上传文件')
    return
  }

  publishing.value = true

  try {
    let filenames = []
    if (uploadFiles.value.length > 0) {
      if (pendingUploadFiles && sameFileList(pendingUploadFiles, uploadFiles.value) && uploadedFilenames.value.length > 0) {
        filenames = uploadedFilenames.value
      } else {
        filenames = await uploadAllFiles()
        pendingUploadFiles = [...uploadFiles.value]
      }
    }

    const response = await api.submitMessage({
      text: publishText.value.trim(),
      tags: publishTags.value.join(','),
      filenames
    })

    if (!response.data || !response.data.success) {
      throw new Error((response.data && response.data.error) || '发布失败')
    }

    publishText.value = ''
    publishTags.value = []
    uploadFiles.value = []
    resetUploadCache()
    tagInput.value = ''
    tagSuggestions.value = []
    uploadProgress.value = 0
    statusText.value = ''

    closePublishModal()
    await refreshMessages()
    toast.center('发布成功!', 'success', '成功', 1500)
  } catch (error) {
    toast.error('发布失败: ' + ((error && error.message) || '未知错误'))
  } finally {
    publishing.value = false
  }
}

const openPublishModal = () => {
  showPublishModal.value = true
}

const closePublishModal = () => {
  showPublishModal.value = false
}

const handlePublishModalUpdate = (newVal) => {
  showPublishModal.value = newVal
}

const handleOpenPublishModal = () => {
  showPublishModal.value = true
}

/* ============================ 生命周期 ============================ */
onMounted(async () => {
  // 先注册全局监听：AppShell 在跳转到 /wall 后会立刻派发 open-publish-modal，
  // 若等数据加载完再注册，事件就被错过了（表现为从其它页点“发布”只跳转不弹窗）
  window.addEventListener('open-publish-modal', handleOpenPublishModal)
  window.addEventListener('scroll', saveScrollPosition, { passive: true })

  if (route.query.s && ['newest', 'likes', 'dislikes'].includes(route.query.s)) sortBy.value = route.query.s
  if (route.query.w) searchWord.value = String(route.query.w)
  if (route.query.f && ['all', 'files', 'poll'].includes(route.query.f)) filter.value = route.query.f

  // 从其它页面点“发布”：AppShell 会用 ?publish=1 跳转过来
  if (String(route.query.publish || '') === '1') {
    showPublishModal.value = true
    const query = { ...route.query }
    delete query.publish
    router.replace({ path: route.path, query })
  }

  await Promise.all([loadMessages({ start: 0, replace: true }), loadPolls()])
  restoreScrollPosition()
})

onUnmounted(() => {
  window.removeEventListener('scroll', saveScrollPosition)
  window.removeEventListener('open-publish-modal', handleOpenPublishModal)
  if (scrollRaf) {
    cancelAnimationFrame(scrollRaf)
    scrollRaf = 0
  }
  if (tagSuggestTimer) {
    clearTimeout(tagSuggestTimer)
    tagSuggestTimer = null
  }
  cancelRecording()
})
</script>

<style scoped>
.wall-page {
  padding-top: 36px;
}

/* 搜索 & 筛选 */
.wall-search {
  margin-bottom: 12px;
}

.search-clear {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--ui-ink-3);
  font-size: 15px;
}

.search-clear:hover {
  color: var(--ui-ink);
}

.wall-filters {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 18px;
}

.wall-search-hint {
  margin: 0 0 12px;
  font-size: 13px;
  color: var(--ui-ink-3);
}

/* 信息流 */
.wall-feed {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.wall-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.wall-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 72px 16px;
  color: var(--ui-ink-3);
  font-size: 14px;
}

.wall-empty {
  padding: 72px 24px;
}

.wall-load-more {
  display: flex;
  justify-content: center;
  padding: 6px 0 4px;
}

.wall-load-more .ui-btn {
  min-width: 140px;
}

.wall-load-spinner {
  width: 15px;
  height: 15px;
  border-width: 2px;
}

.wall-end {
  text-align: center;
  padding: 18px 0 4px;
  color: var(--ui-ink-3);
  font-size: 12.5px;
}

.spin {
  animation: ui-spin 900ms linear infinite;
}

/* ============================ 发布弹窗 ============================ */
.publish-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.publish-textarea {
  min-height: 110px;
  font-size: 15px;
  line-height: 1.65;
}

.publish-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.publish-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.publish-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 26px;
  padding: 0 8px;
  border-radius: 8px;
  background: var(--ui-brand-soft);
  color: var(--ui-brand-text);
  font-size: 12.5px;
  font-weight: 550;
}

.publish-tag-remove {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  padding: 0;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: currentColor;
  font-size: 9px;
  opacity: 0.7;
}

.publish-tag-remove:hover {
  opacity: 1;
}

.publish-suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.publish-suggestion {
  height: 28px;
  background: var(--ui-surface-2);
}

.publish-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.publish-tool {
  cursor: pointer;
  margin: 0;
}

.record-btn.is-recording {
  background: var(--ui-bad-soft);
  border-color: transparent;
  color: var(--ui-bad);
}

.publish-toolbar-hint {
  font-size: 12px;
  color: var(--ui-ink-3);
}

.record-meter {
  height: 4px;
  border-radius: 999px;
  background: var(--ui-surface-3);
  overflow: hidden;
}

.record-meter-bar {
  height: 100%;
  border-radius: 999px;
  background: var(--ui-brand);
  transition: width 100ms linear;
}

.publish-file-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.publish-file-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border: 1px solid var(--ui-line);
  border-radius: 10px;
  background: var(--ui-surface-2);
  font-size: 13px;
  color: var(--ui-ink-2);
}

.publish-file-item i {
  font-size: 15px;
  flex-shrink: 0;
}

.publish-file-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.publish-file-size {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--ui-ink-3);
}

.publish-file-remove {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--ui-ink-3);
  font-size: 10px;
  flex-shrink: 0;
}

.publish-file-remove:hover {
  background: var(--ui-surface-3);
  color: var(--ui-ink);
}

.publish-progress {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.publish-progress-bar {
  height: 5px;
  border-radius: 999px;
  background: var(--ui-surface-3);
  overflow: hidden;
}

.publish-progress-bar span {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: var(--ui-brand);
  transition: width 200ms var(--ui-ease);
}

.publish-progress-text {
  font-size: 12px;
  color: var(--ui-ink-3);
}

.publish-btn-spinner {
  width: 14px;
  height: 14px;
  border-width: 2px;
  border-top-color: currentColor;
}

/* ============================ 响应式 ============================ */
@media (max-width: 1024px) {
  .wall-page {
    padding-top: 22px;
  }
}

@media (max-width: 640px) {
  .wall-filters {
    flex-direction: column;
    align-items: stretch;
    gap: 8px;
  }

  .wall-filters .ui-chip-group {
    display: flex;
    width: 100%;
    overflow-x: auto;
    scrollbar-width: none;
  }

  .wall-filters .ui-chip-group::-webkit-scrollbar {
    display: none;
  }

  .wall-filters .ui-chip {
    flex: 1;
    justify-content: center;
    padding: 0 10px;
  }
}

@media (max-width: 480px) {
  .wall-page {
    padding-top: 16px;
  }

  .wall-feed,
  .wall-list {
    gap: 12px;
  }

  .publish-toolbar-hint {
    width: 100%;
  }
}
</style>

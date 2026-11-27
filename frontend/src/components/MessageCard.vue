<template>
  <article class="message-card ui-card">
    <!-- 头部：匿名头像 + 时间 + 更多操作 -->
    <header class="message-head">
      <span class="ui-avatar message-avatar" aria-hidden="true">
        <i class="bi bi-person"></i>
      </span>
      <div class="message-meta">
        <span class="message-author">{{ publisherInfo.nickname || '匿名同学' }}</span>
        <button type="button" class="message-time" :title="message.timestamp" @click="handleClickTime($event, message.timestamp)">
          {{ formatTime(message.timestamp) }}
        </button>
      </div>
      <div class="message-actions-right">
        <button type="button" class="ui-icon-btn" aria-label="更多操作" @click="toggleMenu" ref="menuBtn">
          <i class="bi bi-three-dots"></i>
        </button>
        <div v-if="showMenu" class="action-menu" ref="menu">
          <button class="action-menu-item" @click="handleRefresh">
            <i class="bi bi-arrow-clockwise"></i>刷新
          </button>
          <button class="action-menu-item" @click="handleShare">
            <i class="bi bi-share"></i>复制链接
          </button>
          <router-link class="action-menu-item" :to="`/wall/message/${message.id}`" @click="closeMenu">
            <i class="bi bi-box-arrow-up-right"></i>查看详情
          </router-link>
        </div>
      </div>
    </header>

    <!-- 正文 -->
    <div class="message-body">
      <p v-if="message.text" class="message-text">{{ message.text }}</p>

      <!-- 附件 -->
      <div v-if="message.files && message.files.length > 0" class="message-files">
        <div class="media-grid" :class="mediaGridClass">
          <div
            v-for="(file, index) in message.files"
            :key="`${file}-${index}`"
            class="media-item"
            :class="{ 'media-item--audio': isAudio(file), 'media-item--file': !isMedia(file) }"
            @click="onMediaClick($event, index, message.files)"
          >
            <!-- 图片 -->
            <template v-if="isImage(file)">
              <img
                :src="getFileTinyUrl(file)"
                :alt="displayFileName(file)"
                class="media-thumb"
                loading="lazy"
                decoding="async"
                @error="onFileImageError($event, file)"
              >
            </template>
            <!-- 视频：预览图 + 半透明播放标志 -->
            <template v-else-if="isVideo(file)">
              <img
                :src="getVideoPosterUrl(file)"
                :alt="displayFileName(file)"
                class="media-thumb"
                loading="lazy"
                decoding="async"
                @error="onVideoPosterError($event)"
              >
              <span class="video-badge" aria-hidden="true">
                <svg class="video-badge-icon" viewBox="0 0 24 24"><path d="M8 5.2v13.6L19 12z" /></svg>
              </span>
            </template>
            <!-- 音频：内嵌播放器（点播放器内部不触发预览） -->
            <template v-else-if="isAudio(file)">
              <div class="audio-card" @click.stop>
                <span class="audio-icon"><i class="bi bi-soundwave"></i></span>
                <div class="audio-main">
                  <span class="audio-name">{{ displayFileName(file) }}</span>
                  <audio :src="getFileUploadUrl(file)" controls preload="metadata" class="audio-el"></audio>
                </div>
              </div>
            </template>
            <!-- 其它文件 -->
            <template v-else>
              <span class="file-icon"><i :class="getFileIcon(file)"></i></span>
              <span class="file-info">
                <span class="file-name">{{ displayFileName(file) }}</span>
                <span class="file-type">{{ getFileTypeLabel(file) }}</span>
              </span>
            </template>
          </div>
        </div>
      </div>

      <!-- 标签 -->
      <div v-if="message.tags && message.tags.length > 0" class="message-tags">
        <router-link
          v-for="tag in message.tags"
          :key="tag"
          :to="`/p/${encodeURIComponent(tag)}`"
          class="ui-tag"
        >
          #{{ tag }}
        </router-link>
      </div>
    </div>

    <!-- 操作栏 -->
    <footer class="message-foot">
      <button
        type="button"
        class="message-action"
        :class="{ 'is-active': message.liked }"
        :disabled="likePending"
        title="点赞"
        @click="handleLike(message.id)"
      >
        <i class="bi" :class="message.liked ? 'bi-hand-thumbs-up-fill' : 'bi-hand-thumbs-up'"></i>
        <span>{{ message.likes || 0 }}</span>
      </button>
      <button
        type="button"
        class="message-action"
        :class="{ 'is-active': message.disliked }"
        :disabled="likePending"
        title="点踩"
        @click="handleDislike(message.id)"
      >
        <i class="bi" :class="message.disliked ? 'bi-hand-thumbs-down-fill' : 'bi-hand-thumbs-down'"></i>
        <span v-if="message.dislikes">{{ message.dislikes }}</span>
      </button>
      <button
        type="button"
        class="message-action"
        :class="{ 'is-active': showCommentForm }"
        title="评论"
        @click="toggleCommentForm"
      >
        <i class="bi" :class="showCommentForm ? 'bi-chat-fill' : 'bi-chat'"></i>
        <span>{{ message.comments ? message.comments.length : 0 }}</span>
      </button>
      <span class="message-foot-spacer"></span>
      <button
        type="button"
        class="message-action"
        title="复制链接"
        @click="handleShare"
      >
        <i class="bi bi-share"></i>
      </button>
    </footer>

    <!-- 评论输入（可回复指定楼层） -->
    <div v-if="showCommentForm" class="comment-composer">
      <div v-if="replyTarget" class="reply-hint">
        <span>回复 {{ replyTarget.label }}</span>
        <button type="button" class="reply-cancel" aria-label="取消回复" @click="cancelReply">
          <i class="bi bi-x-lg"></i>
        </button>
      </div>
      <form @submit.prevent="submitInlineComment">
        <textarea
          ref="commentInput"
          v-model="commentText"
          class="ui-textarea comment-input"
          :placeholder="replyTarget ? `回复 ${replyTarget.label}…` : '写下你的评论…'"
          rows="2"
        ></textarea>
        <div class="comment-composer-actions">
          <button
            type="button"
            class="ui-btn ui-btn--ghost ui-btn--sm"
            @click="closeCommentForm"
          >取消</button>
          <button
            type="submit"
            class="ui-btn ui-btn--primary ui-btn--sm"
            :disabled="submittingComment || !commentText.trim()"
          >
            <i v-if="!submittingComment" class="bi bi-send"></i>
            <span v-else class="ui-spinner comment-spinner"></span>
            {{ submittingComment ? '发送中' : '发送' }}
          </button>
        </div>
      </form>
    </div>

    <!-- 评论（楼层 + 楼中楼回复） -->
    <section v-if="commentThreads.length > 0" class="message-comments" :style="commentListStyle">
      <div v-for="thread in visibleThreads" :key="thread.comment.id || thread.floor" class="comment-thread">
        <article class="comment">
          <span class="ui-avatar comment-avatar" aria-hidden="true"><i class="bi bi-person"></i></span>
          <div class="comment-main">
            <div class="comment-header">
              <span class="comment-author">匿名同学</span>
              <span class="comment-floor">{{ thread.floor }}楼</span>
              <button type="button" class="comment-time" :title="thread.comment.timestamp" @click="handleClickTime($event, thread.comment.timestamp)">
                {{ formatTime(thread.comment.timestamp) }}
              </button>
            </div>
            <p class="comment-text">{{ thread.comment.text }}</p>
            <div v-if="thread.comment.files && thread.comment.files.length > 0" class="comment-files">
              <button
                v-for="(file, fileIndex) in thread.comment.files"
                :key="`${file}-${fileIndex}`"
                type="button"
                class="comment-file"
                @click="openFilePreview(fileIndex, thread.comment.files)"
              >
                <i :class="getFileIcon(file)"></i>
                <span>{{ displayFileName(file) }}</span>
              </button>
            </div>
            <div class="comment-actions">
              <button type="button" class="comment-action" @click="startReply(thread.comment, thread.floor)">
                <i class="bi bi-reply"></i>回复
              </button>
            </div>
          </div>
        </article>

        <!-- 楼中楼：只显示一层，回复的回复也挂到该楼层下 -->
        <div v-if="thread.replies.length > 0" class="comment-replies">
          <article v-for="reply in thread.replies" :key="reply.comment.id || reply.fallbackKey" class="comment comment--reply">
            <span class="ui-avatar comment-avatar comment-avatar--sm" aria-hidden="true"><i class="bi bi-person"></i></span>
            <div class="comment-main">
              <div class="comment-header">
                <span class="comment-author">匿名同学</span>
                <span class="comment-reply-to">回复 {{ reply.replyToLabel }}</span>
                <button type="button" class="comment-time" @click="handleClickTime($event, reply.comment.timestamp)">
                  {{ formatTime(reply.comment.timestamp) }}
                </button>
              </div>
              <p class="comment-text">{{ reply.comment.text }}</p>
              <div v-if="reply.comment.files && reply.comment.files.length > 0" class="comment-files">
                <button
                  v-for="(file, fileIndex) in reply.comment.files"
                  :key="`${file}-${fileIndex}`"
                  type="button"
                  class="comment-file"
                  @click="openFilePreview(fileIndex, reply.comment.files)"
                >
                  <i :class="getFileIcon(file)"></i>
                  <span>{{ displayFileName(file) }}</span>
                </button>
              </div>
              <div class="comment-actions">
                <button type="button" class="comment-action" @click="startReply(thread.comment, thread.floor)">
                  <i class="bi bi-reply"></i>回复
                </button>
              </div>
            </div>
          </article>
        </div>
      </div>

      <router-link
        v-if="!showAllComment && commentThreads.length > visibleThreads.length"
        class="comments-more"
        :to="`/wall/message/${message.id}`"
      >
        查看全部 {{ message.comments.length }} 条评论
        <i class="bi bi-chevron-right"></i>
      </router-link>
    </section>

    <!-- 文件预览弹窗 -->
    <FilePreviewModal ref="filePreviewModal" :files="previewFiles" :initial-index="previewIndex" />
  </article>
</template>

<script setup>
import { computed, inject, nextTick, onBeforeUnmount, ref } from 'vue'
import dayjs from 'dayjs'
import relativeTime from 'dayjs/plugin/relativeTime'
import 'dayjs/locale/zh-cn'

import FilePreviewModal from './FilePreviewModal.vue'
import api from '../services/api'
import { toast } from '../utils/toast'
import {
  fileKind,
  isImageFile,
  isVideoFile,
  isAudioFile,
  displayFileName,
  getExtension
} from '../utils/fileTypes'

dayjs.extend(relativeTime)
dayjs.locale('zh-cn')

const props = defineProps({
  message: { type: Object, required: true },
  showAllComment: { type: Boolean, default: false },
  commentContainerMaxHeight: { type: String, default: '' },
  publisherInfo: {
    type: Object,
    default: () => ({ id: null, nickname: '匿名同学' })
  }
})

const emit = defineEmits(['refresh'])
const Alert = inject('Alert')

const showMenu = ref(false)
const showCommentForm = ref(false)
const commentText = ref('')
const submittingComment = ref(false)
const likePending = ref(false)
const replyTarget = ref(null)
const menuBtn = ref(null)
const menu = ref(null)
const commentInput = ref(null)
const filePreviewModal = ref(null)
const previewFiles = ref([])
const previewIndex = ref(0)

const staticUrl = import.meta.env.VITE_STATIC_URL || '/static/'

const commentsList = computed(() => (Array.isArray(props.message.comments) ? props.message.comments : []))

/** 把扁平评论整理成「楼层 + 楼中楼」两层结构 */
const commentThreads = computed(() => {
  const list = commentsList.value
  const idToInfo = new Map()
  list.forEach((comment, index) => {
    if (comment && comment.id) idToInfo.set(comment.id, { floor: index + 1, comment })
  })
  // 除第一层外，其余按 refer_id 归到父楼层；找不到父层的按新楼层处理
  const roots = []
  const children = new Map()
  list.forEach((comment, index) => {
    if (!comment) return
    const parentId = comment.refer_id
    const parent = parentId ? idToInfo.get(parentId) : null
    if (parent && parent.comment !== comment) {
      if (!children.has(parentId)) children.set(parentId, [])
      children.get(parentId).push({ comment, replyToLabel: `${parent.floor}楼` })
    } else {
      roots.push({ comment, floor: index + 1, replies: [] })
    }
  })
  roots.forEach((thread) => {
    if (thread.comment.id && children.has(thread.comment.id)) {
      thread.replies = children.get(thread.comment.id)
        .map((item, replyIndex) => ({ ...item, fallbackKey: `${thread.floor}-${replyIndex}` }))
    }
  })
  return roots
})

const visibleThreads = computed(() =>
  props.showAllComment ? commentThreads.value : commentThreads.value.slice(0, 2)
)

const commentListStyle = computed(() => {
  if (props.showAllComment || !props.commentContainerMaxHeight) return {}
  return { maxHeight: props.commentContainerMaxHeight, overflowY: 'auto' }
})

const mediaFiles = computed(() => (Array.isArray(props.message.files) ? props.message.files : []))

const mediaGridClass = computed(() => {
  const count = mediaFiles.value.length
  if (count === 1) return 'media-grid--single'
  if (count === 2) return 'media-grid--two'
  return 'media-grid--many'
})

const formatTime = (time) => {
  if (!time) return ''
  return dayjs().diff(dayjs(time), 'month') > 2 ? time : dayjs(time).fromNow()
}

const handleClickTime = (event, time) => {
  if (!event?.target || !time) return
  event.target.textContent = event.target.textContent === time ? formatTime(time) : time
}

const getFileTinyUrl = (file) => `${staticUrl}tiny_files/${file}`
const getFileUploadUrl = (file) => `${staticUrl}uploads/${file}`
const getVideoPosterUrl = (file) => `${staticUrl}tiny_files/${file}.jpg`

const onVideoPosterError = (event) => {
  const img = event && event.target
  if (img) img.style.display = 'none'
}

const onFileImageError = (event, file) => {
  const img = event.target
  if (!img || img.dataset.fallback) return
  img.dataset.fallback = '1'
  img.src = getFileUploadUrl(file)
}

const isImage = (file) => isImageFile(file)
const isVideo = (file) => isVideoFile(file)
const isAudio = (file) => isAudioFile(file)
const isMedia = (file) => ['image', 'video', 'audio'].includes(fileKind(file))
const isPdf = (file) => getExtension(file) === 'pdf'
const isOfficeFile = (file) => ['doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx'].includes(getExtension(file))
const isArchiveFile = (file) => ['zip', 'rar', '7z', 'tar', 'gz'].includes(getExtension(file))

const getFileIcon = (file) => {
  const kind = fileKind(file)
  if (kind === 'image') return 'bi bi-file-earmark-image'
  if (kind === 'video') return 'bi bi-file-earmark-play'
  if (kind === 'audio') return 'bi bi-file-earmark-music'
  const iconMap = {
    pdf: 'bi bi-file-earmark-pdf',
    doc: 'bi bi-file-earmark-word',
    docx: 'bi bi-file-earmark-word',
    xls: 'bi bi-file-earmark-excel',
    xlsx: 'bi bi-file-earmark-excel',
    ppt: 'bi bi-file-earmark-ppt',
    pptx: 'bi bi-file-earmark-ppt',
    zip: 'bi bi-file-earmark-zip',
    rar: 'bi bi-file-earmark-zip',
    '7z': 'bi bi-file-earmark-zip'
  }
  return iconMap[getExtension(file)] || 'bi bi-file-earmark'
}

const getFileTypeLabel = (file) => {
  const ext = getExtension(file).toUpperCase()
  const typeMap = {
    JPG: '图片', JPEG: '图片', PNG: '图片', GIF: 'GIF', WEBP: '图片', BMP: '图片', AVIF: '图片',
    MP4: '视频', WEBM: '视频', MOV: '视频', AVI: '视频', MKV: '视频', FLV: '视频', M4V: '视频',
    MP3: '音频', WAV: '音频', M4A: '音频', AAC: '音频', FLAC: '音频', OGG: '音频',
    PDF: 'PDF', DOC: 'Word', DOCX: 'Word', XLS: 'Excel', XLSX: 'Excel',
    PPT: 'PPT', PPTX: 'PPT', ZIP: '压缩包', RAR: '压缩包', '7Z': '压缩包', TXT: '文本', APK: '安装包'
  }
  return typeMap[ext] || ext || '文件'
}

const onMediaClick = (event, index, files) => {
  if (event?.target?.closest('audio')) return
  openFilePreview(index, files)
}

const handleLike = async (messageId) => {
  if (likePending.value) return
  likePending.value = true
  try {
    const data = (await api.likeMessage(messageId)).data || {}
    if (data.success) {
      props.message.liked = data.action === 'like'
      if (typeof data.likes === 'number') props.message.likes = data.likes
    } else {
      toast.error(data.error || '操作失败')
    }
  } catch (error) {
    toast.error('点赞失败: ' + (error?.message || '未知错误'))
  } finally {
    likePending.value = false
  }
}

const handleDislike = async (messageId) => {
  if (likePending.value) return
  likePending.value = true
  try {
    const data = (await api.dislikeMessage(messageId)).data || {}
    if (data.success) {
      props.message.disliked = data.action === 'dislike'
      if (typeof data.dislikes === 'number') props.message.dislikes = data.dislikes
    } else {
      toast.error(data.error || '操作失败')
    }
  } catch (error) {
    toast.error('点踩失败: ' + (error?.message || '未知错误'))
  } finally {
    likePending.value = false
  }
}

const handleComment = async (messageId, commentData) => {
  const data = (await api.commentMessage(messageId, commentData)).data || {}
  if (!data.success) throw new Error(data.error || '评论失败')
  if (!Array.isArray(props.message.comments)) props.message.comments = []
  props.message.comments.push(data.comment)
  return data.comment
}

// 菜单：只在打开时注册 document 监听，关闭/卸载时移除
let menuOutsideListenerAttached = false

const closeMenuOnOutsideClick = (event) => {
  if (menuBtn.value && menuBtn.value.contains(event.target)) return
  if (menu.value && menu.value.contains(event.target)) return
  closeMenu()
}

const openMenu = () => {
  showMenu.value = true
  if (!menuOutsideListenerAttached) {
    document.addEventListener('click', closeMenuOnOutsideClick)
    menuOutsideListenerAttached = true
  }
}

const closeMenu = () => {
  showMenu.value = false
  if (menuOutsideListenerAttached) {
    document.removeEventListener('click', closeMenuOnOutsideClick)
    menuOutsideListenerAttached = false
  }
}

const toggleMenu = () => (showMenu.value ? closeMenu() : openMenu())

onBeforeUnmount(closeMenu)

const handleRefresh = () => {
  closeMenu()
  emit('refresh', props.message.id)
}

const handleShare = () => {
  closeMenu()
  const url = window.location.origin + `/wall/message/${props.message.id}`
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(url)
      .then(() => Alert?.showCenterAlert?.('链接已复制到剪贴板', 'success', '成功'))
      .catch(() => Alert?.showCenterAlert?.('复制失败，请手动复制链接', 'error', '错误'))
  } else {
    Alert?.showCenterAlert?.(url, 'info', '请手动复制链接')
  }
}

const focusCommentInput = () => {
  nextTick(() => {
    commentInput.value?.focus?.()
  })
}

const toggleCommentForm = () => {
  if (showCommentForm.value) {
    closeCommentForm()
    return
  }
  showCommentForm.value = true
  focusCommentInput()
}

const closeCommentForm = () => {
  showCommentForm.value = false
  replyTarget.value = null
  commentText.value = ''
}

const startReply = (comment, floor) => {
  replyTarget.value = { id: comment.id, label: `${floor}楼` }
  showCommentForm.value = true
  focusCommentInput()
}

const cancelReply = () => {
  replyTarget.value = null
}

const submitInlineComment = async () => {
  if (submittingComment.value) return
  const text = commentText.value.trim()
  if (!text) return

  submittingComment.value = true
  try {
    const payload = { text, files: [] }
    if (replyTarget.value?.id) {
      payload.refer = `回复 ${replyTarget.value.label}`
      payload.refer_id = replyTarget.value.id
    }
    await handleComment(props.message.id, payload)
    commentText.value = ''
    replyTarget.value = null
    showCommentForm.value = false
  } catch (error) {
    toast.error('评论失败: ' + (error?.message || '未知错误'))
  } finally {
    submittingComment.value = false
  }
}

const openFilePreview = (index, files = null) => {
  previewFiles.value = files || props.message.files || []
  previewIndex.value = index
  filePreviewModal.value?.open?.()
}
</script>

<style scoped>
.message-card {
  display: block;
  overflow: visible;
}

/* ============================ 头部 ============================ */
.message-head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 16px 18px 0;
}

.message-avatar {
  width: 36px;
  height: 36px;
  color: var(--ui-ink-3);
  background: var(--ui-surface-2);
}

.message-meta {
  display: flex;
  flex-direction: column;
  line-height: 1.35;
  min-width: 0;
}

.message-author {
  font-size: 14px;
  font-weight: 650;
  color: var(--ui-ink);
}

.message-time,
.comment-time {
  padding: 0;
  border: none;
  background: transparent;
  color: var(--ui-ink-3);
  font-size: 12px;
  text-align: left;
  transition: color var(--ui-transition);
}

.message-time:hover,
.comment-time:hover {
  color: var(--ui-ink-2);
}

.message-actions-right {
  position: relative;
  margin-left: auto;
}

.action-menu {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  z-index: 30;
  min-width: 148px;
  padding: 6px;
  border: 1px solid var(--ui-line);
  border-radius: 12px;
  background: var(--ui-surface);
  box-shadow: var(--ui-shadow-md);
  animation: menu-in 120ms var(--ui-ease);
}

@keyframes menu-in {
  from { opacity: 0; transform: translateY(-4px); }
  to { opacity: 1; transform: translateY(0); }
}

.action-menu-item {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  height: 34px;
  padding: 0 10px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--ui-ink);
  font-size: 13.5px;
  text-align: left;
}

.action-menu-item i {
  color: var(--ui-ink-2);
  font-size: 15px;
}

.action-menu-item:hover {
  background: var(--ui-surface-2);
}

/* ============================ 正文 ============================ */
.message-body {
  padding: 12px 18px 0;
}

.message-text {
  margin: 0;
  font-size: 15px;
  line-height: 1.68;
  color: var(--ui-ink);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.message-files {
  margin-top: 12px;
}

/* 媒体网格 */
.media-grid {
  display: grid;
  gap: 6px;
  border-radius: 12px;
  overflow: hidden;
}

.media-grid--single {
  grid-template-columns: minmax(0, 1fr);
  max-width: 420px;
}

.media-grid--two {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  max-width: 460px;
}

.media-grid--many {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  max-width: 560px;
}

.media-item {
  position: relative;
  aspect-ratio: 1 / 1;
  border-radius: 12px;
  overflow: hidden;
  background: var(--ui-surface-2);
  cursor: zoom-in;
}

.media-grid--single .media-item {
  aspect-ratio: auto;
  max-height: 400px;
}

.media-grid--single .media-thumb {
  width: 100%;
  height: auto;
  max-height: 400px;
  object-fit: contain;
  background: var(--ui-surface-2);
}

.media-thumb {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 260ms var(--ui-ease);
}

.media-item:hover .media-thumb {
  transform: scale(1.02);
}

.video-badge {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.45);
  -webkit-backdrop-filter: blur(4px);
  backdrop-filter: blur(4px);
  border: 1px solid rgba(255, 255, 255, 0.4);
  pointer-events: none;
}

.video-badge-icon {
  width: 18px;
  height: 18px;
  fill: #fff;
  margin-left: 2px;
}

.media-grid--many .video-badge {
  width: 30px;
  height: 30px;
}

.media-grid--many .video-badge-icon {
  width: 14px;
  height: 14px;
}

/* 音频 */
.media-item--audio {
  aspect-ratio: auto;
  grid-column: 1 / -1;
  cursor: default;
  padding: 12px 14px;
  background: var(--ui-surface-2);
  border: 1px solid var(--ui-line);
}

.audio-card {
  display: flex;
  align-items: center;
  gap: 10px;
}

.audio-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  flex-shrink: 0;
  border-radius: 12px;
  background: var(--ui-brand-soft);
  color: var(--ui-brand-text);
  font-size: 18px;
}

.audio-main {
  flex: 1;
  min-width: 0;
}

.audio-name {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--ui-ink-2);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 4px;
}

.audio-el {
  width: 100%;
  height: 34px;
  filter: saturate(0.9);
}

/* 文件 */
.media-item--file {
  display: flex;
  align-items: center;
  gap: 10px;
  aspect-ratio: auto;
  grid-column: span 2;
  padding: 12px 14px;
  background: var(--ui-surface-2);
  border: 1px solid var(--ui-line);
  cursor: pointer;
}

.media-grid--single .media-item--file,
.media-grid--two .media-item--file {
  grid-column: 1 / -1;
}

.file-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  flex-shrink: 0;
  border-radius: 12px;
  background: var(--ui-surface-3);
  color: var(--ui-ink-2);
  font-size: 18px;
}

.file-info {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.4;
}

.file-name {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ui-ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.file-type {
  font-size: 12px;
  color: var(--ui-ink-3);
}

/* 标签 */
.message-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

/* ============================ 操作栏 ============================ */
.message-foot {
  display: flex;
  align-items: center;
  gap: 2px;
  margin-top: 12px;
  padding: 6px 12px;
  border-top: 1px solid var(--ui-line);
}

.message-action {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 12px;
  border: none;
  border-radius: 10px;
  background: transparent;
  color: var(--ui-ink-3);
  font-size: 13px;
  font-variant-numeric: tabular-nums;
  transition: background-color var(--ui-transition), color var(--ui-transition);
}

.message-action i {
  font-size: 16px;
}

.message-action:hover {
  background: var(--ui-surface-2);
  color: var(--ui-ink);
}

.message-action.is-active {
  color: var(--ui-brand-text);
}

.message-foot-spacer {
  flex: 1;
}

/* ============================ 评论 ============================ */
.comment-composer {
  padding: 12px 18px 14px;
  border-top: 1px solid var(--ui-line);
  background: var(--ui-surface-2);
}

.reply-hint {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 12.5px;
  color: var(--ui-brand-text);
}

.reply-cancel {
  border: none;
  background: transparent;
  color: var(--ui-ink-3);
  font-size: 12px;
  padding: 2px;
}

.comment-input {
  min-height: 64px;
  background: var(--ui-surface);
}

.comment-composer-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 8px;
}

.comment-spinner {
  width: 14px;
  height: 14px;
  border-width: 2px;
}

.message-comments {
  border-top: 1px solid var(--ui-line);
  padding: 4px 0 6px;
}

.comment-thread {
  padding: 10px 18px;
}

.comment-thread + .comment-thread {
  border-top: 1px solid var(--ui-line);
}

.comment {
  display: flex;
  gap: 9px;
}

.comment-avatar {
  width: 28px;
  height: 28px;
  margin-top: 1px;
  color: var(--ui-ink-3);
  background: var(--ui-surface-2);
  border-color: transparent;
  font-size: 12px;
}

.comment-avatar--sm {
  width: 24px;
  height: 24px;
  font-size: 11px;
}

.comment-main {
  flex: 1;
  min-width: 0;
}

.comment-header {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  line-height: 1.4;
}

.comment-author {
  font-size: 13px;
  font-weight: 650;
  color: var(--ui-ink);
}

.comment-floor {
  padding: 0 6px;
  height: 18px;
  display: inline-flex;
  align-items: center;
  border-radius: 6px;
  background: var(--ui-surface-2);
  color: var(--ui-ink-3);
  font-size: 11px;
  font-weight: 600;
}

.comment-reply-to {
  font-size: 12px;
  color: var(--ui-ink-3);
}

.comment-text {
  margin: 4px 0 0;
  font-size: 14px;
  line-height: 1.62;
  color: var(--ui-ink);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.comment-files {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.comment-file {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 100%;
  height: 28px;
  padding: 0 9px;
  border: 1px solid var(--ui-line);
  border-radius: 8px;
  background: var(--ui-surface-2);
  color: var(--ui-ink-2);
  font-size: 12px;
}

.comment-file span {
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.comment-actions {
  display: flex;
  gap: 2px;
  margin-top: 4px;
}

.comment-action {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 26px;
  padding: 0 7px;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: var(--ui-ink-3);
  font-size: 12px;
}

.comment-action:hover {
  background: var(--ui-surface-2);
  color: var(--ui-ink);
}

.comment-replies {
  margin: 8px 0 0 37px;
  padding-left: 12px;
  border-left: 2px solid var(--ui-line);
}

.comment--reply {
  padding: 8px 0;
}

.comment--reply + .comment--reply {
  border-top: 1px dashed var(--ui-line);
}

.comments-more {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  margin: 4px 18px 8px;
  height: 36px;
  border-radius: 10px;
  background: var(--ui-surface-2);
  color: var(--ui-brand-text);
  font-size: 13px;
  font-weight: 550;
}

.comments-more:hover {
  background: var(--ui-brand-soft);
}

/* ============================ 响应式 ============================ */
@media (max-width: 480px) {
  .message-head {
    padding: 14px 14px 0;
  }

  .message-body {
    padding: 10px 14px 0;
  }

  .message-foot {
    padding: 4px 8px;
  }

  .message-action {
    padding: 0 9px;
  }

  .media-grid--many {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    max-width: 100%;
  }

  .media-grid--single,
  .media-grid--two {
    max-width: 100%;
  }

  .comment-thread {
    padding: 10px 14px;
  }

  .comment-composer {
    padding: 10px 14px 12px;
  }

  .comment-replies {
    margin-left: 30px;
    padding-left: 10px;
  }
}
</style>

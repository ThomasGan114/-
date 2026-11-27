<template>
  <Teleport to="body">
    <div
      v-if="visible"
      ref="overlayRef"
      class="fv-overlay"
      @click.self="onOverlayClick"
    >
      <div
        ref="shellRef"
        class="fv-shell"
        :class="{ 'is-resizing': resizing, 'is-fullscreen': isFullscreen }"
        :style="shellStyle"
        @touchstart.passive="onTouchStart"
        @touchmove="onTouchMove"
        @touchend="onTouchEnd"
        @touchcancel="onTouchEnd"
      >
        <!-- 媒体窗口本体 -->
        <div class="fv-window">
          <!-- 顶栏：半透明磨砂 -->
          <div class="fv-bar fv-topbar">
            <div class="fv-bar-group">
              <button
                v-if="files.length > 1"
                class="fv-btn"
                :class="{ disabled: currentIndex === 0 }"
                title="上一个 (←)"
                @click="prevFile"
              >
                <i class="bi bi-chevron-left"></i>
              </button>
              <button
                v-if="files.length > 1"
                class="fv-btn"
                :class="{ disabled: currentIndex >= files.length - 1 }"
                title="下一个 (→)"
                @click="nextFile"
              >
                <i class="bi bi-chevron-right"></i>
              </button>
            </div>

            <div class="fv-bar-group">
              <button
                v-if="currentFileType === 'video' && canPictureInPicture"
                class="fv-btn"
                :class="{ active: isPip }"
                title="画中画"
                @click="togglePictureInPicture"
              >
                <i class="bi bi-pip"></i>
              </button>
              <button class="fv-btn" title="下载" @click="downloadFile">
                <i class="bi bi-download"></i>
              </button>
              <button class="fv-btn fv-btn-close" title="关闭 (Esc)" @click="close">
                <i class="bi bi-x-lg"></i>
              </button>
            </div>
          </div>

          <!-- 内容区：支持滚轮/双指缩放、拖动平移（微信式） -->
          <div
            ref="stageRef"
            class="fv-stage"
            :class="[('type-' + currentFileType), { 'is-zoomed': zoom > 1.01, 'is-panning': panning }]"
            @wheel.prevent="onWheel"
            @touchstart.passive="onStageTouchStart"
            @touchmove="onStageTouchMove"
            @touchend="onStageTouchEnd"
            @touchcancel="onStageTouchEnd"
            @pointerdown="onStagePointerDown"
            @pointerup="onStagePointerUp"
            @pointercancel="onStagePointerUp"
          >
            <img
              v-if="currentFileType === 'image'"
              :src="currentFileUrl"
              :alt="currentFileName"
              class="fv-image"
              :style="mediaTransformStyle"
              draggable="false"
            >

            <video
              v-else-if="currentFileType === 'video'"
              ref="videoRef"
              class="fv-video"
              :style="mediaTransformStyle"
              :src="currentFileUrl"
              playsinline
              preload="metadata"
              @loadedmetadata="onLoadedMetadata"
              @timeupdate="onTimeUpdate"
              @progress="onProgress"
              @play="isPlaying = true"
              @pause="isPlaying = false"
              @ended="onEnded"
              @volumechange="onVolumeChange"
              @click="onVideoClick"
              @enterpictureinpicture="onEnterPictureInPicture"
              @leavepictureinpicture="onLeavePictureInPicture"
              @webkitpresentationmodechanged="onWebkitPresentationModeChanged"
            ></video>

            <div v-else-if="currentFileType === 'audio'" class="fv-audio-box">
              <i class="bi bi-music-note-beamed fv-audio-icon"></i>
              <audio
                ref="audioRef"
                :src="currentFileUrl"
                class="fv-audio"
                controls
              ></audio>
            </div>

            <iframe
              v-else-if="currentFileType === 'pdf'"
              :src="currentFileUrl"
              class="fv-frame"
              type="application/pdf"
            ></iframe>

            <iframe
              v-else-if="currentFileType === 'office'"
              :src="getOfficeViewerUrl(currentFileUrl)"
              class="fv-frame"
            ></iframe>

            <div v-else class="fv-other">
              <i :class="getFileIcon(currentFile)" class="fv-other-icon"></i>
              <p class="fv-other-name">{{ currentFileName }}</p>
              <button class="fv-primary-btn" @click="downloadFile">
                <i class="bi bi-download me-2"></i>下载文件
              </button>
            </div>
          </div>

          <!-- 底栏：半透明磨砂（视频控制条 / 图片信息） -->
          <div class="fv-bar fv-bottombar">
            <template v-if="currentFileType === 'video'">
              <button class="fv-btn" :title="isPlaying ? '暂停 (空格)' : '播放 (空格)'" @click="togglePlay">
                <i :class="isPlaying ? 'bi bi-pause-fill' : 'bi bi-play-fill'"></i>
              </button>
              <span class="fv-time">{{ formatTime(currentTime) }}/{{ formatTime(duration) }}</span>
              <input
                class="fv-seek"
                type="range"
                min="0"
                :max="duration || 0"
                step="0.01"
                :value="currentTime"
                :style="seekStyle"
                aria-label="播放进度"
                @pointerdown="onSeekStart"
                @pointerup="onSeekEnd"
                @pointercancel="onSeekEnd"
                @blur="onSeekEnd"
                @change="onSeekEnd"
                @input="onSeekInput"
              >
              <button class="fv-btn" :title="muted ? '取消静音' : '静音'" @click="toggleMute">
                <i :class="muted ? 'bi bi-volume-mute-fill' : 'bi bi-volume-up-fill'"></i>
              </button>
              <input
                class="fv-volume"
                type="range"
                min="0"
                max="1"
                step="0.02"
                :value="muted ? 0 : volume"
                aria-label="音量"
                @input="onVolumeInput"
              >
              <button class="fv-btn" :title="isFullscreen ? '退出全屏' : '全屏'" @click="toggleFullscreen">
                <i :class="isFullscreen ? 'bi bi-fullscreen-exit' : 'bi bi-arrows-fullscreen'"></i>
              </button>
              <button class="fv-btn" title="更多" @click.stop="toggleMenu()">
                <i class="bi bi-three-dots-vertical"></i>
              </button>
            </template>

            <template v-else>
              <span class="fv-name">{{ currentFileName }}</span>
              <span v-if="files.length > 1" class="fv-counter">{{ currentIndex + 1 }} / {{ files.length }}</span>
            </template>
          </div>

          <!-- 缩放比例提示 -->
          <div v-if="zoom > 1.01" class="fv-zoom-badge">{{ Math.round(zoom * 100) }}%</div>

          <!-- 更多菜单 -->
          <div v-if="menuOpen" class="fv-menu" @click.stop>
            <button v-if="zoom > 1.01" class="fv-menu-item" @click="resetZoom(); menuOpen = false">
              <i class="bi bi-arrows-angle-contract"></i> 还原为适应窗口
            </button>
            <button class="fv-menu-item" @click="downloadFile(); menuOpen = false">
              <i class="bi bi-download"></i> 下载
            </button>
            <button class="fv-menu-item" @click="toggleLoop()">
              <i :class="loop ? 'bi bi-check2-square' : 'bi bi-square'"></i> 循环播放
            </button>
            <button
              v-if="canPictureInPicture"
              class="fv-menu-item"
              @click="togglePictureInPicture(); menuOpen = false"
            >
              <i class="bi bi-pip"></i> 画中画
            </button>
          </div>
        </div>

        <!-- 八个方向的缩放手柄（电脑端鼠标拖动） -->
        <span
          v-for="handle in RESIZE_HANDLES"
          :key="handle"
          class="fv-handle"
          :class="'handle-' + handle"
          :title="handle === 'se' ? '拖动调整窗口大小' : ''"
          @pointerdown.prevent="startResize($event, handle)"
        ></span>

        <!-- 右下角视觉提示 -->
        <i class="bi bi-arrows-angle-expand fv-resize-hint" aria-hidden="true"></i>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch, nextTick } from 'vue'
import { displayFileName, fileKind, getExtension } from '@/utils/fileTypes'

const props = defineProps({
  files: { type: Array, default: () => [] },
  initialIndex: { type: Number, default: 0 }
})

const emit = defineEmits(['close'])

const staticUrl = import.meta.env.VITE_STATIC_URL || '/static/'

const visible = ref(false)
const currentIndex = ref(0)
const menuOpen = ref(false)
const resizing = ref(false)

const overlayRef = ref(null)
const shellRef = ref(null)
const stageRef = ref(null)
const videoRef = ref(null)
const audioRef = ref(null)

// ---------- 视频状态 ----------
const isPlaying = ref(false)
const currentTime = ref(0)
const duration = ref(0)
const buffered = ref(0)
const volume = ref(1)
const muted = ref(false)
const loop = ref(false)
const isFullscreen = ref(false)
const isPip = ref(false)
const canPictureInPicture = ref(false)
// 用户正在拖动进度条：期间忽略 timeupdate 回写，避免和拖动位置打架
const isSeeking = ref(false)

// ---------- 尺寸（可自由缩放，记住上次大小） ----------
const MIN_WIDTH = 320
const MIN_HEIGHT = 220
const EDGE_GAP = 8
const SIZE_KEY = 'filePreviewSize'
const shellWidth = ref(900)
const shellHeight = ref(600)
const posX = ref(0)
const posY = ref(0)

const RESIZE_HANDLES = ['n', 's', 'w', 'e', 'nw', 'ne', 'sw', 'se']

const shellStyle = computed(() => ({
  left: `${Math.round(posX.value)}px`,
  top: `${Math.round(posY.value)}px`,
  width: `${Math.round(shellWidth.value)}px`,
  height: `${Math.round(shellHeight.value)}px`
}))

const seekStyle = computed(() => {
  const played = duration.value > 0 ? (currentTime.value / duration.value) * 100 : 0
  const loaded = duration.value > 0 ? (buffered.value / duration.value) * 100 : 0
  const p = Math.max(0, Math.min(100, played))
  const l = Math.max(p, Math.min(100, loaded))
  return {
    background: `linear-gradient(to right, var(--primary-color) 0%, var(--primary-color) ${p}%, rgba(255,255,255,0.45) ${p}%, rgba(255,255,255,0.45) ${l}%, rgba(255,255,255,0.16) ${l}%, rgba(255,255,255,0.16) 100%)`
  }
})

// ---------- 文件信息 ----------
const currentFile = computed(() => props.files[currentIndex.value] || '')
const currentFileName = computed(() => displayFileName(currentFile.value) || '未命名文件')
const currentFileUrl = computed(() => `${staticUrl}uploads/${currentFile.value}`)
// 类型判断统一走 utils/fileTypes，避免和后端白名单 / 卡片上的判断对不上
const currentFileType = computed(() => {
  const kind = fileKind(currentFile.value)
  if (kind !== 'file') return kind
  const extension = getExtension(currentFile.value)
  if (extension === 'pdf') return 'pdf'
  if (/^(docx?|xlsx?|pptx?)$/.test(extension)) return 'office'
  return 'other'
})

// ---------- 尺寸工具 ----------
const viewportLimit = () => ({
  maxWidth: Math.max(MIN_WIDTH, window.innerWidth - 32),
  maxHeight: Math.max(MIN_HEIGHT, window.innerHeight - 32)
})

const clampSize = (width, height) => {
  const { maxWidth, maxHeight } = viewportLimit()
  return {
    width: Math.min(Math.max(width, MIN_WIDTH), maxWidth),
    height: Math.min(Math.max(height, MIN_HEIGHT), maxHeight)
  }
}

/** 把窗口摆在可视区域中间 */
const centerWindow = (width = shellWidth.value, height = shellHeight.value) => {
  const next = clampSize(width, height)
  shellWidth.value = next.width
  shellHeight.value = next.height
  posX.value = Math.max(EDGE_GAP, (window.innerWidth - next.width) / 2)
  posY.value = Math.max(EDGE_GAP, (window.innerHeight - next.height) / 2)
}

/** 只改尺寸、保持中心点不动（双指缩放用，视觉上更自然） */
const resizeAroundCenter = (width, height) => {
  const centerX = posX.value + shellWidth.value / 2
  const centerY = posY.value + shellHeight.value / 2
  const next = clampSize(width, height)
  shellWidth.value = next.width
  shellHeight.value = next.height
  clampPosition(centerX - next.width / 2, centerY - next.height / 2)
}

/** 把位置收敛进可视范围，避免窗口被拖出屏幕 */
const clampPosition = (x, y) => {
  const maxX = Math.max(EDGE_GAP, window.innerWidth - shellWidth.value - EDGE_GAP)
  const maxY = Math.max(EDGE_GAP, window.innerHeight - shellHeight.value - EDGE_GAP)
  posX.value = Math.min(Math.max(x, EDGE_GAP), maxX)
  posY.value = Math.min(Math.max(y, EDGE_GAP), maxY)
}

const loadSavedSize = () => {
  const vw = window.innerWidth
  const vh = window.innerHeight
  // 手机上默认接近全屏（微信式），桌面上留出边距
  const narrow = vw < 640
  const fallbackWidth = narrow
    ? Math.max(MIN_WIDTH, vw - 16)
    : Math.min(1000, Math.max(MIN_WIDTH, vw - 160))
  const fallbackHeight = narrow
    ? Math.max(MIN_HEIGHT, vh - 16)
    : Math.min(700, Math.max(MIN_HEIGHT, vh - 140))
  let width = fallbackWidth
  let height = fallbackHeight
  try {
    const raw = localStorage.getItem(SIZE_KEY)
    if (raw) {
      const saved = JSON.parse(raw)
      if (typeof saved.width === 'number' && typeof saved.height === 'number') {
        width = saved.width
        height = saved.height
      }
    }
  } catch (error) {
    /* 忽略损坏的缓存 */
  }
  centerWindow(width, height)
}

const saveSize = () => {
  try {
    localStorage.setItem(SIZE_KEY, JSON.stringify({
      width: Math.round(shellWidth.value),
      height: Math.round(shellHeight.value)
    }))
  } catch (error) {
    /* 隐私模式写不了，忽略 */
  }
}

// ---------- 桌面端：拖动边缘缩放 ----------
let resizeState = null

const startResize = (event, handle) => {
  if (!shellRef.value) return
  resizeState = {
    handle,
    startX: event.clientX,
    startY: event.clientY,
    width: shellWidth.value,
    height: shellHeight.value,
    left: posX.value,
    top: posY.value
  }
  resizing.value = true
  window.addEventListener('pointermove', onResizeMove)
  window.addEventListener('pointerup', onResizeEnd)
  window.addEventListener('pointercancel', onResizeEnd)
  document.body.classList.add('fv-resizing')
}

const onResizeMove = (event) => {
  if (!resizeState) return
  const { handle, startX, startY, width, height, left, top } = resizeState
  const dx = event.clientX - startX
  const dy = event.clientY - startY
  let nextWidth = width
  let nextHeight = height
  let nextX = left
  let nextY = top
  if (handle.includes('e')) nextWidth = width + dx
  if (handle.includes('w')) nextWidth = width - dx
  if (handle.includes('s')) nextHeight = height + dy
  if (handle.includes('n')) nextHeight = height - dy

  const clamped = clampSize(nextWidth, nextHeight)
  // 拖左边/上边时，位置跟着尺寸收敛量一起修正 —— 这样被拖的角始终跟手
  if (handle.includes('w')) nextX = left + (width - clamped.width)
  if (handle.includes('n')) nextY = top + (height - clamped.height)

  shellWidth.value = clamped.width
  shellHeight.value = clamped.height
  clampPosition(nextX, nextY)
}

const onResizeEnd = () => {
  if (!resizeState) return
  resizeState = null
  resizing.value = false
  window.removeEventListener('pointermove', onResizeMove)
  window.removeEventListener('pointerup', onResizeEnd)
  window.removeEventListener('pointercancel', onResizeEnd)
  document.body.classList.remove('fv-resizing')
  saveSize()
}

// ---------- 移动端：双指开合缩放 ----------
let pinchState = null

const touchDistance = (touches) => {
  const [a, b] = touches
  return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY)
}

const onTouchStart = (event) => {
  if (event.touches.length !== 2) return
  // 双指落在画面区域 → 由 stage 的处理器缩放内容；落在顶栏/底栏/边框 → 缩放窗口
  if (event.target && stageRef.value && stageRef.value.contains(event.target)) return
  pinchState = {
    distance: touchDistance(event.touches) || 1,
    width: shellWidth.value,
    height: shellHeight.value
  }
}

const onTouchMove = (event) => {
  if (!pinchState || event.touches.length !== 2) return
  if (event.cancelable) event.preventDefault() // 阻止浏览器整页缩放
  const ratio = touchDistance(event.touches) / pinchState.distance
  resizeAroundCenter(pinchState.width * ratio, pinchState.height * ratio)
}

const onTouchEnd = (event) => {
  if (event.touches && event.touches.length >= 2) return
  if (!pinchState) return
  pinchState = null
  saveSize()
}

// ---------- 内容缩放/平移（微信式） ----------
const MAX_ZOOM = 5
const ZOOM_EPSILON = 1.01
const zoom = ref(1)
const panX = ref(0)
const panY = ref(0)
const panning = ref(false)
const pinching = ref(false)

const mediaTransformStyle = computed(() => ({
  transform: `translate3d(${panX.value}px, ${panY.value}px, 0) scale(${zoom.value})`,
  transition: panning.value || pinching.value ? 'none' : 'transform 0.16s ease-out'
}))

const resetZoom = () => {
  zoom.value = 1
  panX.value = 0
  panY.value = 0
}

const clampPan = () => {
  const stage = stageRef.value
  if (!stage) return
  if (zoom.value <= ZOOM_EPSILON) {
    panX.value = 0
    panY.value = 0
    return
  }
  const rect = stage.getBoundingClientRect()
  const maxX = (rect.width * (zoom.value - 1)) / 2
  const maxY = (rect.height * (zoom.value - 1)) / 2
  panX.value = Math.min(Math.max(panX.value, -maxX), maxX)
  panY.value = Math.min(Math.max(panY.value, -maxY), maxY)
}

/** 以屏幕坐标 (anchorX, anchorY) 为锚点缩放，锚点下的画面保持不动 */
const applyZoom = (nextZoom, anchorX, anchorY) => {
  const stage = stageRef.value
  const clamped = Math.min(MAX_ZOOM, Math.max(1, nextZoom))
  if (!stage) {
    zoom.value = clamped
    return
  }
  const rect = stage.getBoundingClientRect()
  const offsetX = anchorX - (rect.left + rect.width / 2)
  const offsetY = anchorY - (rect.top + rect.height / 2)
  const ratio = clamped / (zoom.value || 1)
  panX.value = offsetX - (offsetX - panX.value) * ratio
  panY.value = offsetY - (offsetY - panY.value) * ratio
  zoom.value = clamped
  clampPan()
}

const onWheel = (event) => {
  if (!['image', 'video'].includes(currentFileType.value)) return
  // 按滚动量缩放：鼠标一格 deltaY≈±100 → 约 ±10%，触控板/大滚动更明显
  const step = Math.min(0.5, Math.abs(event.deltaY) / 1000)
  const factor = event.deltaY > 0 ? 1 - step : 1 + step
  applyZoom(zoom.value * factor, event.clientX, event.clientY)
}

/** 双击/双击屏幕统一处理：还原或放大到 2.5 倍 */
const handleDoubleZoom = (clientX, clientY) => {
  if (!['image', 'video'].includes(currentFileType.value)) return
  if (zoom.value > ZOOM_EPSILON) {
    resetZoom()
  } else {
    applyZoom(2.5, clientX, clientY)
  }
}

// 双击检测（pointerup 计时）：比 dblclick 更可靠，鼠标与触摸统一
let lastTapInfo = { time: 0, x: 0, y: 0 }
let stageDownPos = null
const DOUBLE_TAP_DELAY = 320
const DOUBLE_TAP_DISTANCE = 26
const PAN_THRESHOLD = 8

const onStagePointerDown = (event) => {
  stageDownPos = { x: event.clientX, y: event.clientY }
  onPanStart(event)
}

const onStagePointerUp = (event) => {
  const down = stageDownPos
  stageDownPos = null
  onPanEnd()
  if (!down) return
  const moved = Math.hypot(event.clientX - down.x, event.clientY - down.y)
  if (moved > PAN_THRESHOLD) {
    lastTapInfo = { time: 0, x: 0, y: 0 }
    return
  }
  const now = Date.now()
  const isDouble = now - lastTapInfo.time < DOUBLE_TAP_DELAY &&
    Math.abs(event.clientX - lastTapInfo.x) < DOUBLE_TAP_DISTANCE &&
    Math.abs(event.clientY - lastTapInfo.y) < DOUBLE_TAP_DISTANCE
  lastTapInfo = { time: now, x: event.clientX, y: event.clientY }
  if (isDouble) {
    lastTapInfo = { time: 0, x: 0, y: 0 }
    handleDoubleZoom(event.clientX, event.clientY)
  }
}

// 双指缩放内容（落在画面区域上的双指手势）
let stagePinch = null

const onStageTouchStart = (event) => {
  if (event.touches.length !== 2) return
  if (!['image', 'video'].includes(currentFileType.value)) return
  pinching.value = true
  stagePinch = {
    distance: touchDistance(event.touches) || 1,
    zoom: zoom.value,
    centerX: (event.touches[0].clientX + event.touches[1].clientX) / 2,
    centerY: (event.touches[0].clientY + event.touches[1].clientY) / 2
  }
}

const onStageTouchMove = (event) => {
  if (!stagePinch || event.touches.length !== 2) return
  if (event.cancelable) event.preventDefault()
  const ratio = touchDistance(event.touches) / stagePinch.distance
  applyZoom(stagePinch.zoom * ratio, stagePinch.centerX, stagePinch.centerY)
}

const onStageTouchEnd = (event) => {
  if (event.touches && event.touches.length >= 2) return
  if (!stagePinch) return
  stagePinch = null
  pinching.value = false
  clampPan()
}

// 单指/鼠标拖动平移（仅在已放大时生效）
let panState = null

const onPanStart = (event) => {
  if (zoom.value <= ZOOM_EPSILON) return
  if (!['image', 'video'].includes(currentFileType.value)) return
  if (event.pointerType === 'mouse' && event.button !== 0) return
  panState = {
    startX: event.clientX,
    startY: event.clientY,
    panX: panX.value,
    panY: panY.value
  }
  panning.value = true
  window.addEventListener('pointermove', onPanMove)
  window.addEventListener('pointerup', onPanEnd)
  window.addEventListener('pointercancel', onPanEnd)
}

const onPanMove = (event) => {
  if (!panState) return
  panX.value = panState.panX + (event.clientX - panState.startX)
  panY.value = panState.panY + (event.clientY - panState.startY)
  clampPan()
}

const onPanEnd = () => {
  if (!panState) return
  panState = null
  panning.value = false
  window.removeEventListener('pointermove', onPanMove)
  window.removeEventListener('pointerup', onPanEnd)
  window.removeEventListener('pointercancel', onPanEnd)
}

// 视频：点击播放/暂停；已放大时拖动只是平移，不误触发播放切换
const onVideoClick = () => {
  if (zoom.value > ZOOM_EPSILON) return
  togglePlay()
}

// ---------- 视频控制 ----------
const formatTime = (seconds) => {
  if (!Number.isFinite(seconds) || seconds < 0) return '0:00'
  const total = Math.floor(seconds)
  const minutes = Math.floor(total / 60)
  const rest = total % 60
  return `${minutes}:${String(rest).padStart(2, '0')}`
}

const togglePlay = () => {
  const video = videoRef.value
  if (!video) return
  if (video.paused) video.play().catch(() => {})
  else video.pause()
}

const onLoadedMetadata = () => {
  const video = videoRef.value
  if (!video) return
  duration.value = Number.isFinite(video.duration) ? video.duration : 0
  volume.value = video.volume
  muted.value = video.muted
  video.loop = loop.value
  checkPictureInPicture()
}

const onTimeUpdate = () => {
  // 拖动进度条时不回写 currentTime，否则滑块会被视频的真实进度顶回去
  if (isSeeking.value) return
  const video = videoRef.value
  if (!video) return
  currentTime.value = video.currentTime
  if (Number.isFinite(video.duration)) duration.value = video.duration
}

const onProgress = () => {
  const video = videoRef.value
  if (!video || !video.buffered || video.buffered.length === 0) return
  try {
    buffered.value = video.buffered.end(video.buffered.length - 1)
  } catch (error) {
    /* 忽略 */
  }
}

const onEnded = () => {
  isPlaying.value = false
  if (loop.value) {
    const video = videoRef.value
    if (video) {
      video.currentTime = 0
      video.play().catch(() => {})
    }
  }
}

// ---------- 进度条拖动 ----------
// 拖动期间 @input 会高频触发，用 requestAnimationFrame 合并：每帧最多 seek 一次
let seekFrame = 0
let pendingSeekTime = null

const flushSeek = () => {
  if (seekFrame) {
    cancelAnimationFrame(seekFrame)
    seekFrame = 0
  }
  if (pendingSeekTime === null) return
  const video = videoRef.value
  if (video) video.currentTime = pendingSeekTime
  pendingSeekTime = null
}

const onSeekStart = () => {
  isSeeking.value = true
}

const onSeekEnd = () => {
  isSeeking.value = false
  // 松手时把最后一帧的 seek 立刻落地，避免停在旧位置
  flushSeek()
}

const onSeekInput = (event) => {
  const value = Number(event.target.value)
  currentTime.value = value
  pendingSeekTime = value
  if (seekFrame) return
  seekFrame = requestAnimationFrame(() => {
    seekFrame = 0
    if (pendingSeekTime === null) return
    const video = videoRef.value
    if (video) video.currentTime = pendingSeekTime
    pendingSeekTime = null
  })
}

const onVolumeInput = (event) => {
  const video = videoRef.value
  if (!video) return
  const value = Number(event.target.value)
  video.volume = value
  video.muted = value === 0
}

const onVolumeChange = () => {
  const video = videoRef.value
  if (!video) return
  volume.value = video.volume
  muted.value = video.muted
}

const toggleMute = () => {
  const video = videoRef.value
  if (!video) return
  video.muted = !video.muted
}

const toggleLoop = () => {
  loop.value = !loop.value
  const video = videoRef.value
  if (video) video.loop = loop.value
}

const toggleMenu = () => {
  menuOpen.value = !menuOpen.value
}

// ---------- 画中画 ----------
const checkPictureInPicture = () => {
  const video = videoRef.value
  const standard = !!(document.pictureInPictureEnabled && video && typeof video.requestPictureInPicture === 'function')
  const webkit = !!(video && typeof video.webkitSetPresentationMode === 'function')
  canPictureInPicture.value = standard || webkit
}

const togglePictureInPicture = async () => {
  const video = videoRef.value
  if (!video) return
  try {
    if (document.pictureInPictureElement) {
      await document.exitPictureInPicture()
      isPip.value = false
      return
    }
    if (typeof video.requestPictureInPicture === 'function') {
      await video.requestPictureInPicture()
      isPip.value = true
    } else if (typeof video.webkitSetPresentationMode === 'function') {
      const next = video.webkitPresentationMode === 'picture-in-picture' ? 'inline' : 'picture-in-picture'
      video.webkitSetPresentationMode(next)
      isPip.value = next === 'picture-in-picture'
    }
  } catch (error) {
    /* 用户取消/不支持，忽略 */
  }
}

// 画中画状态以浏览器事件为准：用户可能直接点 PiP 小窗的关闭按钮
const onEnterPictureInPicture = () => {
  isPip.value = true
}

const onLeavePictureInPicture = () => {
  isPip.value = false
}

// Safari 旧版没有标准事件，用 webkitpresentationmodechanged 兜底
const onWebkitPresentationModeChanged = () => {
  const video = videoRef.value
  isPip.value = !!video && video.webkitPresentationMode === 'picture-in-picture'
}

// ---------- 全屏 ----------
const toggleFullscreen = () => {
  const target = shellRef.value
  if (!target) return
  const active = document.fullscreenElement || document.webkitFullscreenElement
  if (active) {
    const exit = document.exitFullscreen || document.webkitExitFullscreen
    if (exit) exit.call(document).catch?.(() => {})
    return
  }
  const request = target.requestFullscreen || target.webkitRequestFullscreen
  if (request) request.call(target).catch?.(() => {})
}

const onFullscreenChange = () => {
  isFullscreen.value = !!(document.fullscreenElement || document.webkitFullscreenElement)
  if (!isFullscreen.value) centerWindow()
}

// ---------- 文件图标 ----------
// 文件类型判断统一在 utils/fileTypes，这里只负责按扩展名挑图标
const getOfficeViewerUrl = (fileUrl) => `https://view.officeapps.live.com/op/embed.aspx?src=${encodeURIComponent(fileUrl)}`

const getFileIcon = (file) => {
  if (!file) return 'bi bi-file-earmark'
  const ext = getExtension(file)
  const map = {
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
  return map[ext] || 'bi bi-file-earmark'
}

// ---------- 打开 / 关闭 / 翻页 ----------
const pauseMedia = () => {
  if (videoRef.value) videoRef.value.pause()
  if (audioRef.value) audioRef.value.pause()
}

const resetMediaState = () => {
  isPlaying.value = false
  currentTime.value = 0
  duration.value = 0
  buffered.value = 0
  menuOpen.value = false
  // 切文件时视频元素会重建，画中画状态随之重置
  isPip.value = false
  isSeeking.value = false
  pendingSeekTime = null
  if (seekFrame) {
    cancelAnimationFrame(seekFrame)
    seekFrame = 0
  }
}

const startPlayback = () => {
  nextTick(() => {
    checkPictureInPicture()
    const video = videoRef.value
    if (video) video.play().catch(() => {})
  })
}

const open = () => {
  const lastIndex = Math.max((props.files?.length || 1) - 1, 0)
  currentIndex.value = Math.min(Math.max(props.initialIndex || 0, 0), lastIndex)
  loadSavedSize()
  resetMediaState()
  resetZoom()
  visible.value = true
  document.body.style.overflow = 'hidden'
  startPlayback()
}

const close = () => {
  if (!visible.value) return
  pauseMedia()
  isSeeking.value = false
  flushSeek()
  resetZoom()
  visible.value = false
  document.body.style.overflow = ''
  if (document.pictureInPictureElement) document.exitPictureInPicture().catch(() => {})
  isPip.value = false
  emit('close')
}

const onOverlayClick = () => close()

const stepTo = (index) => {
  if (index < 0 || index > props.files.length - 1 || index === currentIndex.value) return
  pauseMedia()
  currentIndex.value = index
  resetMediaState()
  resetZoom()
  startPlayback()
}

const prevFile = () => stepTo(currentIndex.value - 1)
const nextFile = () => stepTo(currentIndex.value + 1)

// 下载：优先 fetch 成 blob 再用 <a download> 保存，
// 这样跨域静态资源也能以原始文件名下载；fetch 失败时回退到直接打开链接
const downloadFile = async () => {
  if (!currentFile.value) return
  const fileName = displayFileName(currentFile.value)
  const fileUrl = currentFileUrl.value
  let objectUrl = ''
  try {
    const response = await fetch(fileUrl)
    if (!response.ok) throw new Error(`下载失败：${response.status}`)
    const blob = await response.blob()
    objectUrl = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = objectUrl
    link.download = fileName
    document.body.appendChild(link)
    link.click()
    link.remove()
  } catch (error) {
    // 跨域策略/网络异常时不阻塞用户：退回浏览器默认下载
    const link = document.createElement('a')
    link.href = fileUrl
    link.download = fileName
    link.target = '_blank'
    link.rel = 'noopener'
    document.body.appendChild(link)
    link.click()
    link.remove()
  } finally {
    if (objectUrl) URL.revokeObjectURL(objectUrl)
  }
}

// ---------- 键盘 ----------
// 焦点在输入框/按钮里时不劫持按键：进度条、音量条和按钮都有自己的原生键盘操作
const isEditableTarget = (target) => {
  if (!target || typeof target !== 'object') return false
  if (target.isContentEditable === true) return true
  const tagName = String(target.tagName || '').toLowerCase()
  return tagName === 'input' || tagName === 'textarea' || tagName === 'select' || tagName === 'button'
}

const onKeyDown = (event) => {
  if (!visible.value) return
  // 带修饰键的组合键留给浏览器/系统
  if (event.ctrlKey || event.metaKey || event.altKey) return

  if (event.key === 'Escape') {
    // 全屏状态下 Esc 先只退出全屏，不关闭预览
    if (document.fullscreenElement || document.webkitFullscreenElement) return
    event.preventDefault()
    close()
    return
  }

  if (isEditableTarget(event.target)) return

  switch (event.key) {
    case 'ArrowLeft':
      event.preventDefault()
      prevFile()
      break
    case 'ArrowRight':
      event.preventDefault()
      nextFile()
      break
    case ' ':
      if (currentFileType.value === 'video') {
        event.preventDefault()
        togglePlay()
      }
      break
    case 'f':
    case 'F':
      if (currentFileType.value === 'video') {
        event.preventDefault()
        toggleFullscreen()
      }
      break
    default:
      break
  }
}

// ---------- 视口变化收敛尺寸 ----------
const onViewportResize = () => {
  if (isFullscreen.value) return
  const clamped = clampSize(shellWidth.value, shellHeight.value)
  shellWidth.value = clamped.width
  shellHeight.value = clamped.height
  clampPosition(posX.value, posY.value)
}

const onDocumentClick = () => {
  if (menuOpen.value) menuOpen.value = false
}

// ---------- 全局监听 ----------
// 只有打开时才挂：每张卡片都会常驻渲染一份预览组件，
// 无条件 onMounted 会让首屏 15 张卡片就堆上 90 个全局监听器
let globalListenersBound = false

const bindGlobalListeners = () => {
  if (globalListenersBound) return
  globalListenersBound = true
  document.addEventListener('keydown', onKeyDown)
  document.addEventListener('fullscreenchange', onFullscreenChange)
  document.addEventListener('webkitfullscreenchange', onFullscreenChange)
  // capture 阶段用于点击任意位置关闭「更多」菜单
  document.addEventListener('click', onDocumentClick, true)
  window.addEventListener('resize', onViewportResize)
  window.addEventListener('orientationchange', onViewportResize)
}

const unbindGlobalListeners = () => {
  if (!globalListenersBound) return
  globalListenersBound = false
  document.removeEventListener('keydown', onKeyDown)
  document.removeEventListener('fullscreenchange', onFullscreenChange)
  document.removeEventListener('webkitfullscreenchange', onFullscreenChange)
  document.removeEventListener('click', onDocumentClick, true)
  window.removeEventListener('resize', onViewportResize)
  window.removeEventListener('orientationchange', onViewportResize)
}

// ---------- 生命周期 ----------
watch(visible, (value) => {
  if (value) bindGlobalListeners()
  else unbindGlobalListeners()
}, { immediate: true })

watch(() => props.files, () => {
  if (!visible.value) return
  const lastIndex = Math.max(props.files.length - 1, 0)
  if (currentIndex.value > lastIndex) currentIndex.value = lastIndex
})

onBeforeUnmount(() => {
  // 兜底：组件被销毁时一定摘干净监听
  unbindGlobalListeners()
  onResizeEnd()
  onPanEnd()
  isSeeking.value = false
  pendingSeekTime = null
  if (seekFrame) {
    cancelAnimationFrame(seekFrame)
    seekFrame = 0
  }
  document.body.style.overflow = ''
  document.body.classList.remove('fv-resizing')
})

defineExpose({ open, close })
</script>

<style scoped>
.fv-overlay {
  position: fixed;
  inset: 0;
  z-index: 100000;
  padding: 16px;
  background: rgba(0, 0, 0, 0.74);
}

.fv-shell {
  position: absolute;
  color: #fff;
  touch-action: pan-y;
}

.fv-window {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-radius: 14px;
  background: #000;
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.6);
}

/* ==================== 磨砂玻璃条 ==================== */
.fv-bar {
  position: absolute;
  left: 0;
  right: 0;
  z-index: 6;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  background: rgba(18, 18, 22, 0.55);
  -webkit-backdrop-filter: blur(18px) saturate(160%);
  backdrop-filter: blur(18px) saturate(160%);
}

.fv-topbar {
  top: 0;
  justify-content: space-between;
  border-bottom: 1px solid rgba(255, 255, 255, 0.14);
}

.fv-bottombar {
  bottom: 0;
  border-top: 1px solid rgba(255, 255, 255, 0.14);
}

.fv-bar-group {
  display: flex;
  align-items: center;
  gap: 4px;
}

/* ==================== 按钮 ==================== */
.fv-btn {
  width: 32px;
  height: 32px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: #fff;
  font-size: 1rem;
  line-height: 1;
  cursor: pointer;
  transition: background 0.15s, opacity 0.15s;
}

.fv-btn:hover {
  background: rgba(255, 255, 255, 0.16);
}

.fv-btn:active {
  background: rgba(255, 255, 255, 0.24);
}

.fv-btn.active {
  background: var(--primary-color);
}

.fv-btn.disabled,
.fv-btn:disabled {
  opacity: 0.28;
  pointer-events: none;
}

.fv-btn-close:hover {
  background: #e53935;
}

/* ==================== 内容区 ==================== */
.fv-stage {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  background: #000;
}

.fv-image {
  width: 100%;
  height: 100%;
  object-fit: contain;
  display: block;
  user-select: none;
  will-change: transform;
  transform-origin: center center;
}

.fv-video {
  width: 100%;
  height: 100%;
  object-fit: contain;
  background: #000;
  display: block;
  cursor: pointer;
  will-change: transform;
  transform-origin: center center;
}

/* 已放大时：可以拖动平移 */
.fv-stage.is-zoomed {
  cursor: grab;
}

.fv-stage.is-zoomed.is-panning {
  cursor: grabbing;
}

.fv-stage.is-zoomed .fv-video {
  cursor: grab;
}

/* 缩放比例提示 */
.fv-zoom-badge {
  position: absolute;
  left: 12px;
  bottom: 54px;
  z-index: 7;
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.55);
  color: #fff;
  font-size: 0.75rem;
  font-variant-numeric: tabular-nums;
  pointer-events: none;
  backdrop-filter: blur(6px);
}

.fv-frame {
  width: 100%;
  height: 100%;
  border: none;
  display: block;
  background: #fff;
}

.fv-audio-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 22px;
  padding: 24px;
}

.fv-audio-icon {
  font-size: 4rem;
  opacity: 0.9;
}

.fv-audio {
  width: min(460px, 100%);
  height: 42px;
}

.fv-other {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  padding: 28px;
  text-align: center;
}

.fv-other-icon {
  font-size: 5rem;
  opacity: 0.85;
}

.fv-other-name {
  max-width: 90%;
  margin: 0;
  font-size: 1.05rem;
  word-break: break-all;
}

.fv-primary-btn {
  padding: 10px 22px;
  border: none;
  border-radius: 10px;
  background: var(--primary-color);
  color: #fff;
  font-weight: 600;
  cursor: pointer;
}

/* ==================== 进度条 / 音量 ==================== */
.fv-time {
  flex: 0 0 auto;
  min-width: 74px;
  text-align: center;
  font-size: 0.8rem;
  font-variant-numeric: tabular-nums;
  opacity: 0.9;
}

.fv-seek {
  flex: 1 1 auto;
  min-width: 60px;
  height: 4px;
  margin: 0 4px;
  appearance: none;
  -webkit-appearance: none;
  border-radius: 999px;
  outline: none;
  cursor: pointer;
  background: rgba(255, 255, 255, 0.16);
}

.fv-seek::-webkit-slider-thumb {
  appearance: none;
  -webkit-appearance: none;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 0 0 2px rgba(0, 0, 0, 0.35);
  cursor: pointer;
}

.fv-seek::-moz-range-thumb {
  width: 12px;
  height: 12px;
  border: none;
  border-radius: 50%;
  background: #fff;
  cursor: pointer;
}

.fv-volume {
  flex: 0 0 auto;
  width: 64px;
  height: 4px;
  appearance: none;
  -webkit-appearance: none;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.28);
  outline: none;
  cursor: pointer;
}

.fv-volume::-webkit-slider-thumb {
  appearance: none;
  -webkit-appearance: none;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #fff;
}

.fv-volume::-moz-range-thumb {
  width: 10px;
  height: 10px;
  border: none;
  border-radius: 50%;
  background: #fff;
}

.fv-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.86rem;
}

.fv-counter {
  flex: 0 0 auto;
  padding: 2px 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.14);
  font-size: 0.78rem;
}

/* ==================== 更多菜单 ==================== */
.fv-menu {
  position: absolute;
  right: 10px;
  bottom: 52px;
  z-index: 8;
  min-width: 140px;
  padding: 6px;
  border-radius: 10px;
  background: rgba(24, 24, 28, 0.92);
  border: 1px solid rgba(255, 255, 255, 0.14);
  -webkit-backdrop-filter: blur(14px);
  backdrop-filter: blur(14px);
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.45);
}

.fv-menu-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: #fff;
  font-size: 0.86rem;
  text-align: left;
  cursor: pointer;
}

.fv-menu-item:hover {
  background: rgba(255, 255, 255, 0.14);
}

/* ==================== 缩放手柄 ==================== */
.fv-handle {
  position: absolute;
  z-index: 20;
  touch-action: none;
}

.handle-n { top: 0; left: 14px; right: 14px; height: 8px; cursor: ns-resize; }
.handle-s { bottom: 0; left: 14px; right: 14px; height: 8px; cursor: ns-resize; }
.handle-w { left: 0; top: 14px; bottom: 14px; width: 8px; cursor: ew-resize; }
.handle-e { right: 0; top: 14px; bottom: 14px; width: 8px; cursor: ew-resize; }
.handle-nw { top: 0; left: 0; width: 16px; height: 16px; cursor: nwse-resize; }
.handle-ne { top: 0; right: 0; width: 16px; height: 16px; cursor: nesw-resize; }
.handle-sw { bottom: 0; left: 0; width: 16px; height: 16px; cursor: nesw-resize; }
.handle-se {
  bottom: 0;
  right: 0;
  width: 22px;
  height: 22px;
  cursor: nwse-resize;
  background: linear-gradient(135deg, transparent 46%, rgba(255, 255, 255, 0.55) 47%, rgba(255, 255, 255, 0.55) 55%, transparent 56%);
}

.fv-resize-hint {
  position: absolute;
  right: 3px;
  bottom: 3px;
  z-index: 19;
  font-size: 11px;
  color: rgba(255, 255, 255, 0.55);
  pointer-events: none;
}

/* 拖动缩放时禁止选中文本 */
:global(.fv-resizing) {
  user-select: none;
}

.is-fullscreen {
  left: 0 !important;
  top: 0 !important;
  width: 100vw !important;
  height: 100vh !important;
  max-width: none;
  max-height: none;
}

.is-fullscreen .fv-window {
  border-radius: 0;
}

/* ==================== 全屏/小屏适配 ==================== */
@media (max-width: 640px) {
  .fv-overlay { padding: 0; }
  .fv-volume { display: none; }
  .fv-time { min-width: 62px; font-size: 0.74rem; }
  .fv-btn { width: 30px; height: 30px; }
  .fv-handle { display: none; } /* 手机上用手势缩放，只留右下角 */
  .handle-se { display: block; }
}

@media (max-height: 480px) {
  .fv-bar { padding: 4px 8px; }
  .fv-btn { width: 28px; height: 28px; }
}
</style>

<style scoped>
/* ===== 手机端适配：底栏避开手势条 / 按钮加大触控区域 ===== */
.fv-overlay {
  background: var(--ui-overlay);
}

@media (max-width: 640px) {
  .fv-overlay {
    padding: 6px;
  }

  .fv-window {
    border-radius: 12px;
  }

  .fv-bar {
    padding: 6px 8px;
  }

  .fv-bottombar {
    padding-bottom: calc(6px + env(safe-area-inset-bottom, 0px));
  }

  .fv-btn {
    width: 38px;
    height: 38px;
    font-size: 1.05rem;
  }

  .fv-time {
    min-width: 62px;
    font-size: 0.75rem;
  }

  .fv-zoom-badge {
    bottom: calc(56px + env(safe-area-inset-bottom, 0px));
    left: 8px;
  }

  .fv-audio-box {
    padding: 16px;
    gap: 16px;
  }

  .fv-other {
    padding: 20px;
  }

  .fv-other-icon {
    font-size: 3.5rem;
  }
}
</style>

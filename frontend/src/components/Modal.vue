<template>
  <Teleport to="body">
    <Transition name="ui-modal">
      <div v-if="visible" class="modal-overlay" @click.self="handleOverlayClick">
        <div
          ref="dialogRef"
          class="modal-content-wrapper"
          role="dialog"
          aria-modal="true"
          :aria-label="title || '对话框'"
          tabindex="-1"
          :style="{ maxWidth, maxHeight }"
        >
          <!-- 头部 -->
          <header v-if="title || showClose" class="modal-head">
            <h2 class="modal-title">{{ title }}</h2>
            <button
              v-if="showClose"
              type="button"
              class="modal-close-btn"
              :aria-label="closeLabel"
              @click="close"
            >
              <i class="bi bi-x-lg"></i>
            </button>
          </header>

          <!-- 内容 -->
          <div class="modal-body">
            <slot></slot>
          </div>

          <!-- 底部 -->
          <footer v-if="showFooter" class="modal-footer">
            <slot name="footer"></slot>
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue'

const props = defineProps({
  visible: { type: Boolean, default: false },
  title: { type: String, default: '' },
  showClose: { type: Boolean, default: true },
  closeLabel: { type: String, default: '关闭' },
  showFooter: { type: Boolean, default: false },
  closeOnOverlayClick: { type: Boolean, default: true },
  closeOnEscape: { type: Boolean, default: true },
  maxWidth: { type: String, default: '560px' },
  maxHeight: { type: String, default: '85dvh' }
})

const emit = defineEmits(['close', 'update:visible'])

const bodyOverflow = ref('')
const dialogRef = ref(null)
let previousActiveElement = null

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'textarea:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  '[tabindex]:not([tabindex="-1"])'
].join(',')

const getFocusable = () => {
  if (!dialogRef.value) return []
  return Array.from(dialogRef.value.querySelectorAll(FOCUSABLE_SELECTOR))
    .filter((el) => el.offsetParent !== null || el === document.activeElement)
}

const focusFirst = async () => {
  await nextTick()
  const focusable = getFocusable()
  if (focusable.length > 0) {
    focusable[0].focus()
  } else {
    dialogRef.value?.focus?.()
  }
}

const lockScroll = () => {
  bodyOverflow.value = document.body.style.overflow
  document.body.style.overflow = 'hidden'
}

const unlockScroll = () => {
  document.body.style.overflow = bodyOverflow.value || ''
}

watch(() => props.visible, (newVal) => {
  if (newVal) {
    previousActiveElement = document.activeElement
    lockScroll()
    focusFirst()
  } else {
    unlockScroll()
    // 关闭后把焦点还给触发按钮，键盘用户不会“丢失位置”
    if (previousActiveElement && typeof previousActiveElement.focus === 'function') {
      previousActiveElement.focus()
    }
    previousActiveElement = null
  }
}, { immediate: true })

const close = () => {
  emit('close')
  emit('update:visible', false)
}

const handleOverlayClick = () => {
  if (props.closeOnOverlayClick) close()
}

const handleKeyDown = (event) => {
  if (!props.visible) return
  if (props.closeOnEscape && event.key === 'Escape') {
    close()
    return
  }
  if (event.key !== 'Tab') return

  // 焦点陷阱：Tab 只在弹窗内循环，避免键盘焦点跑到背后的页面
  const focusable = getFocusable()
  if (focusable.length === 0) {
    event.preventDefault()
    dialogRef.value?.focus?.()
    return
  }
  const first = focusable[0]
  const last = focusable[focusable.length - 1]
  const active = document.activeElement
  if (event.shiftKey && (active === first || active === dialogRef.value)) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && active === last) {
    event.preventDefault()
    first.focus()
  }
}

onMounted(() => {
  document.addEventListener('keydown', handleKeyDown)
})

onUnmounted(() => {
  document.removeEventListener('keydown', handleKeyDown)
  if (props.visible) unlockScroll()
})

defineExpose({ close })
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  inset: 0;
  z-index: 9999;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: var(--ui-overlay);
  -webkit-backdrop-filter: blur(10px);
  backdrop-filter: blur(10px);
}

.modal-content-wrapper {
  position: relative;
  display: flex;
  flex-direction: column;
  width: 92vw;
  max-width: 560px;
  max-height: 85dvh;
  overflow: hidden;
  background: var(--ui-surface);
  border: 1px solid var(--ui-line);
  border-radius: var(--ui-radius-card);
  box-shadow: var(--ui-shadow-lg);
}

.modal-head {
  position: relative;
  display: flex;
  align-items: center;
  min-height: 56px;
  padding: 14px 20px;
  border-bottom: 1px solid var(--ui-line);
  flex-shrink: 0;
}

.modal-title {
  font-size: 17px;
  font-weight: 700;
  color: var(--ui-ink);
}

.modal-close-btn {
  position: absolute;
  top: 50%;
  right: 14px;
  transform: translateY(-50%);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border: none;
  border-radius: 999px;
  background: var(--ui-surface-2);
  color: var(--ui-ink-2);
  font-size: 13px;
  transition: background-color var(--ui-transition), color var(--ui-transition);
}

.modal-close-btn:hover {
  background: var(--ui-surface-3);
  color: var(--ui-ink);
}

.modal-body {
  flex: 1;
  min-height: 0;
  padding: 18px 20px;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.modal-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  padding: 14px 20px;
  border-top: 1px solid var(--ui-line);
  background: var(--ui-surface);
  flex-shrink: 0;
}

/* 过渡 */
.ui-modal-enter-active,
.ui-modal-leave-active {
  transition: opacity 180ms var(--ui-ease);
}

.ui-modal-enter-active .modal-content-wrapper,
.ui-modal-leave-active .modal-content-wrapper {
  transition: transform 180ms var(--ui-ease), opacity 180ms var(--ui-ease);
}

.ui-modal-enter-from,
.ui-modal-leave-to {
  opacity: 0;
}

.ui-modal-enter-from .modal-content-wrapper,
.ui-modal-leave-to .modal-content-wrapper {
  transform: translateY(10px) scale(0.98);
  opacity: 0;
}

/* 手机：接近底部弹出的全宽面板，方便单手操作 */
@media (max-width: 640px) {
  .modal-overlay {
    align-items: flex-end;
    padding: 0;
    padding-bottom: env(safe-area-inset-bottom, 0px);
  }

  .modal-content-wrapper {
    width: 100%;
    max-width: 100%;
    max-height: 92dvh;
    border-radius: 20px 20px 0 0;
    border-bottom: none;
  }

  .modal-head {
    min-height: 52px;
    padding: 12px 16px;
  }

  .modal-body {
    padding: 16px;
  }

  .modal-footer {
    padding: 12px 16px calc(12px + env(safe-area-inset-bottom, 0px));
  }

  .modal-footer :deep(.ui-btn) {
    flex: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .ui-modal-enter-active,
  .ui-modal-leave-active,
  .ui-modal-enter-active .modal-content-wrapper,
  .ui-modal-leave-active .modal-content-wrapper {
    transition: none;
  }
}
</style>

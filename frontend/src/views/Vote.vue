<template>
  <div class="ui-page vote-page">
    <template v-if="loading">
      <div class="vote-loading">
        <span class="ui-spinner" aria-hidden="true"></span>
        <span>正在加载投票…</span>
      </div>
    </template>

    <template v-else>
      <header class="ui-page-header">
        <div class="ui-page-header-main">
          <h1 class="ui-page-title">投票</h1>
          <p class="ui-page-sub">校园里的小投票，投一票听听大家怎么想。每个投票每台设备限投一次。</p>
        </div>
        <div class="ui-page-actions">
          <button type="button" class="ui-btn ui-btn--primary ui-btn--sm" @click="openCreate">
            <i class="bi bi-plus-lg" aria-hidden="true"></i>
            发起投票
          </button>
        </div>
      </header>

      <div v-if="loadError" class="ui-empty vote-empty">
        <i class="bi bi-exclamation-triangle" aria-hidden="true"></i>
        <p class="ui-empty-title">加载失败</p>
        <p class="ui-empty-sub">{{ loadError }}</p>
        <button type="button" class="ui-btn ui-btn--primary ui-btn--sm" @click="loadPolls">重试</button>
      </div>

      <div v-else-if="polls.length === 0" class="ui-empty vote-empty">
        <i class="bi bi-bar-chart" aria-hidden="true"></i>
        <p class="ui-empty-title">还没有投票</p>
        <p class="ui-empty-sub">发起第一个校园投票，看看大家的想法。</p>
        <button type="button" class="ui-btn ui-btn--primary ui-btn--sm" @click="openCreate">
          <i class="bi bi-plus-lg" aria-hidden="true"></i>
          发起投票
        </button>
      </div>

      <div v-else class="poll-list">
        <PollCard
          v-for="poll in polls"
          :key="poll.id"
          :poll="poll"
          :pending="votingId === poll.id"
          :disabled="!!votingId"
          @vote="handleVote"
        />
      </div>
    </template>

    <!-- 发起投票弹窗 -->
    <Modal
      :visible="showCreateModal"
      title="发起投票"
      :show-footer="true"
      @close="closeCreate"
      @update:visible="handleCreateModalUpdate"
    >
      <template #default>
        <div class="create-form">
          <label class="create-label" for="poll-title">投票内容</label>
          <textarea
            id="poll-title"
            ref="titleInput"
            v-model="newTitle"
            class="ui-textarea create-textarea"
            rows="3"
            :maxlength="TITLE_MAX_LENGTH"
            placeholder="例如：食堂是否应该延长晚餐供应时间？"
            @keydown.ctrl.enter="handleCreate"
          ></textarea>

          <div class="create-options-head">
            <span class="create-label">选项</span>
            <span class="ui-faint">{{ newOptions.length }}/{{ OPTION_MAX_COUNT }} · 至少 {{ OPTION_MIN_COUNT }} 项</span>
          </div>

          <div class="create-options">
            <div v-for="(option, index) in newOptions" :key="index" class="create-option-row">
              <span class="create-option-index" aria-hidden="true">{{ index + 1 }}</span>
              <input
                v-model="newOptions[index]"
                type="text"
                class="ui-input create-option-input"
                :maxlength="OPTION_MAX_LENGTH"
                :placeholder="`选项 ${index + 1}`"
                :aria-label="`选项 ${index + 1}`"
                @keydown.enter.prevent="handleOptionEnter(index)"
              >
              <button
                type="button"
                class="create-option-remove"
                :disabled="newOptions.length <= OPTION_MIN_COUNT"
                aria-label="删除该选项"
                title="删除该选项"
                @click="removeOption(index)"
              >
                <i class="bi bi-x-lg"></i>
              </button>
            </div>
          </div>

          <div class="create-options-actions">
            <button
              type="button"
              class="ui-btn ui-btn--sm"
              :disabled="newOptions.length >= OPTION_MAX_COUNT"
              @click="addOption"
            >
              <i class="bi bi-plus-lg" aria-hidden="true"></i>
              添加选项
            </button>
            <span class="ui-faint">每个选项不超过 {{ OPTION_MAX_LENGTH }} 字</span>
          </div>

          <div class="create-counter">
            <span class="ui-faint">发起后其他人可在校园墙与投票页直接参与</span>
            <span :class="{ 'near-limit': newTitle.length >= TITLE_MAX_LENGTH - 20 }">
              {{ newTitle.length }}/{{ TITLE_MAX_LENGTH }}
            </span>
          </div>
        </div>
      </template>
      <template #footer>
        <button type="button" class="ui-btn" :disabled="creating" @click="closeCreate">取消</button>
        <button
          type="button"
          class="ui-btn ui-btn--primary"
          :disabled="creating || !canCreate"
          @click="handleCreate"
        >
          <span v-if="creating" class="ui-spinner create-spinner" aria-hidden="true"></span>
          {{ creating ? '发布中…' : '发布' }}
        </button>
      </template>
    </Modal>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import PollCard from '../components/PollCard.vue'
import Modal from '../components/Modal.vue'
import {
  createPoll,
  fetchPolls,
  submitVote,
  TITLE_MAX_LENGTH,
  OPTION_MIN_COUNT,
  OPTION_MAX_COUNT,
  OPTION_MAX_LENGTH
} from '../services/polls'
import { toast } from '../utils/toast'

const polls = ref([])
const loading = ref(true)
const loadError = ref('')

const showCreateModal = ref(false)
const newTitle = ref('')
const newOptions = ref(['', ''])
const creating = ref(false)
const titleInput = ref(null)
const votingId = ref('')

const canCreate = computed(() => {
  if (!newTitle.value.trim()) return false
  if (newOptions.value.length < OPTION_MIN_COUNT || newOptions.value.length > OPTION_MAX_COUNT) return false
  return newOptions.value.every((option) => String(option || '').trim())
})

const loadPolls = async () => {
  loading.value = true
  loadError.value = ''
  try {
    polls.value = await fetchPolls()
  } catch (error) {
    loadError.value = error?.message || '加载投票失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

const handleVote = async (pollId, choice) => {
  if (votingId.value) return
  votingId.value = pollId
  try {
    const updated = await submitVote(pollId, choice)
    polls.value = polls.value.map((poll) => (poll.id === updated.id ? updated : poll))
    toast.success('投票成功')
  } catch (error) {
    toast.error(error?.message || '投票失败，请稍后重试')
  } finally {
    votingId.value = ''
  }
}

const resetCreateForm = () => {
  newTitle.value = ''
  newOptions.value = ['', '']
}

const openCreate = async () => {
  resetCreateForm()
  showCreateModal.value = true
  await nextTick()
  titleInput.value?.focus?.()
}

const closeCreate = () => {
  if (creating.value) return
  showCreateModal.value = false
}

const handleCreateModalUpdate = (value) => {
  showCreateModal.value = value
}

const addOption = () => {
  if (newOptions.value.length >= OPTION_MAX_COUNT) return
  newOptions.value = [...newOptions.value, '']
}

const removeOption = (index) => {
  if (newOptions.value.length <= OPTION_MIN_COUNT) return
  newOptions.value = newOptions.value.filter((_, optionIndex) => optionIndex !== index)
}

// 选项输入框里按回车：最后一格且未到上限时补充一个新选项
const handleOptionEnter = (index) => {
  if (index === newOptions.value.length - 1 && newOptions.value.length < OPTION_MAX_COUNT) {
    addOption()
    nextTick(() => {
      const inputs = document.querySelectorAll('.create-option-input')
      inputs[inputs.length - 1]?.focus?.()
    })
  }
}

const handleCreate = async () => {
  if (creating.value) return
  const text = newTitle.value.trim()
  if (!text) {
    toast.warning('请输入投票内容')
    return
  }

  const options = newOptions.value.map((option) => String(option ?? '').trim())
  if (options.length < OPTION_MIN_COUNT) {
    toast.warning(`至少需要 ${OPTION_MIN_COUNT} 个选项`)
    return
  }
  if (options.length > OPTION_MAX_COUNT) {
    toast.warning(`最多支持 ${OPTION_MAX_COUNT} 个选项`)
    return
  }
  if (options.some((option) => !option)) {
    toast.warning('选项内容不能为空')
    return
  }
  if (new Set(options).size !== options.length) {
    toast.warning('选项内容不能重复')
    return
  }

  creating.value = true
  try {
    await createPoll(text, options)
    newTitle.value = ''
    newOptions.value = ['', '']
    showCreateModal.value = false
    toast.success('发起投票成功')
    await loadPolls()
  } catch (error) {
    toast.error(error?.message || '发起投票失败，请稍后重试')
  } finally {
    creating.value = false
  }
}

onMounted(loadPolls)
</script>

<style scoped>
.vote-page {
  padding-top: 36px;
}

.vote-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 80px 16px;
  color: var(--ui-ink-3);
  font-size: 14px;
}

.vote-empty {
  padding: 72px 24px;
}

.poll-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.create-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.create-label {
  font-size: 13px;
  font-weight: 650;
  color: var(--ui-ink-2);
}

.create-textarea {
  min-height: 84px;
  font-size: 15px;
  line-height: 1.65;
}

/* 自定义选项 */
.create-options-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-top: 2px;
}

.create-options {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.create-option-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.create-option-index {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  flex-shrink: 0;
  border-radius: 999px;
  background: var(--ui-surface-2);
  color: var(--ui-ink-3);
  font-size: 11.5px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.create-option-input {
  flex: 1;
  min-width: 0;
  height: 40px;
}

.create-option-remove {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--ui-ink-3);
  font-size: 11px;
  transition: background-color var(--ui-transition), color var(--ui-transition);
}

.create-option-remove:not(:disabled):hover {
  background: var(--ui-bad-soft);
  color: var(--ui-bad);
}

.create-option-remove:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}

.create-options-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.create-options-actions .ui-faint {
  font-size: 12px;
}

.create-counter {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 12px;
  color: var(--ui-ink-3);
}

.create-counter .near-limit {
  color: var(--ui-bad);
  font-weight: 600;
}

.create-spinner {
  width: 14px;
  height: 14px;
  border-width: 2px;
  border-top-color: currentColor;
}

@media (max-width: 1024px) {
  .vote-page {
    padding-top: 22px;
  }
}

@media (max-width: 480px) {
  .vote-page {
    padding-top: 16px;
  }

  .poll-list {
    gap: 12px;
  }
}
</style>

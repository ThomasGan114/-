<template>
  <article class="poll-card ui-card" :class="{ 'is-locked': locked }">
    <!-- 顶部：发起人占位 + 时间 + 状态 -->
    <div class="poll-head">
      <span class="ui-avatar poll-avatar" aria-hidden="true">
        <i class="bi bi-bar-chart-fill"></i>
      </span>
      <div class="poll-meta">
        <span class="poll-author">校园投票</span>
        <span class="poll-time">{{ formattedTime }}</span>
      </div>
      <span class="ui-badge" :class="poll.ended ? '' : 'ui-badge--ok'">
        {{ poll.ended ? '已结束' : '进行中' }}
      </span>
    </div>

    <p class="poll-title">{{ poll.title }}</p>

    <!-- 选项：条内填充 + 圆点 + 百分比，数量 2–5 个 -->
    <div class="poll-options" role="group" aria-label="投票选项">
      <button
        v-for="option in optionList"
        :key="option.id"
        type="button"
        class="poll-option"
        :class="{ 'is-chosen': poll.myVote === option.id, 'is-disabled': voteDisabled }"
        :disabled="voteDisabled"
        :aria-pressed="poll.myVote === option.id"
        :title="option.text"
        @click.stop="choose(option.id)"
      >
        <span class="option-fill" :style="{ width: option.width + '%' }" aria-hidden="true"></span>
        <span class="option-radio" aria-hidden="true">
          <i :class="poll.myVote === option.id ? 'bi bi-check-circle-fill' : 'bi bi-circle'"></i>
        </span>
        <span class="option-label">{{ option.text }}</span>
        <span class="option-pct">{{ option.pct }}%</span>
      </button>
    </div>

    <div class="poll-foot">
      <span class="poll-participants">
        <i class="bi bi-people" aria-hidden="true"></i>
        {{ total }} 人参与
        <template v-if="!total"> · 还没有人投票</template>
      </span>
      <span v-if="pending" class="poll-hint">提交中…</span>
      <span v-else-if="poll.myVote" class="poll-hint poll-hint--mine">
        <i class="bi bi-check-circle" aria-hidden="true"></i>
        你已投「{{ myVoteText || '该选项' }}」
      </span>
      <span v-else-if="!poll.ended" class="poll-hint">每台设备限投一次</span>
    </div>
  </article>
</template>

<script setup>
import { computed } from 'vue'
import dayjs from 'dayjs'
import relativeTime from 'dayjs/plugin/relativeTime'
import 'dayjs/locale/zh-cn'

dayjs.extend(relativeTime)
dayjs.locale('zh-cn')

const props = defineProps({
  poll: { type: Object, required: true },
  // 当前这张卡片正在提交（父组件显示“提交中…”）
  pending: { type: Boolean, default: false },
  // 父组件正在提交投票时禁用按钮，避免并发点击/连点
  disabled: { type: Boolean, default: false }
})

const formattedTime = computed(() => {
  const raw = props.poll.createdAt
  if (!raw) return '刚刚'
  const parsed = dayjs(String(raw).replace(' ', 'T'))
  if (!parsed.isValid()) return String(raw)
  return dayjs().diff(parsed, 'month') > 2 ? parsed.format('YYYY-MM-DD') : parsed.fromNow()
})

// 只向父组件抛事件，是否调接口由父组件决定（子组件不直接请求）
const emit = defineEmits(['vote'])

/** 兼容旧结构：万一拿到的是 approve/oppose，也按两项渲染 */
const rawOptions = computed(() => {
  const options = Array.isArray(props.poll.options) && props.poll.options.length >= 2
    ? props.poll.options
    : [
        { id: 'approve', text: '赞成', count: props.poll.approve },
        { id: 'oppose', text: '反对', count: props.poll.oppose }
      ]
  return options.map((option, index) => ({
    id: String(option.id || `opt${index + 1}`),
    text: String(option.text || `选项 ${index + 1}`),
    count: Math.max(0, Number(option.count) || 0)
  }))
})

const totalCount = computed(() => rawOptions.value.reduce((sum, option) => sum + option.count, 0))
const total = computed(() => {
  const backendTotal = Number(props.poll.total)
  return Number.isFinite(backendTotal) ? backendTotal : totalCount.value
})

const optionList = computed(() => rawOptions.value.map((option) => ({
  ...option,
  pct: totalCount.value > 0 ? Math.round((option.count / totalCount.value) * 100) : 0,
  // 没票时所有进度条都是 0 宽度（视觉上不误导）
  width: totalCount.value > 0 ? Math.round((option.count / totalCount.value) * 100) : 0
})))

const myVoteText = computed(() => {
  const mine = optionList.value.find((option) => option.id === props.poll.myVote)
  return mine ? mine.text : ''
})

// 已投过（myVote）或已结束，按钮禁用并高亮我投的那一项
const locked = computed(() => !!props.poll.myVote || !!props.poll.ended)
const voteDisabled = computed(() => locked.value || props.disabled || props.pending)

const choose = (choice) => {
  if (voteDisabled.value) return
  emit('vote', props.poll.id, choice)
}
</script>

<style scoped>
.poll-card {
  display: block;
  padding: 18px 18px 14px;
  overflow: hidden;
}

.poll-card:hover {
  border-color: var(--ui-line-strong);
}

/* 顶部 */
.poll-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}

.poll-avatar {
  width: 34px;
  height: 34px;
  color: var(--ui-brand-text);
  background: var(--ui-brand-soft);
  border-color: transparent;
  font-size: 15px;
}

.poll-meta {
  display: flex;
  flex-direction: column;
  line-height: 1.35;
  min-width: 0;
}

.poll-author {
  font-size: 14px;
  font-weight: 650;
  color: var(--ui-ink);
}

.poll-time {
  font-size: 12px;
  color: var(--ui-ink-3);
}

.poll-head .ui-badge {
  margin-left: auto;
  flex-shrink: 0;
}

.poll-title {
  margin: 0 0 12px;
  font-size: 15.5px;
  font-weight: 650;
  line-height: 1.55;
  color: var(--ui-ink);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

/* 选项 */
.poll-options {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.poll-option {
  position: relative;
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  min-height: 44px;
  padding: 10px 12px;
  border: 1px solid var(--ui-line-strong);
  border-radius: 12px;
  background: transparent;
  color: var(--ui-ink-2);
  font-size: 14px;
  text-align: left;
  overflow: hidden;
  transition: border-color var(--ui-transition), background-color var(--ui-transition),
    color var(--ui-transition);
}

.poll-option:not(:disabled):hover {
  border-color: var(--ui-brand);
  background: var(--ui-brand-soft);
  color: var(--ui-ink);
}

.poll-option.is-chosen {
  border-color: var(--ui-brand);
  color: var(--ui-ink);
}

.poll-option.is-disabled {
  cursor: default;
}

.option-fill {
  position: absolute;
  inset: 0 auto 0 0;
  z-index: 0;
  background: var(--ui-brand-soft-2);
  border-right: 1px solid var(--ui-brand-soft-2);
  transition: width 420ms var(--ui-ease);
  pointer-events: none;
}

.poll-option.is-chosen .option-fill {
  border-right-color: var(--ui-brand);
}

.option-radio,
.option-label,
.option-pct {
  position: relative;
  z-index: 1;
}

.option-radio {
  display: inline-flex;
  flex-shrink: 0;
  font-size: 15px;
  color: var(--ui-ink-3);
}

.poll-option.is-chosen .option-radio {
  color: var(--ui-brand-text);
}

.option-label {
  flex: 1;
  min-width: 0;
  font-weight: 550;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.option-pct {
  flex-shrink: 0;
  margin-left: auto;
  font-size: 13px;
  font-variant-numeric: tabular-nums;
  color: var(--ui-ink-2);
}

.poll-option.is-chosen .option-pct {
  color: var(--ui-brand-text);
  font-weight: 650;
}

/* 底部 */
.poll-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 12px;
  font-size: 12.5px;
  color: var(--ui-ink-3);
  flex-wrap: wrap;
}

.poll-participants {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.poll-hint--mine {
  color: var(--ui-brand-text);
}

@media (max-width: 480px) {
  .poll-card {
    padding: 16px 14px 12px;
  }

  .poll-title {
    font-size: 15px;
  }

  .poll-option {
    padding: 9px 11px;
  }

  .poll-foot {
    gap: 6px;
  }
}
</style>

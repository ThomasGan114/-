/**
 * 投票数据层（对接后端 /api/polls）
 *
 * 数据存在服务器上（backend/polls.json），所有访客看到同一份投票与票数。
 * 投票选项可由发起者自定义，数量 2–5 个；旧版只有赞成/反对的投票会自动兼容。
 * 防重复：去重依据是后端签发的签名 HttpOnly cookie（前端传的 voter_id 仅为兼容）。
 *
 * 接口：
 *   GET  /api/polls                    列表（含该设备投过什么）
 *   POST /api/polls                    发起投票 body: { title, options: string[], creator_id }
 *   POST /api/polls/{id}/vote          投票     body: { choice: 选项id, voter_id }
 */
import api from './api'

const VOTER_KEY = 'voter_id'

/** 投票标题长度上限（纯文本，与后端保持一致） */
export const TITLE_MAX_LENGTH = 200

/** 选项数量与单个选项长度限制（与后端保持一致） */
export const OPTION_MIN_COUNT = 2
export const OPTION_MAX_COUNT = 5
export const OPTION_MAX_LENGTH = 30

const DEFAULT_OPTION_TEXTS = ['赞成', '反对']

/** 内存兜底：localStorage 不可用（隐私模式/被禁用）时，至少保证本次会话内 id 稳定 */
let memoryVoterId = ''

const randomId = () => ((window.crypto && window.crypto.randomUUID)
  ? window.crypto.randomUUID()
  : `id-${Date.now()}-${Math.random().toString(16).slice(2)}`)

const readStoredVoterId = () => {
  try {
    return window.localStorage.getItem(VOTER_KEY) || ''
  } catch (error) {
    // 隐私模式 / 存储被禁用：读不到不影响本次会话使用内存 id
    return ''
  }
}

const storeVoterId = (id) => {
  try {
    window.localStorage.setItem(VOTER_KEY, id)
  } catch (error) {
    // 写失败（配额/隐私模式）时忽略，内存 id 仍然有效
  }
}

/** 设备级匿名身份：后端据此判断「这台设备是否已投过」（仅兼容旧接口） */
export const getVoterId = () => {
  if (memoryVoterId) return memoryVoterId

  const stored = readStoredVoterId()
  if (stored) {
    memoryVoterId = stored
    return memoryVoterId
  }

  memoryVoterId = randomId()
  storeVoterId(memoryVoterId)
  return memoryVoterId
}

/** 统一整理后端返回的投票对象（新结构 options；旧结构 approve/oppose 自动兼容） */
const normalize = (poll) => {
  const rawOptions = Array.isArray(poll.options) ? poll.options : null
  let options
  if (rawOptions && rawOptions.length >= OPTION_MIN_COUNT) {
    options = rawOptions.map((option, index) => ({
      id: String(option.id || `opt${index + 1}`),
      text: String(option.text || ''),
      count: Math.max(0, Number(option.count) || 0)
    }))
  } else {
    // 旧版后端 / 旧数据：只有赞成、反对两个选项
    options = [
      { id: 'approve', text: '赞成', count: Math.max(0, Number(poll.approve) || 0) },
      { id: 'oppose', text: '反对', count: Math.max(0, Number(poll.oppose) || 0) }
    ]
  }

  const computedTotal = options.reduce((sum, option) => sum + option.count, 0)
  const total = Number.isFinite(Number(poll.total)) ? Number(poll.total) : computedTotal

  return {
    id: poll.id,
    title: poll.title,
    options,
    total,
    createdAt: poll.createdAt || '',
    ended: !!poll.ended,
    myVote: poll.myVote || null
  }
}

const pickPoll = (data) => {
  if (!data || !data.success || !data.poll) {
    throw new Error((data && data.error) || '操作失败，请稍后重试')
  }
  return normalize(data.poll)
}

/** 拉取投票列表 */
export async function fetchPolls() {
  const res = await api.getPolls(getVoterId())
  const data = res.data || {}
  if (data.success === false) {
    throw new Error(data.error || '加载投票失败，请稍后重试')
  }
  const list = Array.isArray(data.polls) ? data.polls : []
  return list.map(normalize)
}

/** 校验选项文本，返回整理后的数组（抛出中文错误） */
const validateOptions = (options) => {
  if (!Array.isArray(options)) {
    throw new Error('选项格式不正确')
  }
  const texts = options.map((option) => String(option ?? '').trim())
  if (texts.some((text) => !text)) {
    throw new Error('选项内容不能为空')
  }
  if (texts.length < OPTION_MIN_COUNT) {
    throw new Error(`至少需要 ${OPTION_MIN_COUNT} 个选项`)
  }
  if (texts.length > OPTION_MAX_COUNT) {
    throw new Error(`最多支持 ${OPTION_MAX_COUNT} 个选项`)
  }
  if (texts.some((text) => text.length > OPTION_MAX_LENGTH)) {
    throw new Error(`单个选项不能超过 ${OPTION_MAX_LENGTH} 字`)
  }
  if (new Set(texts).size !== texts.length) {
    throw new Error('选项内容不能重复')
  }
  return texts
}

/** 发起投票：标题 + 2–5 个自定义选项 */
export async function createPoll(title, options = DEFAULT_OPTION_TEXTS) {
  const text = (title || '').trim()
  if (!text) {
    throw new Error('请输入投票内容')
  }
  if (text.length > TITLE_MAX_LENGTH) {
    throw new Error(`投票内容不能超过 ${TITLE_MAX_LENGTH} 字`)
  }
  const optionTexts = validateOptions(options)
  const res = await api.createPoll({
    title: text,
    options: optionTexts,
    creator_id: getVoterId()
  })
  return pickPoll(res.data)
}

/** 提交一票，成功返回更新后的投票对象 */
export async function submitVote(pollId, choice) {
  const optionId = String(choice || '').trim()
  if (!optionId || optionId.length > 64) {
    throw new Error('无效的投票选项')
  }
  const res = await api.submitVote(pollId, { choice: optionId, voter_id: getVoterId() })
  return pickPoll(res.data)
}

/**
 * 文件类型判断的唯一来源
 *
 * 以前 FilePreviewModal / MessageCard / MessageCardMini 各自维护一份扩展名数组，
 * 而且和后端白名单对不上（比如卡片认 .m4v、预览认 .avif、后端却直接拒收），
 * 导致"能选却不能传""能传却不能播"。这里统一，并与后端
 * backend/config.py:ALLOWED_EXTENSIONS + tools.is_image_file/is_video_file 对齐。
 */

export const IMAGE_EXTENSIONS = new Set([
  'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'avif', 'svg', 'ico'
])

export const VIDEO_EXTENSIONS = new Set([
  'mp4', 'webm', 'mov', 'avi', 'mkv', 'flv', 'm4v', '3gp', 'wmv'
])

export const AUDIO_EXTENSIONS = new Set([
  'mp3', 'wav', 'm4a', 'aac', 'flac', 'ogg', 'mid', 'midi'
])

/** 真正允许上传的扩展名（与后端 ALLOWED_EXTENSIONS 保持一致） */
export const UPLOADABLE_EXTENSIONS = new Set([
  'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'avif',
  'mp3', 'wav', 'm4a', 'aac', 'flac', 'ogg', 'mid',
  'mp4', 'webm', 'mov', 'avi', 'mkv', 'flv', 'm4v', '3gp',
  'txt', 'pdf', 'apk'
])

/** <input type="file"> 的 accept，与后端白名单一致，避免用户选了必被拒的类型 */
export const FILE_ACCEPT_ATTRIBUTE = [
  'image/png', 'image/jpeg', 'image/gif', 'image/webp', 'image/bmp', 'image/avif',
  'audio/mpeg', 'audio/wav', 'audio/x-m4a', 'audio/aac', 'audio/flac', 'audio/ogg', 'audio/midi',
  'video/mp4', 'video/webm', 'video/quicktime', 'video/x-msvideo',
  'video/x-matroska', 'video/x-flv', 'video/3gpp',
  '.pdf', '.txt', '.apk'
].join(',')

export function getExtension(name) {
  const text = String(name || '')
  const index = text.lastIndexOf('.')
  return index === -1 ? '' : text.slice(index + 1).toLowerCase()
}

/** 返回 'image' | 'video' | 'audio' | 'file' */
export function fileKind(name) {
  const extension = getExtension(name)
  if (IMAGE_EXTENSIONS.has(extension)) return 'image'
  if (VIDEO_EXTENSIONS.has(extension)) return 'video'
  if (AUDIO_EXTENSIONS.has(extension)) return 'audio'
  return 'file'
}

export const isImageFile = (name) => fileKind(name) === 'image'
export const isVideoFile = (name) => fileKind(name) === 'video'
export const isAudioFile = (name) => fileKind(name) === 'audio'
export const isUploadable = (name) => UPLOADABLE_EXTENSIONS.has(getExtension(name))

/**
 * 从存储文件名里取出展示用的原始文件名。
 * 上传时后端存成 `<uuid>_<原名>`（uuid 是 36 位带连字符的标准 UUID），
 * 所以只剥掉第一段 uuid；原文件名本身带下划线（IMG_2024.jpg）不会被截断。
 */
export function displayFileName(storedName) {
  const text = String(storedName || '')
  const matched = text.match(/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}_(.+)$/i)
  if (matched) return matched[1]
  // 兼容旧命名：id<消息号>_<uuid>_<时间戳>.<ext>
  const legacy = text.match(/^id\d+_[0-9a-f-]+_[\d.]+(\.[^.]+)$/i)
  if (legacy) return text
  const underscore = text.indexOf('_')
  return underscore === -1 ? text : text.slice(underscore + 1)
}

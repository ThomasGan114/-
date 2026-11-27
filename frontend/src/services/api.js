import axios from 'axios'

// API 基址：
//   1) 只要 .env 里**显式**写了 VITE_API_BASE_URL（哪怕值是空串），就用它。
//      空串表示「同源」——请求打到当前域名，由部署层（Netlify / nginx）反向代理到后端，
//      浏览器看到的是同源请求，天然没有跨域问题（这也是 Netlify 上线的期望行为）。
//   2) 完全没配置时（undefined），生产构建才回退到旧的线上后端，保持对既有部署的兼容。
//
// 注意：不能用 `import.meta.env.VITE_API_BASE_URL || 兜底`——那样空串会被当成「没配」，
// 生产包就会硬编码 api-eo.long-gao.com，导致浏览器绕过反向代理、直接跨域被拒。
const ENV_BASE_URL = import.meta.env.VITE_API_BASE_URL
const API_BASE_URL = (ENV_BASE_URL === undefined || ENV_BASE_URL === null)
  ? (process.env.NODE_ENV === 'production' ? 'https://api-eo.long-gao.com/' : '')
  : ENV_BASE_URL

const api = axios.create({
  // baseURL 为空（生产同源）时用 '/'：
  // 否则像 'api/admin/xxx' 这种相对路径会被按当前路由解析成 /admin/api/admin/xxx
  baseURL: API_BASE_URL || '/',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json'
  },
  withCredentials: true
})

// 请求拦截器
api.interceptors.request.use(
  (config) => {
    config.withCredentials = true;
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// 构造带响应上下文的 Error：页面里 `error.response?.data?.error` / `error.status`
// 原本永远拿不到后端文案，现在统一挂到 error 上
function buildApiError(message, axiosError) {
  const response = axiosError?.response
  const err = new Error(message)
  err.status = response?.status
  err.data = response?.data
  err.response = response
  return err
}

// 响应拦截器
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (!error.response) {
      if (error.request) {
        // 请求已发出但没有收到响应
        console.error('网络错误:', error.message)
        return Promise.reject(buildApiError('网络连接失败,请检查网络设置', error))
      }
      // 请求配置出错
      console.error('请求配置错误:', error.message)
      return Promise.reject(buildApiError('请求配置错误', error))
    }

    const { status, data } = error.response
    const requestUrl = String(error.config?.url || '')
    const backendMessage = data?.error || data?.message

    // 401：管理员会话失效 → 清掉历史遗留凭据并回登录页（带上回跳地址）
    if (status === 401 && requestUrl.includes('/admin/')) {
      try {
        localStorage.removeItem('admin_user')
        localStorage.removeItem('admin_password')
      } catch (e) {
        /* 隐私模式/禁用存储时忽略 */
      }
      if (window.location.pathname !== '/admin/login') {
        const redirect = encodeURIComponent(window.location.pathname + window.location.search)
        window.location.replace(`/admin/login?redirect=${redirect}`)
      }
      return Promise.reject(buildApiError('登录已过期，请重新登录', error))
    }

    // 处理服务器错误
    if (status >= 500) {
      console.error('服务器错误:', data)
      return Promise.reject(buildApiError(backendMessage || '服务器错误,请稍后重试', error))
    }

    // 403：统一给「无权限」文案，后端有细节时附在后面
    if (status === 403) {
      console.error('API Error:', data)
      return Promise.reject(buildApiError(backendMessage ? `无权限访问：${backendMessage}` : '无权限访问', error))
    }

    // 处理其他错误
    console.error('API Error:', data)
    return Promise.reject(buildApiError(backendMessage || '请求失败', error))
  }
)

export default {
  // 消息相关
  getMessages(params) {
    return api.get('/api/get_messages', { params })
  },
  getHotMessages() {
    return api.post('/api/get_hot_messages')
  },
  getMessageDetail(id) {
    return api.post(`/api/get_message_details/${id}`)
  },
  getMessagePartitions(id) {
    return api.post(`/api/get_message_partitions/${id}`)
  },
  submitMessage(data, config = {}) {
    const formData = new FormData()
    if (data.text) formData.append('text', data.text)
    if (data.tags) formData.append('tags', data.tags)
    if (data.filenames && data.filenames.length > 0) {
      data.filenames.forEach((filename, index) => {
        formData.append(`filenames`, filename)
      })
    }
    return api.post('/api/wall/submit', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000,
      ...config
    })
  },
  likeMessage(id) {
    return api.post(`/api/wall/like/${id}`)
  },
  dislikeMessage(id) {
    return api.post(`/api/wall/dislike/${id}`)
  },
  commentMessage(id, data, config = {}) {
    const formData = new FormData()
    formData.append('text', data.text)
    if (data.refer) formData.append('refer', data.refer)
    if (data.refer_id) formData.append('refer_id', data.refer_id)
    if (data.files && data.files.length > 0) {
      data.files.forEach(file => {
        formData.append('file', file)
      })
    }
    return api.post(`/api/wall/comment/${id}`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000,
      ...config
    })
  },

  // 文件上传
  // 大文件分片/直传耗时远高于普通请求，单独放宽超时（默认 120s），也允许调用方覆盖
  chunkedUpload(formData, config = {}) {
    return api.post('/api/chunked_upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000,
      ...config
    })
  },
  mergeChunks(data) {
    return api.post('/api/merge_chunks', data)
  },
  directUpload(formData, config = {}) {
    return api.post('/api/direct_upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000,
      ...config
    })
  },

  // 标签和分区
  getTags() {
    return api.post('/api/get_tags')
  },
  getPartitionMessages(partition) {
    return api.post('/api/get_partition_messages', { partition })
  },

  // 通知
  getNotice() {
    return api.post('/api/notice')
  },

  // 投票（后端实现见 backend/routes/polls.py）
  getPolls(voterId) {
    return api.get('/api/polls', { params: voterId ? { voter_id: voterId } : {} })
  },
  createPoll(data) {
    return api.post('/api/polls', data)
  },
  submitVote(pollId, data) {
    return api.post(`/api/polls/${pollId}/vote`, data)
  },

  // 管理员
  adminLogin(data) {
    const formData = new FormData()
    formData.append('username', data.username)
    formData.append('password', data.password)
    return api.post('/api/admin/login', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  },
  adminLogout() {
    return api.get('/api/admin/logout')
  },
  adminVerify() {
    return api.get('/api/admin/verify')
  },

  // 留言管理
  adminGetMessages(params = {}) {
    // 注意：路径不能带末尾斜杠。后端对 /messages/ 会 307 跳到绝对地址
    // http://193.112.17.150:5412/...，而后台是 HTTPS 页面，浏览器会按混合内容拦截。
    return api.get('/api/admin/api/messages', { params })
  },
  adminGetMessage(messageId) {
    return api.get(`/api/admin/api/get_message/${messageId}`)
  },
  adminDeleteMessage(messageId) {
    return api.post(`/api/admin/delete_message/${messageId}`)
  },
  adminApproveMessage(messageId) {
    return api.post(`/api/admin/approve_message/${messageId}`)
  },
  adminGetApprovedIds() {
    return api.get(`/api/admin/api/approved_ids`)
  },
  adminGetStats() {
    return api.get('/api/admin/api/stats')
  },

  // 公告管理
  adminPostNotice(text) {
    const formData = new FormData()
    formData.append('text', text)
    return api.post('/api/admin/notice', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  },

  // 日志管理
  adminGetLog(search = '') {
    return api.get('/api/admin/log', { params: { search } })
  },
  adminGetAdminLog(search = '') {
    return api.get('/api/admin/admin_log', { params: { search } })
  },

  // 投票管理（管理员）
  adminGetPolls() {
    return api.get('/api/polls/admin/list')
  },
  adminSetPollEnded(pollId, ended = true) {
    return api.post(`/api/polls/admin/${pollId}/end`, { ended })
  },
  adminDeletePoll(pollId) {
    return api.post(`/api/polls/admin/${pollId}/delete`)
  },

}
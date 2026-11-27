/**
 * 统一提示入口
 *
 * 项目里既有 provide('Alert') 注入的 AlertMessage，又散落着原生 alert()，
 * 后者会阻塞页面、移动端还很丑，而且各页面的失败提示风格不一致。
 * 这里把 AlertMessage 暴露成可直接 import 的 toast，页面统一用它。
 *
 * 用法：
 *   import { toast } from '../utils/toast'
 *   toast.error('发布失败: ' + message)
 */
let alertApi = null

/** App.vue 在 setup 里注册可用的 Alert 实现 */
export function registerAlertApi(api) {
  alertApi = api
}

function invoke(method, args) {
  if (alertApi && typeof alertApi[method] === 'function') {
    return alertApi[method](...args)
  }
  // 极端情况下（组件尚未挂载）退化为控制台输出，至少不丢信息、也不阻塞页面
  console.warn(`[toast] ${method}:`, ...args)
}

export const toast = {
  success(message, title = '成功', duration = 3000) {
    invoke('showTopRightAlert', [message, 'success', title, duration])
  },
  error(message, title = '错误', duration = 4000) {
    invoke('showTopRightAlert', [message, 'error', title, duration])
  },
  warning(message, title = '提示', duration = 3500) {
    invoke('showTopRightAlert', [message, 'warning', title, duration])
  },
  info(message, title = '提示', duration = 3000) {
    invoke('showTopRightAlert', [message, 'info', title, duration])
  },
  center(message, type = 'info', title = '', duration = 2500) {
    invoke('showCenterAlert', [message, type, title, duration])
  }
}

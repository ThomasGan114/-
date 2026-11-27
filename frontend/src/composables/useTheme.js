/**
 * 主题管理：跟随系统 / 浅色 / 深色，手动选择后记住
 *
 * 首屏防闪烁由 index.html 里的内联脚本完成（在任何 CSS/JS 之前设置 data-theme），
 * 这里负责运行时切换、持久化和监听系统主题变化。
 */
import { computed, ref } from 'vue'

export const THEME_STORAGE_KEY = 'theme-preference'
export const THEME_OPTIONS = [
  { value: 'system', label: '跟随系统', icon: 'bi bi-circle-half' },
  { value: 'light', label: '浅色', icon: 'bi bi-sun' },
  { value: 'dark', label: '深色', icon: 'bi bi-moon-stars' }
]

const systemPrefersDark = () => {
  try {
    return window.matchMedia('(prefers-color-scheme: dark)').matches
  } catch (error) {
    return false
  }
}

const readPreference = () => {
  try {
    const stored = localStorage.getItem(THEME_STORAGE_KEY)
    if (stored === 'light' || stored === 'dark' || stored === 'system') return stored
  } catch (error) {
    /* 隐私模式读取失败时按系统处理 */
  }
  return 'system'
}

const preference = ref(readPreference())
const systemDark = ref(systemPrefersDark())

const effectiveTheme = computed(() => {
  if (preference.value === 'system') return systemDark.value ? 'dark' : 'light'
  return preference.value
})

const isDark = computed(() => effectiveTheme.value === 'dark')

export function applyThemeToDocument(theme) {
  if (typeof document === 'undefined') return
  document.documentElement.setAttribute('data-theme', theme)
  const meta = document.querySelector('meta[name="theme-color"]')
  if (meta) {
    meta.setAttribute('content', theme === 'dark' ? '#111214' : '#f6f5f1')
  }
}

export function setThemePreference(value) {
  if (!['system', 'light', 'dark'].includes(value)) return
  preference.value = value
  try {
    localStorage.setItem(THEME_STORAGE_KEY, value)
  } catch (error) {
    /* 存不下也继续用，只是下次不记住 */
  }
  applyThemeToDocument(effectiveTheme.value)
}

export function toggleTheme() {
  // 手动切换即视为明确的偏好，不再跟随系统
  setThemePreference(isDark.value ? 'light' : 'dark')
}

let mediaQueryBound = false

/** 绑定系统主题变化监听（只创建一次） */
export function initTheme() {
  applyThemeToDocument(effectiveTheme.value)
  if (mediaQueryBound) return
  mediaQueryBound = true
  try {
    const media = window.matchMedia('(prefers-color-scheme: dark)')
    const handleChange = (event) => {
      systemDark.value = event.matches
      if (preference.value === 'system') applyThemeToDocument(effectiveTheme.value)
    }
    if (media.addEventListener) {
      media.addEventListener('change', handleChange)
    } else if (media.addListener) {
      media.addListener(handleChange)
    }
  } catch (error) {
    /* 老浏览器没有 matchMedia 时忽略 */
  }
}

export function useTheme() {
  return {
    preference,
    effectiveTheme,
    isDark,
    setPreference: setThemePreference,
    toggle: toggleTheme,
    options: THEME_OPTIONS
  }
}

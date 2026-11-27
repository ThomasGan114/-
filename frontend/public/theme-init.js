/* 主题初始化：必须在样式/应用脚本之前执行，避免刷新时先白后黑闪一下。
   独立成文件是为了让 CSP 可以只允许 'self' 脚本（不再使用内联 script）。 */
(function () {
  try {
    var stored = localStorage.getItem('theme-preference')
    var mode = stored === 'light' || stored === 'dark' || stored === 'system' ? stored : 'system'
    var dark = mode === 'dark' || (mode === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light')
    var meta = document.querySelector('meta[name="theme-color"]')
    if (meta) meta.setAttribute('content', dark ? '#111214' : '#f6f5f1')
  } catch (error) {
    document.documentElement.setAttribute('data-theme', 'light')
  }
})()

<template>
  <div id="app">
    <AppShell />
    <AlertMessage ref="alertRef" />
  </div>
</template>

<script setup>
import AppShell from '@/components/AppShell.vue'
import AlertMessage from '@/components/AlertMessage.vue'

import { provide, ref, nextTick } from 'vue'
import { registerAlertApi } from '@/utils/toast'

const alertRef = ref(null)

// provide 给页面组件用的 API 与 toast 模块共用同一份实现
const callAlert = async (method, args) => {
  if (!alertRef.value) {
    await nextTick()
  }
  const target = alertRef.value
  if (target && typeof target[method] === 'function') {
    target[method](...args)
  }
}

const alertApi = {
  showCenterAlert: (msg, type, title, duration) => callAlert('showCenterAlert', [msg, type, title, duration]),
  showTopRightAlert: (msg, type, title, duration) => callAlert('showTopRightAlert', [msg, type, title, duration]),
  showBottomRightAlert: (msg, type, title, duration) => callAlert('showBottomRightAlert', [msg, type, title, duration]),
  showBelowAlert: (id, msg, type, title, duration) => callAlert('showBelowAlert', [id, msg, type, title, duration])
}

provide('Alert', alertApi)
// 让 utils/toast 里的 toast.success/error/... 走同一个 AlertMessage 实例
registerAlertApi(alertApi)
</script>

<style>
#app {
  min-height: 100vh;
  min-height: 100dvh;
}
</style>

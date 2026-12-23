<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps<{ active: boolean; ready: boolean }>()
// Only enabled by watch_session.py's opt-in loopback preview. All readings
// still go through the browser's Web Bluetooth permission and GATT APIs.
const enabled = location.hostname === '127.0.0.1' && !!document.querySelector('meta[name="vp-join"]')
const labels = {
  online: '中继在线',
  offline: '中继未连接',
  busy: '中继处理中',
  opening: '正在释放连接',
  choose: '等待选表',
  joining: '中继正在重连',
}
type State = keyof typeof labels
const state = ref<State>('offline')
const pending = ref(false)
const error = ref('')
let disposed = false
let timer: ReturnType<typeof setTimeout>
let deadline = 0
const help = computed(() => {
  if (error.value) return error.value
  if (state.value === 'choose') return '请在 60 秒内选择并连接手表。连接后中继会自动加入，超时会自动恢复。'
  if (pending.value || state.value === 'opening') return '正在准备广播，请暂缓聊天和录音。'
  if (state.value === 'joining') return '正在恢复对话和转写，请保留页面。'
  if (state.value === 'busy') return '请等待当前对话、语音或初始化结束。'
  if (state.value !== 'online') return '请检查电脑端中继和手表连接。'
  if (props.ready) return '共享连接已就绪。可在手表上使用聊天和语音。'
  return '选不到手表或连接超时时，可临时开启广播。聊天和转写会短暂停用，选好后自动恢复。'
})

async function action(name: 'join' | 'resume') {
  const response = await fetch('/_watch/' + name, {
    method: 'POST', headers: { 'X-VelaPet-Join': '1' }, keepalive: true,
  })
  if (!response.ok) throw new Error()
}

async function start() {
  if (props.active || pending.value || state.value !== 'online') return
  error.value = ''
  pending.value = true
  deadline = Date.now() + 7000
  try {
    await action('join')
  } catch {
    pending.value = false
    error.value = '暂时无法开启广播，请等待中继空闲后再试。'
  }
}

function resume() {
  pending.value = false
  action('resume').catch(() => { error.value = '恢复请求未送达，中继会在选表超时后重试。' })
}

async function update() {
  try {
    const response = await fetch('/_watch/state', { cache: 'no-store', signal: AbortSignal.timeout(2500) })
    const result = await response.text()
    if (!response.ok || !Object.hasOwn(labels, result)) throw new Error()
    if (disposed) return
    state.value = result as State
    if (state.value === 'choose') {
      pending.value = false
      if (props.ready) resume()
    } else if (pending.value && Date.now() > deadline) {
      pending.value = false
      error.value = '未能进入选表状态，请在手表空闲时重试。'
    } else if (props.ready && state.value === 'online') error.value = ''
  } catch {
    state.value = 'offline'
  }
  if (!disposed) timer = setTimeout(update, pending.value || state.value === 'choose' ? 500 : 2000)
}

watch(() => props.ready, ready => { if (ready && state.value === 'choose') resume() })
function leave() {
  if (pending.value || state.value === 'choose') resume()
}
onMounted(() => {
  if (!enabled) return
  window.addEventListener('pagehide', leave)
  update()
})
onBeforeUnmount(() => {
  disposed = true
  clearTimeout(timer)
  window.removeEventListener('pagehide', leave)
  leave()
})
</script>

<template>
  <section v-if="enabled" class="join">
    <span role="status"><b>{{ labels[state] }}</b> {{ help }}</span>
    <button v-if="!active && state === 'online' && !pending" class="secondary-btn" @click="start">临时开启广播</button>
    <button v-if="!active && state === 'choose'" class="secondary-btn" @click="resume">立即恢复中继</button>
  </section>
</template>

<style scoped>
.join { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px;
  padding: 12px 16px; border-radius: 12px; color: #485371; background: #ebefff; line-height: 1.65; }
b { color: #3447a4; margin-right: 8px; }
</style>

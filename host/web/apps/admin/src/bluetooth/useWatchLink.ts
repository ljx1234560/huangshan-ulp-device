import { computed, ref } from 'vue'
import type { LivePoint } from './liveFrame'
import {
  chooseWatch, GrantError, parseValue, simulatedWatch,
  type Bluetooth, type Watch, type WatchInfo,
} from './watchGatt'

type Stage = 'idle' | 'choosing' | 'opening' | 'ready' | 'closed'
export type Source = 'ble' | 'demo'
export interface Sample {
  time: string
  latency: number
  result?: ReturnType<typeof parseValue>
}
export const limit = 60
export const batchSize = 10

async function bounded<T>(operation: Promise<T>, ms: number) {
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    return await Promise.race([operation, new Promise<never>((_, reject) => {
      timer = setTimeout(() => reject(new DOMException('timeout', 'TimeoutError')), ms)
    })])
  } finally {
    clearTimeout(timer)
  }
}

function describe(error: unknown, stage: Stage) {
  if (error instanceof GrantError) return error.message
  if (error instanceof RangeError) return '诊断数据长度错误，应为 4 字节。请核对手表固件。'
  const name = error instanceof Error ? error.name : ''
  if (name === 'NotFoundError') return stage === 'choosing'
    ? '未选择手表。若中继已连接，请尝试重连已授权的手表。首次选表需手表广播。'
    : '找不到 VelaPet 诊断服务或特征，请核对固件。'
  if (name === 'SecurityError' || name === 'NotAllowedError') return '请允许此网站使用蓝牙，并通过按钮重新选表。'
  if (name === 'TimeoutError') return '蓝牙操作超时，已停止。请靠近手表后重新连接。'
  return '蓝牙连接或读取失败。请检查电脑蓝牙、手表广播及中继占用情况。'
}

export function sampleCsv(source: Source, samples: Sample[]) {
  const rows = samples.map(({ time, latency, result }) =>
    [source, time, latency, result ? 'ok' : 'failed', result?.hex, result?.value].join(','))
  return ['source,time_utc,read_ms,result,bytes_hex,uint32_le', ...rows].join('\r\n')
}

export function useWatchLink(bluetooth: Bluetooth | undefined, secure: boolean) {
  const unavailable = !secure ? '请用 HTTPS 或本机 localhost 打开管理端。'
    : !bluetooth ? '此浏览器无法使用 Web Bluetooth。可换用桌面 Chrome 或 Edge，或先模拟演示。' : ''
  const stage = ref<Stage>('idle')
  const source = ref<Source>('ble')
  const info = ref<WatchInfo>({})
  const samples = ref<Sample[]>([])
  const points = ref<LivePoint[]>([])
  const streaming = ref(false)
  const hasLive = ref(false)
  const liveNotice = ref('')
  const canReuse = secure && !!bluetooth?.getDevices
  let timer: ReturnType<typeof setTimeout> | undefined
  let inFlight: Promise<void> | undefined
  const notice = ref('')
  const busy = ref(false)
  const batching = ref(false)
  const progress = ref(0)
  const active = computed(() => ['opening', 'ready', 'choosing'].includes(stage.value))
  let watch: Watch | undefined
  let generation = 0
  let wake: (() => void) | undefined
  let started: number | undefined

  function stop() {
    batching.value = false
    wake?.()
    wake = undefined
  }

  function disconnect(message = '') {
    generation++
    pauseLive()
    inFlight = undefined
    stop()
    busy.value = false
    started = undefined
    stage.value = 'closed'
    notice.value = message
    const previous = watch
    watch = undefined
    previous?.close()
  }

  function record(result?: Sample['result']) {
    if (started === undefined) return
    const latency = Math.round((performance.now() - started) * 10) / 10
    started = undefined
    samples.value = [...samples.value.slice(1 - limit), { time: new Date().toISOString(), latency, result }]
  }

  async function readOnce(id: number) {
    if (!watch || id !== generation) return
    started = performance.now()
    try {
      const view = await bounded(watch.read(), 5000)
      if (id === generation) record(parseValue(view))
    } catch (error) {
      if (id !== generation) return
      record()
      disconnect(describe(error, stage.value))
    }
  }

  function pauseLive() {
    streaming.value = false
    clearTimeout(timer)
  }

  function resumeLive() {
    if (stage.value !== 'ready' || !watch?.live || streaming.value) return
    const id = generation
    streaming.value = true
    liveNotice.value = ''
    function poll() {
      if (id !== generation || !streaming.value) return
      // Diagnostic batches and live reads share a GATT server. Never overlap.
      if (started === undefined && !inFlight && watch?.live) {
        inFlight = bounded(watch.live(), 5000).then(point => {
          if (id !== generation || !streaming.value) return
          const previous = points.value.at(-1)
          if (previous?.sequence === point.sequence) {
            if (point.time - previous.time >= 4000) liveNotice.value = '手表快照未更新，当前显示上次数据。'
            return
          }
          liveNotice.value = ''
          points.value = [...points.value.slice(1 - limit), point]
        }).catch(error => {
          if (id !== generation) return
          pauseLive()
          if (error instanceof RangeError) liveNotice.value = error.message + '，实时读取已暂停。'
          else disconnect(describe(error, stage.value))
        }).finally(() => {
          if (id === generation) inFlight = undefined
        })
      }
      timer = setTimeout(poll, 1000)
    }
    poll()
  }

  async function connect(next: Source, reuse = false) {
    if (active.value || (next === 'ble' && (unavailable || !bluetooth))) return
    const id = ++generation
    notice.value = ''
    stage.value = 'choosing'
    try {
      const chosen = next === 'demo' ? simulatedWatch() : await chooseWatch(bluetooth!, () => {
        if (id !== generation) return
        record()
        disconnect('手表连接已断开。已停止采样，可导出本次记录。')
      }, reuse)
      // A native picker may return after navigation. Do not open a stale selection.
      if (id !== generation) return
      source.value = next
      samples.value = []
      points.value = []
      hasLive.value = false
      liveNotice.value = ''
      info.value = {}
      progress.value = 0
      watch = chosen
      stage.value = 'opening'
      const details = await bounded(chosen.open(), 12000)
      if (id !== generation) return
      info.value = details
      await readOnce(id)
      if (id === generation) {
        stage.value = 'ready'
        hasLive.value = !!chosen.live
        if (chosen.live) resumeLive()
        else liveNotice.value = '仅支持诊断读取。请检查快照固件或系统蓝牙服务缓存。'
      }
    } catch (error) {
      if (id === generation) disconnect(describe(error, stage.value))
    }
  }

  async function sample(batch = false) {
    if (stage.value !== 'ready' || busy.value) return
    const id = generation
    busy.value = true
    batching.value = batch
    progress.value = 0
    try {
      do {
        if (inFlight) await inFlight
        if (id !== generation || (batch && !batching.value)) return
        await readOnce(id)
        if (id !== generation) return
        progress.value++
        if (!batching.value || progress.value >= batchSize) break
        await new Promise<void>(resolve => {
          const timer = setTimeout(resolve, 1000)
          wake = () => { clearTimeout(timer); resolve() }
        })
        if (id !== generation) return
        wake = undefined
      } while (batching.value)
    } finally {
      if (id === generation) {
        busy.value = false
        batching.value = false
      }
    }
  }

  return {
    points, streaming, hasLive, liveNotice, canReuse, pauseLive, resumeLive,
    unavailable, stage, source, info, samples, notice, busy, batching, progress, active,
    connect, disconnect, sample, stop,
  }
}

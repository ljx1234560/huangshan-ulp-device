<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from 'vue'
import type { EChartsOption } from 'echarts'
import AdminChart from '../components/AdminChart.vue'
import WatchOverview from '../components/WatchOverview.vue'
import WatchJoin from '../components/WatchJoin.vue'
import { watchName, type Bluetooth } from '../bluetooth/watchGatt'
import { batchSize, limit, sampleCsv, useWatchLink } from '../bluetooth/useWatchLink'

const {
  points, streaming, hasLive, liveNotice, canReuse, pauseLive, resumeLive,
  unavailable, stage, source, info, samples, notice, busy, batching, progress, active,
  connect, disconnect, sample, stop,
} = useWatchLink((navigator as Navigator & { bluetooth?: Bluetooth }).bluetooth, window.isSecureContext)

const demo = computed(() => source.value === 'demo')
const ready = computed(() => stage.value === 'ready')
const status = computed(() => ({
  idle: '未连接', choosing: '等待选表', opening: '正在验证', ready: demo.value ? '模拟运行中' : '已连接', closed: demo.value ? '模拟已结束' : '已断开',
})[stage.value])
const sourceName = computed(() => demo.value ? '模拟数据' : '本机蓝牙')
const transfer: Record<string, string> = { idle: '空闲', streaming: '传输中', waiting_ack: '等待确认', error: '异常' }
const rows = computed(() => samples.value.slice().reverse())
const successes = computed(() => samples.value.filter(row => row.result))
const average = computed(() => successes.value.length
  ? (successes.value.reduce((sum, item) => sum + item.latency, 0) / successes.value.length).toFixed(1) : '—')
const last = computed(() => successes.value.at(-1))
const clock = (time: string) => new Date(time).toTimeString().slice(0, 8)
const chart = computed<EChartsOption>(() => ({
  animation: false,
  tooltip: { trigger: 'axis', valueFormatter: value => value == null ? '读取失败' : value + ' ms' },
  grid: { top: 14, left: 42, right: 24, bottom: 28 },
  xAxis: {
    type: 'category', data: samples.value.map(item => clock(item.time)),
    axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: '#717a90', fontSize: 10 },
  },
  yAxis: {
    type: 'value', min: 0, splitNumber: 4, splitLine: { lineStyle: { color: '#edf0f6', type: 'dashed' } },
    axisLabel: { color: '#717a90', fontSize: 10 },
  },
  series: [{
    type: 'line', name: sourceName.value, data: samples.value.map(item => item.result ? item.latency : null),
    symbol: 'circle', symbolSize: 7, color: '#5869ef', lineStyle: { width: 2.5 },
    areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [
      { offset: 0, color: 'rgba(92,108,242,.32)' }, { offset: 1, color: 'rgba(92,108,242,.015)' },
    ] } },
  }],
}))

function download() {
  const csv = sampleCsv(source.value, samples.value)
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'velapet-' + source.value + '-' + Date.now() + '.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function release() { disconnect() }
onMounted(() => window.addEventListener('pagehide', release))
onBeforeUnmount(() => {
  window.removeEventListener('pagehide', release)
  release()
})
</script>

<template>
  <div class="admin-page lab">
    <section class="link-panel" :class="{ demo, ready }">
      <div class="identity">
        <svg class="watch" viewBox="0 0 76 88" fill="none" aria-hidden="true">
          <path d="M22 20 25 6Q26 3 30 3H46Q50 3 51 6L54 20M22 68 25 82Q26 85 30 85H46Q50 85 51 82L54 68" fill="#929cfe"/>
          <rect x="10" y="15" width="56" height="58" rx="17" stroke="#c5ceff" stroke-width="3" fill="#202b54"/>
          <path d="M67 34v10" stroke="#c5ceff" stroke-width="4" stroke-linecap="round"/>
          <path d="m27 34 22 20-11 9V25l11 9-22 20" stroke="currentColor" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>
        </svg>
        <div>
          <div class="name"><h2>{{ demo ? '模拟手表' : watchName }}</h2><span role="status">{{ status }}</span></div>
          <p v-if="demo">模拟数据仅供演示，不使用电脑蓝牙。</p>
          <p v-else-if="ready">本页只读取手表数据，AI 消息和转写仍由电脑中继处理。</p>
          <p v-else>首次连接请在广播期间选表。{{ canReuse ? '中继运行时可先尝试重连已授权手表。' : '此浏览器需要通过选表窗口连接。' }}</p>
        </div>
      </div>
      <div class="actions" v-if="!active">
        <button class="ghost" @click="connect('demo')">模拟演示</button>
        <button v-if="canReuse" class="ghost" @click="connect('ble', true)">重连已授权手表</button>
        <button class="light" :disabled="!!unavailable" @click="connect('ble')">选择并连接手表</button>
      </div>
      <button v-else class="ghost" :disabled="stage === 'choosing'" @click="release">
        {{ stage === 'choosing' ? '请在选表窗口操作' : demo ? '结束模拟' : '断开连接' }}
      </button>
    </section>

    <WatchJoin v-if="!unavailable" :active="active" :ready="ready && !demo"/>
    <el-alert v-if="unavailable && !active" :title="unavailable" type="warning" show-icon :closable="false"/>
    <el-alert v-if="notice" :title="notice" type="warning" show-icon :closable="false"/>

    <WatchOverview :points="points" :streaming="streaming" :ready="ready" :demo="demo"
      :available="hasLive" :notice="liveNotice" @pause="pauseLive" @resume="resumeLive"/>

    <section class="admin-surface admin-pad readings">
      <div class="actions toolbar">
        <div>
          <h3>读取延迟 <small>ms</small></h3>
          <p>{{ sourceName }} · 保留最近 {{ limit }} 次，含首次验证。连续采样间隔 1 秒。</p>
        </div>
        <div class="actions">
          <button class="secondary-btn" :disabled="!ready || busy" @click="sample()">读取一次</button>
          <button v-if="batching" class="primary" @click="stop">停止采样 {{ progress }}/{{ batchSize }}</button>
          <button v-else class="primary" :disabled="!ready || busy" @click="sample(true)">连续采样 {{ batchSize }} 次</button>
        </div>
      </div>
      <div class="metrics">
        <div><small>成功 / 总次数</small><strong>{{ successes.length }} / {{ samples.length }}</strong></div>
        <div><small>平均延迟</small><strong>{{ average }} <small>ms</small></strong></div>
        <div><small>上次成功耗时</small><strong>{{ last?.latency ?? '—' }} <small>ms</small></strong></div>
        <div><small>最近有效数据 · HEX</small><strong class="bytes">{{ last?.result?.hex ?? '—' }}</strong></div>
      </div>
      <AdminChart v-if="samples.length" :option="chart" :height="205"/>
      <div v-else class="empty">
        <svg viewBox="0 0 48 40" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round" aria-hidden="true">
          <path d="M3 3v32h42M8 25l10-10 9 6L42 6m-9 0h9v9"/>
        </svg>
        <strong>等待首次读取</strong>
        <p>连接手表或选择模拟演示，再开始连续采样。</p>
      </div>
    </section>

    <div class="panels">
      <section class="admin-surface admin-pad">
        <div class="actions toolbar">
          <div>
            <h3>采样记录 <small>{{ sourceName }}</small></h3>
            <p>新会话会清空记录，数据仅保留在本页。</p>
          </div>
          <button class="secondary-btn" :disabled="!samples.length" @click="download">导出 CSV</button>
        </div>
        <div class="table-scroll">
          <table>
            <thead><tr><th>本机时间</th><th>耗时 (ms)</th><th>原始字节</th><th>十进制</th></tr></thead>
            <tbody>
              <tr v-if="!rows.length"><td colspan="4">暂无采样</td></tr>
              <tr v-for="(row, i) in rows" :key="i">
                <td>{{ clock(row.time) }}</td><td>{{ row.latency }}</td>
                <td class="bytes">{{ row.result?.hex ?? '读取失败' }}</td><td>{{ row.result?.value ?? '—' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
      <section class="admin-surface admin-pad">
        <h3>设备信息 <small>{{ ready ? '连接时读取' : samples.length ? '上次快照' : '待连接' }}</small></h3>
        <dl>
          <div><dt>序列号</dt><dd>{{ info.serial ?? '—' }}</dd></div>
          <div><dt>同步协议</dt><dd>{{ info.version ? 'Sync v' + info.version : '—' }}</dd></div>
          <div><dt>传输状态</dt><dd>{{ info.transfer ? transfer[info.transfer] : '—' }}</dd></div>
        </dl>
        <p v-if="info.note">{{ info.note }}，仍可读取诊断值。</p>
        <p>诊断值按小端无符号整数解析，不代表步数或电量。本页不写入手表，不上传记录。</p>
      </section>
    </div>
  </div>
</template>

<style scoped>
.lab { grid-template-columns: minmax(0, 1fr); font-size: 13px; }
h2, h3, p, dl, dd { margin: 0; }
h3 { font-size: 16px; }
small, p, dt { font-size: 12px; font-weight: 400; color: #687087; }
p { line-height: 1.65; margin-top: 5px; }
h3 small { margin-left: 6px; }
button { padding: 10px 15px; border: 1px solid transparent; border-radius: 9px; font-size: 12px; font-weight: 600; cursor: pointer; }
button:hover:enabled { filter: brightness(.94); }
button:disabled { cursor: not-allowed; opacity: .55; }
.primary { color: white; background: #5364e5; }
.ghost { color: white; background: #ffffff10; border-color: #ffffff66; }
.light { color: #3845a9; background: white; }
.link-panel, .identity, .actions, .name, dl div { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.toolbar, .link-panel, dl div { justify-content: space-between; }
.link-panel { padding: 22px 26px; gap: 18px; color: white; background: linear-gradient(112deg,#202947,#39458b 76%,#4957bb); border-radius: 16px; }
.identity { flex-wrap: nowrap; gap: 20px; }
.link-panel p { color: #dbe0ff; }
.watch { color: #c5ceff; width: 64px; flex-shrink: 0; }
.name h2 { font-size: 22px; }
.name span { background: #ffffff1a; padding: 5px 10px; border-radius: 100px; font-size: 12px; }
.ready .name span { color: #98f9d6; background: #28c99b26; }
.ready .watch { color: #98f9d6; }
.demo .name span { color: #ffe0a6; background: #efb64520; }
.demo .watch { color: #ffe0a6; }
.metrics { display: grid; grid-template-columns: repeat(4,1fr); gap: 16px; margin: 20px 0 12px; padding: 18px; border-radius: 12px; background: #f6f8fe; }
.metrics strong { display: block; margin-top: 6px; font-size: 20px; font-variant-numeric: tabular-nums; }
.metrics .bytes { font-size: 18px; line-height: 1.5; }
.bytes { font-family: ui-monospace, Consolas, monospace; }
.empty { display: grid; place-content: center; justify-items: center; height: 205px; text-align: center; }
.empty svg { color: #7483ef; width: 36px; margin-bottom: 14px; }
.panels { display: grid; grid-template-columns: minmax(0,1.7fr) minmax(260px,1fr); gap: 20px; }
.panels section { min-width: 0; }
.table-scroll { overflow: auto; max-height: 212px; margin-top: 16px; }
table { width: 100%; font-size: 12px; white-space: nowrap; border-collapse: collapse; font-variant-numeric: tabular-nums; }
th, td { text-align: left; padding: 10px; border-bottom: 1px solid var(--line); }
th { position: sticky; top: 0; background: #f6f8fc; color: #687087; }
td[colspan] { text-align: center; color: #687087; padding: 24px; }
dl { margin: 10px 0 14px; }
dl div { padding: 10px 0; border-bottom: 1px solid var(--line); }
dd { overflow-wrap: anywhere; }
@media(max-width: 1060px) { .panels { grid-template-columns: minmax(0,1fr); } }
@media(max-width: 720px) {
  .metrics { grid-template-columns: repeat(2,1fr); padding: 14px; gap: 14px 6px; }
  .metrics strong, .metrics .bytes { font-size: 15px; }
  .lab .admin-pad, .link-panel { padding: 15px; }
  .watch { width: 40px; }
  .identity { gap: 12px; }
  .name h2 { font-size: 17px; }
  button { padding: 9px 12px; }
}
</style>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { EChartsOption } from 'echarts'
import AdminChart from './AdminChart.vue'
import { activities, type LivePoint } from '../bluetooth/liveFrame'

const props = defineProps<{
  points: LivePoint[]
  ready: boolean
  streaming: boolean
  available: boolean
  demo: boolean
  notice: string
}>()
defineEmits<{ pause: []; resume: [] }>()
const latest = computed(() => props.points.at(-1))
const pet = computed(() => latest.value?.pet)
const percent = computed(() => pet.value && Math.min(100, Math.floor(pet.value.exp * 100 / pet.value.target)))
const time = (n: number) => new Date(n).toTimeString().slice(0, 8)
const state = computed(() => {
  if (!props.ready) return props.points.length ? '已断开 · 上次快照' : '等待连接'
  if (!props.streaming) return props.points.length ? '已暂停' : '暂无快照'
  if (props.notice) return '数据延迟'
  return props.points.length ? '实时读取' : '正在读取'
})
const metrics = [
  { name: '步数', unit: '步', color: '#5163d8', read: (p: LivePoint) => p.steps },
  { name: '供电电压', unit: 'mV', color: '#008e7c', read: (p: LivePoint) => p.millivolts },
  { name: '运动状态', unit: '', color: '#b55b1e', read: (p: LivePoint) => p.activity || undefined },
  { name: '宠物经验', unit: 'EXP', color: '#9060c4', read: (p: LivePoint) => p.pet?.exp },
]
const selected = ref(0)
const metric = computed(() => metrics[selected.value]!)
const series = computed(() => props.points.map(p => metric.value.read(p) ?? null))
const anyData = computed(() => series.value.some(v => v !== null))
const chart = computed<EChartsOption>(() => ({
  animation: false,
  tooltip: { trigger: 'axis', valueFormatter: v => v == null ? '暂无读数'
    : selected.value === 2 ? activities[Number(v)] ?? '未知' : v + ' ' + metric.value.unit },
  grid: { top: 16, bottom: 24, left: 56, right: 26 },
  xAxis: { type: 'category', data: props.points.map(p => time(p.time)), boundaryGap: true,
    axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: '#737d93', fontSize: 10 } },
  yAxis: { type: 'value', minInterval: 1, splitNumber: 3, scale: true,
    min: selected.value === 2 ? 1 : range => Math.max(0, Math.floor(range.min - 1)),
    max: selected.value === 2 ? 3 : range => Math.ceil(range.max + 1),
    axisLabel: { color: '#737d93', fontSize: 11,
      formatter: n => selected.value === 2 ? activities[n] ?? '' : String(n) },
    splitLine: { lineStyle: { color: '#e9ecf4', type: 'dashed' } } },
  series: [{ type: 'line', step: selected.value === 1 ? false : 'end', name: metric.value.name,
    symbol: 'circle', symbolSize: 6, color: metric.value.color, data: series.value,
    areaStyle: { opacity: 0.08 } }],
}))
</script>

<template>
  <section class="admin-surface admin-pad overview" :data-live-seq="latest?.sequence"
    :data-source="demo ? 'demo' : 'ble'">
    <header>
      <h3>手表实况 <small :class="{ online: ready && streaming && !notice }">{{ state }}</small></h3>
      <div class="tools">
        <span>{{ demo ? '模拟数据' : '本机蓝牙' }} · {{ latest ? time(latest.time) : '尚无读数' }}</span>
        <button v-if="ready && available"
          class="secondary-btn" @click="streaming ? $emit('pause') : $emit('resume')">
          {{ streaming ? '暂停实况' : '继续读取' }}
        </button>
      </div>
    </header>
    <p v-if="notice && ready" role="status" class="hint">{{ notice }}</p>
    <div class="tiles" aria-label="选择趋势指标">
      <button v-for="(m, index) in metrics" :key="m.name" :aria-pressed="selected === index"
        :style="{ '--accent': m.color }" @click="selected = index">
        <span>{{ ['累计步数', '电量与供电', '运动状态', '宠物成长'][index] }}</span>
        <template v-if="index === 0">
          <strong>{{ latest?.steps?.toLocaleString('zh-CN') ?? '—' }} <small>步</small></strong>
          <span>{{ latest && latest.steps == null ? '计步器暂无读数' : '本次开机以来' }}</span>
        </template>
        <template v-else-if="index === 1">
          <strong v-if="latest?.battery != null">{{ latest.battery }}%</strong>
          <strong v-else>{{ latest?.millivolts ?? '—' }} <small>mV</small></strong>
          <span v-if="latest?.battery != null">VBAT · {{ latest.millivolts ?? '—' }} mV</span>
          <span v-else>{{ latest ? '仅测 VBAT · 电量未知' : '等待电源数据' }}</span>
        </template>
        <template v-else-if="index === 2">
          <strong>{{ latest ? activities[latest.activity] : '—' }}</strong>
          <span>{{ latest?.activity ? '加速度与计步模型' : '等待有效样本' }}</span>
        </template>
        <template v-else>
          <strong>{{ pet ? 'Lv. ' + pet.level : '—' }}</strong>
          <span>经验 {{ pet ? pet.exp + ' / ' + pet.target : '—' }}</span>
          <i v-if="pet" :style="{ width: percent + '%' }"/>
        </template>
      </button>
    </div>
    <div class="caption">
      <b>{{ metric.name }}趋势 {{ metric.unit && '· ' + metric.unit }}</b>
      <span>最近 {{ points.length }} 帧 · 每秒读取</span>
    </div>
    <AdminChart v-if="anyData" :option="chart" :height="158"/>
    <p v-else class="empty">{{ points.length ? '该指标暂时没有有效读数' : '连接后自动更新，点击上方指标查看趋势' }}</p>
    <p v-if="selected === 1 && latest && latest.battery == null">USB 单独供电时也可能测到电压。未获得电池容量读数，无法计算剩余百分比。</p>
  </section>
</template>

<style scoped>
.overview { min-width: 0; }
header, .tools, .caption { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
h3 { font-size: 16px; margin: 0; }
h3 small { margin-left: 6px; padding: 4px 9px; border-radius: 16px; background: #f0f2f8; }
h3 .online { color: #037b60; background: #e0f7f0; }
span, p, small { font-size: 12px; color: #606b81; font-weight: 400; }
.hint { color: #965105; }
.tiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin: 16px 0 20px; }
.tiles button { position: relative; display: grid; gap: 7px; padding: 15px; border-radius: 12px;
  border: 1px solid #e6e9f2; background: white; text-align: left; cursor: pointer; overflow: hidden; }
.tiles button[aria-pressed=true], .tiles button:hover { background: color-mix(in srgb, var(--accent) 6%, white); border-color: var(--accent); }
.tiles button::before { content: ''; position: absolute; top: 18px; right: 14px; height: 7px; width: 7px; background: var(--accent); border-radius: 50%; }
.tiles strong { color: var(--accent); font-size: 24px; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.tiles i { position: absolute; bottom: 0; height: 3px; background: var(--accent); }
.empty { text-align: center; padding: 20px 0; }
@media(max-width: 1050px) { .tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; } }
@media(max-width: 720px) {
  .overview { padding: 14px; }
  .tiles button { padding: 12px 9px; }
  .tiles strong { font-size: 20px; }
  .tiles button::before { top: 15px; right: 9px; }
}
</style>

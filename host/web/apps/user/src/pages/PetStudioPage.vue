<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { apiMode, petApi, type CustomPetGenerationInput, type OfficialFufuTheme, type PetGenerationInput, type PetGenerationJob } from '@velapet/api'

const mode = ref<'custom_pet' | 'official_fufu'>('custom_pet')
const input = reactive<CustomPetGenerationInput>({
  mode: 'custom_pet',
  species: 'fox',
  color: 'lavender',
  style: 'celestial',
  personality: 'energetic',
  name: '露米',
  description: '喜欢追逐晚霞，尾巴上有淡淡的星光纹理',
})
const officialTheme = ref<OfficialFufuTheme>('classic')
const job = ref<PetGenerationJob>()
const history = ref<PetGenerationJob[]>([])
const generating = ref(false)
const saved = ref(false)
const displayName = computed(() => mode.value === 'official_fufu' ? '伏伏' : input.name)
const personalityLabel = computed(() => mode.value === 'official_fufu'
  ? '元气电气鼠'
  : ({ energetic: '活泼热情', gentle: '温柔安静', curious: '好奇探索' } as const)[input.personality])
let pollTimer: ReturnType<typeof setTimeout> | undefined

function providerLabel(item?: PetGenerationJob, compact = false) {
  if (!item || item.source === 'mock_asset' || item.provider === 'mock') return compact ? 'Mock' : 'MOCK 模拟生成'
  if (item.provider === 'doubao') return compact ? 'Doubao Seedream' : 'DOUBAO SEEDREAM 真实生成'
  if (item.provider === 'openai') return compact ? 'OpenAI' : 'OPENAI 真实生成'
  return compact ? 'AI' : 'AI 真实生成'
}

const species = [
  { value: 'fox', label: '星狐', icon: '◇' },
  { value: 'cat', label: '云猫', icon: '◉' },
  { value: 'rabbit', label: '月兔', icon: '♢' },
] as const
const colors = [
  { value: 'lavender', label: '星雾紫', color: '#a99bfa' },
  { value: 'mint', label: '薄荷青', color: '#71d7c2' },
  { value: 'coral', label: '珊瑚粉', color: '#ff9d91' },
  { value: 'midnight', label: '夜幕蓝', color: '#48589c' },
]
const officialThemes = [
  { value: 'classic', label: '经典', icon: '☀' },
  { value: 'christmas', label: '圣诞', icon: '✦' },
  { value: 'forest_adventure', label: '森林探险', icon: '♧' },
  { value: 'astronaut', label: '宇航员', icon: '◌' },
] as const

function itemName(item: PetGenerationJob) {
  return item.generationMode === 'official_fufu' ? '伏伏' : (item.input.name || '未命名')
}

function reviewLabel(item?: PetGenerationJob) {
  if (!item || item.generationMode !== 'official_fufu') return 'Web 自由作品'
  return { pending: '待官方质检', approved: '已通过官方质检', rejected: '官方质检未通过', not_applicable: '待官方质检' }[item.reviewStatus]
}

async function poll(id: string) {
  try {
    const result = await petApi.generationJob(id)
    job.value = result
    if (result.status === 'succeeded') {
      saved.value = !!result.favorite
      history.value = await petApi.generationHistory()
      generating.value = false
      ElMessage.success(result.source === 'ai_generated' ? 'AI 萌宠形象生成成功' : 'Mock 萌宠形象已准备好')
      return
    }
    if (result.status === 'failed') {
      generating.value = false
      ElMessage.error(result.error || '图片生成失败')
      return
    }
    pollTimer = setTimeout(() => poll(id), 650)
  } catch (error) {
    generating.value = false
    if (job.value) {
      job.value.status = 'failed'
      job.value.error = error instanceof Error ? error.message : '生成任务查询失败'
    }
  }
}

async function generate() {
  if (mode.value === 'custom_pet' && !input.name.trim()) return ElMessage.warning('先给萌宠取个名字吧')
  generating.value = true
  saved.value = false
  try {
    const payload: PetGenerationInput = mode.value === 'official_fufu'
      ? { mode: 'official_fufu', theme: officialTheme.value }
      : { ...input, mode: 'custom_pet' }
    job.value = await petApi.createGenerationJob(payload)
    await poll(job.value.id)
  } catch (error) {
    generating.value = false
    ElMessage.error(error instanceof Error ? error.message : '创建生成任务失败')
  }
}

async function toggleFavorite() {
  if (!job.value?.assetId) return ElMessage.warning('生成任务尚未产出可收藏的资源')
  try {
    const asset = await petApi.favoriteAsset(job.value.assetId, !saved.value)
    saved.value = asset.favorite
    job.value.favorite = asset.favorite
    const item = history.value.find((entry) => entry.id === job.value?.id)
    if (item) item.favorite = asset.favorite
    ElMessage.success(asset.favorite ? '已加入收藏' : '已取消收藏')
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '收藏失败')
  }
}

async function setCurrent() {
  if (!job.value?.assetId) return ElMessage.warning('生成任务尚未产出宠物资源')
  await petApi.setCurrentAsset(job.value.assetId)
  ElMessage.success(apiMode === 'mock' ? '已持久化为当前演示形象' : '已设置为当前萌宠形象')
}

function selectHistory(item: PetGenerationJob) {
  job.value = item
  mode.value = item.generationMode || 'custom_pet'
  if (item.generationMode === 'official_fufu' && item.officialTheme) officialTheme.value = item.officialTheme
  saved.value = !!item.favorite
}

onMounted(async () => {
  try { history.value = await petApi.generationHistory() }
  catch { history.value = [] }
})

onBeforeUnmount(() => clearTimeout(pollTimer))
</script>

<template>
  <div class="page-stack">
    <div class="page-heading">
      <div><h2>AI 萌宠工坊</h2><p>自由创作专属伙伴，或在固定角色 DNA 下生成官方伏伏主题形象。</p></div>
      <span class="studio-status">✦ {{ apiMode === 'mock' ? 'MOCK GENERATION LAB' : 'DATABASE IMAGE JOBS' }}</span>
    </div>
    <el-alert :title="apiMode === 'mock' ? '浏览器 Mock 模式：任务、收藏和当前形象保存在本机，并明确标记为模拟生成。' : 'Real 模式：任务、受保护图片、收藏和当前形象保存在服务端；具体来源会显示 Mock、OpenAI 或 Doubao Seedream。'" :type="apiMode === 'mock' ? 'warning' : 'success'" show-icon :closable="false" />
    <section class="studio-grid">
      <article class="surface studio-form">
        <div class="mode-switch">
          <button :class="{ selected: mode === 'custom_pet' }" @click="mode = 'custom_pet'"><strong>自由萌宠</strong><span>保留完整自定义能力</span></button>
          <button :class="{ selected: mode === 'official_fufu' }" @click="mode = 'official_fufu'"><strong>官方伏伏</strong><span>固定角色，仅选择主题</span></button>
        </div>
        <template v-if="mode === 'custom_pet'">
        <div class="step-heading"><span>01</span><div><h3>选择萌宠原型</h3><p>先决定陪伴你的基础形态</p></div></div>
        <div class="choice-grid three">
          <button v-for="item in species" :key="item.value" :class="{ selected: input.species === item.value }" @click="input.species = item.value">
            <b>{{ item.icon }}</b><span>{{ item.label }}</span>
          </button>
        </div>
        <div class="step-heading"><span>02</span><div><h3>挑选主题配色</h3><p>颜色会影响形象氛围</p></div></div>
        <div class="color-row">
          <button v-for="item in colors" :key="item.value" :class="{ selected: input.color === item.value }" @click="input.color = item.value">
            <i :style="{ background: item.color }" /><span>{{ item.label }}</span>
          </button>
        </div>
        <div class="form-two">
          <div><label>视觉风格</label><el-select v-model="input.style" style="width:100%"><el-option label="星际软萌" value="celestial" /><el-option label="森林童话" value="forest" /><el-option label="复古像素" value="pixel" /></el-select></div>
          <div><label>性格</label><el-select v-model="input.personality" style="width:100%"><el-option label="活泼热情" value="energetic" /><el-option label="温柔安静" value="gentle" /><el-option label="好奇探索" value="curious" /></el-select></div>
        </div>
        <div class="field"><label>萌宠名字</label><el-input v-model="input.name" maxlength="12" show-word-limit /></div>
        <div class="field"><label>补充形象描述</label><el-input v-model="input.description" type="textarea" :rows="3" maxlength="100" show-word-limit placeholder="例如：尾巴带星光纹理，喜欢收集云朵..." /></div>
        </template>
        <template v-else>
          <div class="fufu-card">
            <div class="fufu-mark">伏</div><div><strong>伏伏 · 元气电气鼠</strong><p>官方参考图保留在本地待授权；当前生成严格锁定五项 DNA，生成完成仍需管理员质检。</p></div>
          </div>
          <div class="dna-list"><span>#FFD44D 明黄主体</span><span>大圆耳 · 深棕耳尖</span><span>粉红圆腮红</span><span>黄色闪电尾</span><span>大头小身 · 短四肢</span></div>
          <div class="step-heading"><span>01</span><div><h3>选择官方主题</h3><p>主题只能改变服饰、配件、场景与背景</p></div></div>
          <div class="choice-grid two">
            <button v-for="item in officialThemes" :key="item.value" :class="{ selected: officialTheme === item.value }" @click="officialTheme = item.value">
              <b>{{ item.icon }}</b><span>{{ item.label }}</span>
            </button>
          </div>
        </template>
        <button class="generate-button" :disabled="generating" @click="generate">
          <span v-if="generating">正在准备形象 {{ job?.progress || 0 }}%</span>
          <span v-else>✦ {{ mode === 'official_fufu' ? '生成伏伏主题形象' : '生成专属萌宠' }}</span>
        </button>
      </article>

      <aside class="surface preview-panel">
        <div class="preview-top"><span>LIVE PREVIEW</span><span class="mock-chip">{{ providerLabel(job) }}</span></div>
        <div class="preview-stage" :class="{ generating }">
          <div class="stage-orbit one" /><div class="stage-orbit two" />
          <img v-if="job?.status === 'succeeded'" :src="job.imageUrl" :alt="displayName + ' 的生成形象'" />
          <div v-else-if="!job && mode === 'official_fufu'" class="official-preview"><strong>伏伏</strong><span>OFFICIAL DNA LOCKED</span><small>参考图未随代码分发 · 等待使用权确认</small></div>
          <img v-else-if="!job" src="/pets/lumi.png" :alt="input.name + ' 的内置示例形象'" />
          <div v-if="generating" class="generation-overlay">
            <el-progress type="circle" :percentage="job?.progress || 8" color="#7562eb" :width="90" />
            <strong>{{ job?.status === 'queued' ? '正在排队' : '正在生成并校验图片' }}</strong>
            <p>{{ apiMode === 'mock' ? 'Mock 异步任务 · 不会调用付费模型' : '数据库任务 · 可在服务重启后恢复' }}</p>
          </div>
          <div v-if="job?.status === 'failed'" class="generation-overlay error">
            <strong>生成失败</strong><p>{{ job.error }}</p><button class="ghost-button" @click="generate">重新生成</button>
          </div>
        </div>
        <div class="pet-nameplate">
          <div><span>{{ mode === 'official_fufu' ? '官方角色' : '你的 VelaPet' }}</span><h3>{{ displayName || '未命名' }}</h3><small v-if="job">{{ reviewLabel(job) }}</small></div>
          <span class="personality">{{ personalityLabel }}</span>
        </div>
        <div class="preview-actions">
          <button class="ghost-button" :disabled="job?.status !== 'succeeded'" @click="toggleFavorite">{{ saved ? '♥ 取消收藏' : '♡ 收藏形象' }}</button>
          <button class="primary-button" :disabled="job?.status !== 'succeeded'" @click="setCurrent">设为当前萌宠</button>
        </div>
      </aside>
    </section>
    <section class="surface surface-pad">
      <div class="section-title"><div><h3>历史生成记录</h3><p>{{ apiMode === 'mock' ? '浏览器持久化的 Mock 任务记录' : '账号数据库中的生成任务记录' }}</p></div></div>
      <el-empty v-if="history.length === 0" description="还没有生成记录，先创造你的第一只萌宠吧" :image-size="82" />
      <div v-else class="history-row">
        <article v-for="item in history" :key="item.id" :class="{ active: item.id === job?.id }" @click="selectHistory(item)"><img v-if="item.imageUrl" :src="item.imageUrl" alt="历史萌宠作品" /><div class="history-placeholder" v-else>{{ item.progress }}%</div><div><strong>{{ item.favorite ? '♥ ' : '' }}{{ itemName(item) }}</strong><span>{{ new Date(item.createdAt).toLocaleString('zh-CN', { month:'numeric', day:'numeric', hour: '2-digit', minute: '2-digit' }) }}</span><span>{{ providerLabel(item, true) }} · {{ reviewLabel(item) }}</span></div></article>
      </div>
    </section>
  </div>
</template>

<style scoped>
.studio-status,.mock-chip{padding:7px 10px;border-radius:99px;background:#efecff;color:#6250d3;font-size:9px;font-weight:700;letter-spacing:.7px}.studio-grid{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(340px,.78fr);gap:20px;align-items:start}.studio-form{padding:26px}.step-heading{display:flex;gap:11px;align-items:center;margin:4px 0 13px}.step-heading>span{width:30px;height:30px;display:grid;place-items:center;border-radius:10px;color:#6552d9;background:#efecff;font-size:10px;font-weight:700}.step-heading h3{margin:0;font-size:15px}.step-heading p{margin:2px 0 0;color:#9692a5;font-size:10px}.choice-grid{display:grid;gap:10px;margin-bottom:25px}.choice-grid.three{grid-template-columns:repeat(3,1fr)}.choice-grid button{padding:15px;border:1px solid #ebe9f2;border-radius:14px;background:#fafafd;cursor:pointer;color:#6e6a7c}.choice-grid button b{display:block;font-size:25px;margin-bottom:5px}.choice-grid button span{font-size:12px;font-weight:700}.choice-grid button.selected{border-color:#8979ec;color:#5f4dd0;background:#f2efff;box-shadow:0 0 0 2px rgba(112,94,225,.08)}.color-row{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:23px}.color-row button{padding:9px 5px;border:1px solid #eceaf3;border-radius:12px;background:white;cursor:pointer}.color-row i{display:block;width:23px;height:23px;border-radius:50%;margin:0 auto 5px;box-shadow:inset 0 0 0 3px rgba(255,255,255,.5)}.color-row span{font-size:10px;color:#7d798b}.color-row button.selected{border-color:#8271e9;background:#f7f5ff}.form-two{display:grid;grid-template-columns:1fr 1fr;gap:12px}.form-two label,.field label{display:block;margin:0 0 7px;color:#777385;font-size:11px;font-weight:700}.field{margin-top:16px}.studio-form :deep(.el-input__wrapper),.studio-form :deep(.el-textarea__inner),.studio-form :deep(.el-select__wrapper){border-radius:11px;box-shadow:0 0 0 1px #e6e4ef inset}.generate-button{width:100%;height:49px;margin-top:21px;border:0;border-radius:14px;color:white;background:linear-gradient(135deg,#7967ee,#5542cb);box-shadow:0 11px 23px rgba(89,70,210,.27);font-weight:700;cursor:pointer}.generate-button:disabled{opacity:.7;cursor:wait}.preview-panel{padding:18px;position:sticky;top:115px}.preview-top{display:flex;justify-content:space-between;align-items:center;padding:3px 4px 14px;color:#9692a6;font-size:9px;font-weight:700;letter-spacing:1px}.preview-stage{height:420px;position:relative;overflow:hidden;display:grid;place-items:center;border-radius:20px;background:radial-gradient(circle at 50% 54%,rgba(255,255,255,.85),transparent 29%),linear-gradient(145deg,#eeebff,#dcd7ff 55%,#c9e9ff)}.preview-stage::before{content:'✦';position:absolute;top:12%;left:13%;font-size:21px;color:white}.preview-stage img{width:92%;max-width:410px;position:relative;z-index:2;filter:drop-shadow(0 22px 22px rgba(63,47,148,.22));transition:.3s}.preview-stage.generating img{filter:blur(7px);opacity:.35}.stage-orbit{position:absolute;border:1px solid rgba(100,80,210,.13);border-radius:50%}.stage-orbit.one{width:310px;height:310px}.stage-orbit.two{width:250px;height:250px}.generation-overlay{position:absolute;inset:0;z-index:3;display:grid;place-content:center;justify-items:center;gap:10px;background:rgba(246,244,255,.77);backdrop-filter:blur(5px)}.generation-overlay strong{font-size:14px}.generation-overlay p{margin:0;color:#777288;font-size:10px}.generation-overlay.error{color:#b4564a}.pet-nameplate{display:flex;align-items:center;justify-content:space-between;padding:17px 5px 12px}.pet-nameplate span{color:#9793a4;font-size:10px}.pet-nameplate h3{margin:3px 0 0;font-size:22px}.personality{padding:6px 8px;border-radius:9px;background:#f1eff9}.preview-actions{display:grid;grid-template-columns:1fr 1fr;gap:9px}.preview-actions button:disabled{opacity:.45;cursor:not-allowed}.history-row{display:flex;gap:12px;overflow-x:auto}.history-row article{min-width:210px;display:flex;align-items:center;gap:9px;padding:10px;border:1px solid #eceaf2;border-radius:14px;cursor:pointer}.history-row article.active{border-color:#806fea;background:#f7f5ff}.history-row img,.history-placeholder{width:58px;height:58px;flex:0 0 auto;display:grid;place-items:center;object-fit:contain;border-radius:11px;background:#efecff;color:#6654d1;font-size:11px}.history-row strong,.history-row span{display:block}.history-row span{margin-top:4px;color:#9793a4;font-size:9px}@media(max-width:1000px){.studio-grid{grid-template-columns:1fr}.preview-panel{position:static}.preview-stage{height:370px}}@media(max-width:520px){.color-row{grid-template-columns:repeat(2,1fr)}.preview-stage{height:330px}.form-two{grid-template-columns:1fr}}
.mode-switch{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:24px}.mode-switch button{padding:14px;text-align:left;border:1px solid #e7e4f1;border-radius:14px;background:#faf9fd;color:#696578;cursor:pointer}.mode-switch strong,.mode-switch span{display:block}.mode-switch span{margin-top:4px;font-size:10px;color:#9994a6}.mode-switch button.selected{border-color:#7764e6;background:#f1eeff;color:#5542c4}.choice-grid.two{grid-template-columns:repeat(2,1fr)}.fufu-card{display:flex;gap:13px;align-items:center;padding:15px;margin-bottom:12px;border:1px solid #f0d26b;border-radius:16px;background:#fff9d9}.fufu-mark{width:48px;height:48px;display:grid;place-items:center;border-radius:50%;background:#ffd44d;color:#4e3920;font-size:22px;font-weight:800}.fufu-card strong{font-size:15px}.fufu-card p{margin:4px 0 0;color:#81745e;font-size:10px;line-height:1.5}.dna-list{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:22px}.dna-list span{padding:6px 8px;border-radius:99px;background:#fff3b3;color:#755a19;font-size:9px}.official-preview{position:relative;z-index:2;width:230px;height:230px;display:grid;place-content:center;justify-items:center;border:9px solid #5b3a29;border-radius:50%;background:#ffd44d;box-shadow:0 20px 35px rgba(93,67,21,.18);color:#4d351b}.official-preview strong{font-size:58px}.official-preview span{font-size:10px;font-weight:800;letter-spacing:1.5px}.official-preview small{margin-top:10px;max-width:160px;text-align:center;font-size:9px}.pet-nameplate small{display:block;margin-top:3px;color:#9a7b23;font-size:9px}
</style>

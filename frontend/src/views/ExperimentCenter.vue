<template>
  <ViewState :loading="loading" :error="error" @retry="loadData">
    <div v-if="experiments" class="page-stack">
      <section class="page-hero compact-hero">
        <div>
          <div class="hero-meta"><span>EXPERIMENT LAB</span><DataSourceBadge :source="activeProject?.data_source" /></div>
          <h1>实验中心</h1>
          <p>固定 Prompt、平台、重复次数和数据来源，让每一轮 GEO 观察都可复现、可比较。</p>
        </div>
        <div v-if="activeProject?.data_source !== 'public_web_research'" class="hero-actions"><el-button><el-icon><Upload /></el-icon>导入真实样本</el-button><el-button type="primary"><el-icon><VideoPlay /></el-icon>创建新实验</el-button></div>
        <span v-else class="draft-tag">研究闸门已暂停新实验</span>
      </section>

      <section class="experiment-builder panel">
        <header class="panel-header"><div><span class="eyebrow">NEW EXPERIMENT</span><h2>研究合同预览</h2></div><span class="draft-tag">草稿</span></header>
        <div class="builder-grid">
          <div class="builder-step"><span class="step-number">01</span><div><small>品牌与问题集</small><strong>{{ activeProject?.brand_name }} · 当前问题集</strong><em>{{ promptSummary }}</em></div><el-icon><ArrowRight /></el-icon></div>
          <div class="builder-step"><span class="step-number">02</span><div><small>平台范围</small><strong>{{ activeProject?.platforms.length }} 个已执行平台</strong><em>{{ activeProject?.platforms.join(' · ') }}</em></div><el-icon><ArrowRight /></el-icon></div>
          <div class="builder-step"><span class="step-number">03</span><div><small>采样策略</small><strong>{{ samplingSummary }}</strong><em>{{ activeProject?.sample_count }} 个有效样本</em></div><el-icon><ArrowRight /></el-icon></div>
        </div>
        <div class="builder-warning"><el-icon><WarningFilled /></el-icon><span><strong>{{ warningCopy.title }}</strong>{{ warningCopy.detail }}</span><button type="button" @click="$router.push('/connectors')">管理连接器</button></div>
      </section>

      <section class="experiment-content">
        <article class="panel runs-panel">
          <header class="panel-header"><div><span class="eyebrow">EXPERIMENT RUNS</span><h2>实验批次</h2></div><div class="run-filters"><button class="active">全部</button><button>运行中</button><button>已完成</button></div></header>
          <article v-for="run in experiments.items" :key="run.id" class="run-card">
            <div class="run-state"><el-icon><CircleCheckFilled /></el-icon><span>{{ run.status === 'completed_with_blockers' ? '完成 / 有阻断' : '已完成' }}</span></div>
            <div class="run-main">
              <div class="run-title"><strong>{{ run.name }}</strong><DataSourceBadge :source="run.data_source" /></div>
              <p>{{ activeProject?.brand_name }} · {{ runSetLabel(run.data_source) }}</p>
              <div class="run-platforms"><span v-for="platform in run.platforms" :key="platform">{{ platform }}</span></div>
            </div>
            <div class="run-quality"><span><small>有效</small><strong>{{ run.valid_samples }}</strong></span><span><small>失败</small><strong class="warn">{{ run.failed_samples }}</strong></span><span><small>有效率</small><strong>{{ validRate(run) }}%</strong></span></div>
            <div class="run-time"><small>完成于</small><span>{{ formatTime(run.completed_at) }}</span><button type="button" @click="$router.push('/reports')">查看报告 <el-icon><ArrowRight /></el-icon></button></div>
          </article>
        </article>

        <aside class="connector-side panel">
          <header class="panel-header"><div><span class="eyebrow">CONNECTOR HEALTH</span><h2>平台就绪情况</h2></div></header>
          <div v-for="item in connectors.items" :key="item.id" class="connector-mini">
            <span class="connector-letter">{{ item.name.slice(0, 1) }}</span>
            <div><strong>{{ item.name }}</strong><small>{{ item.connector_type === 'manual_import' ? '手工导入' : item.connector_type === 'ai_api' ? 'AI API' : '原生检索' }}</small></div>
            <span class="connector-status" :class="statusClass(item.status)">{{ statusText(item.status) }}</span>
          </div>
          <div class="connector-legend"><span><i class="ready" />可用于当前实验</span><span><i class="waiting" />需外部凭证或授权</span></div>
          <el-button class="connector-cta" @click="$router.push('/connectors')">查看平台连接详情</el-button>
        </aside>
      </section>
    </div>
  </ViewState>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import dayjs from 'dayjs'
import { geoApi } from '@/api/geo'
import { useAppStore } from '@/stores/app'
import DataSourceBadge from '@/components/DataSourceBadge.vue'
import ViewState from '@/components/ViewState.vue'

const loading = ref(true)
const error = ref('')
const experiments = ref(null)
const connectors = ref({ items: [] })
const appStore = useAppStore()
const activeProject = computed(() => appStore.activeProject)
const promptSummary = computed(() => `${activeProject.value?.prompt_count || 0} 个 Prompt · ${activeProject.value?.data_source === 'public_web_research' ? '来源驱动候选集' : activeProject.value?.data_source === 'reference_import' ? '公开合同' : activeProject.value?.data_source === 'browser_native' ? '原生校准合同' : '实验合同'}`)
const samplingSummary = computed(() => activeProject.value?.data_source === 'public_web_research' ? 'Prompt 未发布 · 采样暂停' : activeProject.value?.data_source === 'browser_native' ? `${activeProject.value?.prompt_count || 0} 个 Prompt · 单次连接器校准` : activeProject.value?.data_source === 'reference_import' ? '每个 Prompt 重复 5 次' : '每个 Prompt 重复 2 次')
const warningCopy = computed(() => activeProject.value?.data_source === 'browser_native'
  ? { title: '当前是校准批次。', detail: 'DeepSeek、千问已形成有效样本；豆包触发人机验证，需人工恢复后再进入完整基线。' }
  : activeProject.value?.data_source === 'public_web_research'
    ? { title: '前置研究是当前唯一主线。', detail: '以下旧实验仅作为历史档案；在来源驱动 Prompt Set 人工发布前，不允许创建新采样。' }
  : { title: '真实平台尚未全部授权。', detail: '当前只能运行显式标注的演示连接器，或导入合规获取的真实回答。' })

async function loadData() {
  loading.value = true
  error.value = ''
  try {
    const context = await appStore.initProjects()
    ;[experiments.value, connectors.value] = await Promise.all([geoApi.experiments(context.brand_id), geoApi.connectors()])
  } catch (e) {
    error.value = e.response?.data?.detail || '无法读取实验中心'
  } finally {
    loading.value = false
  }
}

const validRate = run => Math.round(run.valid_samples / run.planned_samples * 1000) / 10
const runSetLabel = source => ({ reference_import: '公开参考问题集', browser_native: '国内网页原生校准问题集', demo: '中文 GEO 决策问题集 v1.2' }[source] || '研究问题集')
const formatTime = value => dayjs(value).format('YYYY-MM-DD HH:mm')
const statusText = status => ({ reference_available: '案例可用', awaiting_authorization: '待原生授权', challenge_required: '人机验证', ready: '已就绪', awaiting_secret: '待 Secret', configured: '已配置' }[status] || status)
const statusClass = status => ['reference_available', 'ready', 'configured'].includes(status) ? 'ready' : 'waiting'

onMounted(loadData)
</script>

<style scoped>
.draft-tag { color: var(--text-muted); background: #f1f3f2; padding: 4px 8px; border-radius: 6px; font-size: 11px; }.builder-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0; border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }.builder-step { min-width: 0; display: grid; grid-template-columns: 28px 1fr auto; gap: 10px; align-items: start; padding: 16px; border-right: 1px solid var(--border); }.builder-step:last-child { border-right: 0; }.step-number { color: var(--teal); font-size: 10px; font-weight: 750; }.builder-step > div { min-width: 0; display: grid; gap: 5px; }.builder-step small, .builder-step em { color: var(--text-faint); font-style: normal; font-size: 10px; }.builder-step strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }.builder-step > .el-icon { color: var(--text-faint); margin-top: 15px; }.builder-warning { margin-top: 12px; display: flex; align-items: center; gap: 9px; padding: 10px 12px; border-radius: 8px; color: #755326; background: var(--amber-soft); border: 1px solid #ead9bd; font-size: 12px; }.builder-warning > span { flex: 1; }.builder-warning button { border: 0; background: transparent; color: #9a6114; font-weight: 650; cursor: pointer; }
.experiment-content { display: grid; grid-template-columns: minmax(0, 1fr) 310px; gap: 16px; align-items: start; }.run-filters { display: flex; gap: 4px; }.run-filters button { border: 0; background: none; color: var(--text-muted); padding: 5px 8px; cursor: pointer; }.run-filters button.active { color: var(--teal); background: var(--teal-soft); border-radius: 6px; }.run-card { display: grid; grid-template-columns: 90px minmax(260px, 1fr) auto 150px; gap: 18px; align-items: center; padding: 18px 0; border-top: 1px solid var(--border-soft); }.run-state { display: flex; align-items: center; gap: 7px; color: var(--teal); font-size: 11px; }.run-title { display: flex; align-items: center; gap: 8px; }.run-main p { color: var(--text-muted); font-size: 11px; margin: 7px 0; }.run-platforms { display: flex; gap: 5px; flex-wrap: wrap; }.run-platforms span { border: 1px solid var(--border); border-radius: 5px; padding: 3px 6px; font-size: 10px; color: var(--text-muted); }.run-quality { display: flex; gap: 18px; border-left: 1px solid var(--border); padding-left: 18px; }.run-quality > span { display: grid; gap: 4px; }.run-quality small { color: var(--text-faint); font-size: 10px; }.run-quality strong { font-size: 17px; }.run-quality strong.warn { color: var(--amber); }.run-time { display: grid; gap: 5px; border-left: 1px solid var(--border); padding-left: 18px; }.run-time small { color: var(--text-faint); }.run-time span { font-size: 11px; }.run-time button { display: flex; align-items: center; gap: 4px; border: 0; background: none; color: var(--teal); padding: 0; margin-top: 4px; cursor: pointer; font-size: 11px; }
.connector-mini { display: grid; grid-template-columns: 34px 1fr auto; gap: 9px; align-items: center; padding: 11px 0; border-top: 1px solid var(--border-soft); }.connector-letter { width: 32px; height: 32px; border-radius: 8px; background: #e8efef; color: var(--navy); display: grid; place-items: center; font-weight: 700; }.connector-mini > div { display: grid; gap: 3px; }.connector-mini small { color: var(--text-faint); font-size: 10px; }.connector-status { font-size: 10px; border-radius: 999px; padding: 3px 6px; }.connector-status.ready { color: var(--teal); background: var(--teal-soft); }.connector-status.waiting { color: #9a6114; background: var(--amber-soft); }.connector-legend { display: grid; gap: 7px; margin-top: 12px; padding: 11px; background: #f6f8f7; border-radius: 8px; color: var(--text-muted); font-size: 10px; }.connector-legend span { display: flex; align-items: center; gap: 6px; }.connector-legend i { width: 6px; height: 6px; border-radius: 50%; }.connector-legend i.ready { background: var(--teal); }.connector-legend i.waiting { background: var(--amber); }.connector-cta { width: 100%; margin-top: 12px; }
@media (max-width: 1120px) { .experiment-content { grid-template-columns: 1fr; }.connector-side { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0 18px; }.connector-side .panel-header, .connector-side .connector-legend, .connector-side .connector-cta { grid-column: 1 / -1; }.run-card { grid-template-columns: 86px 1fr auto; }.run-time { grid-column: 2 / -1; border: 0; border-top: 1px solid var(--border-soft); padding: 10px 0 0; display: flex; align-items: center; gap: 10px; } }
@media (max-width: 760px) { .builder-grid { grid-template-columns: 1fr; }.builder-step { border-right: 0; border-bottom: 1px solid var(--border); }.builder-step:last-child { border-bottom: 0; }.builder-warning { align-items: flex-start; flex-wrap: wrap; }.builder-warning button { margin-left: 24px; }.run-card { grid-template-columns: 1fr; gap: 12px; }.run-state { order: -1; }.run-quality { border: 0; padding: 10px 0; border-top: 1px solid var(--border-soft); border-bottom: 1px solid var(--border-soft); }.run-time { grid-column: auto; border: 0; padding: 0; flex-wrap: wrap; }.connector-side { grid-template-columns: 1fr; }.connector-side .panel-header, .connector-side .connector-legend, .connector-side .connector-cta { grid-column: auto; } }
</style>

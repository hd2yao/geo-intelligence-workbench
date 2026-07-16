<template>
  <ViewState :loading="loading" :error="error" @retry="loadData">
    <div v-if="report" class="page-stack report-page">
      <section class="page-hero compact-hero">
        <div>
          <div class="hero-meta"><span>EVIDENCE REPORT</span><DataSourceBadge :source="report.measurement_contract.data_source" /></div>
          <h1>证据报告 · {{ report.experiment.name }}</h1>
          <p>报告中的每个结论都保留分母、原始回答、平台和引用来源，可从下方证据表逐条复核。</p>
        </div>
        <div class="hero-actions"><el-button><el-icon><Share /></el-icon>分享快照</el-button><el-button type="primary"><el-icon><Download /></el-icon>导出报告</el-button></div>
      </section>

      <QualityStrip :quality="quality" :title="isCalibration ? '连接器校准合同' : '基线研究合同'" />

      <section v-if="isReference" class="source-contract">
        <span><el-icon><Collection /></el-icon></span>
        <div><strong>公开参考案例，不是本系统刚刚发起的实时测评</strong><p>来源 {{ report.measurement_contract.source_repository }} · 采样日期 {{ report.measurement_contract.source_case_date }} · MIT License · 页面保留 20 条结构化回答摘要，完整原文与全部 199 条引用请回看上游 canonical dataset。</p></div>
        <a :href="report.measurement_contract.source_url" target="_blank" rel="noreferrer">查看原始案例 <el-icon><TopRight /></el-icon></a>
      </section>

      <section v-if="isCalibration" class="source-contract calibration-contract">
        <span><el-icon><WarningFilled /></el-icon></span>
        <div><strong>真实网页原生校准，不是完整 GEO 基线</strong><p>DeepSeek 与千问为有效回答；豆包触发人机验证，只计采集失败、不计品牌未命中。下面的百分比均为描述性结果，需按锁定 Prompt 多次复测后才能判断稳定差距。</p></div>
        <span class="calibration-state">{{ report.measurement_contract.valid_samples }} 有效 / {{ report.measurement_contract.failed_samples }} 阻断</span>
      </section>

      <section v-if="report.measurement_contract.limitations?.length" class="limitations-panel">
        <strong>本报告边界</strong><span v-for="item in report.measurement_contract.limitations" :key="item">{{ item }}</span>
      </section>

      <section class="report-summary panel">
        <span class="summary-mark"><el-icon><Aim /></el-icon></span>
        <div><span class="eyebrow">EXECUTIVE SUMMARY</span><h2>核心判断</h2><p>{{ report.summary }}</p></div>
        <button type="button" @click="scrollToEvidence">复核证据 <el-icon><ArrowDown /></el-icon></button>
      </section>

      <section class="panel funnel-panel">
        <header class="panel-header"><div><span class="eyebrow">VISIBILITY FUNNEL</span><h2>{{ funnelTitle }}</h2><p>{{ isCalibration ? '有效率以计划样本为分母；后四项只使用有效回答，失败样本不算品牌未命中。' : '每一步都使用同一批有效样本，避免混用不同分母。' }}</p></div><span class="funnel-base">n={{ report.measurement_contract.valid_samples }}</span></header>
        <div class="funnel-flow">
          <button v-for="(step, index) in funnelSteps" :key="step.key" type="button" class="funnel-step" @click="setEvidenceFilter(step.key)">
            <div class="funnel-label"><span>0{{ index + 1 }}</span><strong>{{ step.label }}</strong></div>
            <div class="funnel-bar"><span :style="{ width: `${step.value || 0}%` }" /></div>
            <div class="funnel-value"><strong>{{ formatRate(step.value) }}</strong><small>{{ step.note }}</small></div>
          </button>
        </div>
      </section>

      <section class="report-grid">
        <article class="panel platform-analysis">
          <header class="panel-header"><div><span class="eyebrow">PLATFORM COMPARISON</span><h2>平台表现</h2></div><span class="legend"><i />品牌提及 <i />{{ isRanking ? 'Top 5 入选' : '明确推荐' }}</span></header>
          <button v-for="item in report.platforms" :key="item.name" type="button" class="analysis-row" @click="filterPlatform(item.name)">
            <span class="analysis-label"><strong>{{ item.name }}</strong><small>{{ item.valid }} 有效<span v-if="item.failed"> · {{ item.failed }} 阻断</span></small></span>
            <span class="dual-bars"><i><b :style="{ width: `${item.mention_rate || 0}%` }" /></i><i><b :style="{ width: `${item.recommendation_rate || 0}%` }" /></i></span>
            <span class="analysis-values"><strong>{{ formatRate(item.mention_rate) }}</strong><small>{{ formatRate(item.recommendation_rate) }}</small></span>
          </button>
        </article>

        <article class="panel competitor-analysis">
          <header class="panel-header"><div><span class="eyebrow">BATTLECARD</span><h2>品牌与竞品</h2></div></header>
          <div class="battle-head"><span>品牌</span><span>提及</span><span>{{ isRanking ? 'Top 5' : '推荐' }}</span><span>{{ isRanking ? 'Top 3' : '引用' }}</span></div>
          <button v-for="item in report.competitors" :key="item.name" type="button" class="battle-row" :class="{ brand: item.is_brand }" @click="scrollToEvidence">
            <span><i>{{ item.name.slice(0, 1) }}</i><strong>{{ item.name }}</strong><em v-if="item.is_brand">本品牌</em></span><b>{{ formatRate(item.mention_rate) }}</b><b>{{ formatRate(item.recommendation_rate) }}</b><b>{{ formatRate(item.citation_rate) }}</b>
          </button>
          <div class="battle-note"><el-icon><TrendCharts /></el-icon><p><strong>最大可追赶空间：</strong>{{ battleNote }}</p></div>
        </article>
      </section>

      <section class="report-grid report-grid-secondary">
        <article class="panel intent-analysis">
          <header class="panel-header"><div><span class="eyebrow">INTENT GAP</span><h2>什么问题最薄弱</h2></div></header>
          <button v-for="item in report.intents" :key="item.intent" type="button" class="intent-row" @click="filterIntent(item.intent)">
            <span><strong>{{ item.intent }}</strong><small>{{ item.samples }} 个样本</small></span>
            <span class="intent-track"><i :style="{ width: `${item.mention_rate || 0}%` }" /></span>
            <b>{{ formatRate(item.mention_rate) }}</b>
            <em>{{ item.gap }}</em>
          </button>
        </article>
        <article class="panel source-analysis">
          <header class="panel-header"><div><span class="eyebrow">SOURCE LANDSCAPE</span><h2>答案引用了谁</h2></div><span class="source-owned">{{ sourceSummary }}</span></header>
          <div v-for="(source, index) in report.source_domains" :key="source.domain" class="source-row">
            <span class="source-rank">0{{ index + 1 }}</span><div><strong>{{ source.domain }}</strong><small>{{ source.brand_owned ? '品牌自有域' : '第三方来源' }}</small></div><span class="source-count"><strong>{{ source.citations }}</strong><small>次引用</small></span>
          </div>
        </article>
      </section>

      <section class="panel report-findings">
        <header class="panel-header"><div><span class="eyebrow">FINDINGS</span><h2>从数据到判断</h2></div><el-button text type="primary" @click="$router.push('/optimization')">转为优化计划 <el-icon><ArrowRight /></el-icon></el-button></header>
        <div class="findings-grid">
          <article v-for="(finding, index) in report.findings" :key="finding.title" :class="`finding-card ${finding.severity}`">
            <span>0{{ index + 1 }}</span><div><strong>{{ finding.title }}</strong><p>{{ finding.detail }}</p><button type="button" @click="scrollToEvidence">{{ finding.evidence }} <el-icon><ArrowRight /></el-icon></button></div>
          </article>
        </div>
      </section>

      <section ref="evidenceSection" class="panel evidence-panel">
        <header class="panel-header evidence-header">
          <div><span class="eyebrow">EVIDENCE LOG</span><h2>回答级证据</h2><p>点击任一行查看{{ isReference ? '结构化摘要、样本编号' : '完整回答' }}、竞品命中和引用链接。</p></div>
          <div class="evidence-controls"><div class="search-box"><el-icon><Search /></el-icon><input v-model="evidenceSearch" aria-label="搜索证据" placeholder="搜索 Prompt 或平台" /></div><button v-if="platformFilter || intentFilter || flagFilter" type="button" @click="clearFilters">清除筛选</button></div>
        </header>
        <div class="active-filters" v-if="platformFilter || intentFilter || flagFilter"><span v-if="platformFilter">平台：{{ platformFilter }}</span><span v-if="intentFilter">意图：{{ intentFilter }}</span><span v-if="flagFilter">条件：{{ flagLabel }}</span></div>
        <div class="evidence-table">
          <div class="evidence-table-head evidence-row"><span>证据</span><span>Prompt</span><span>平台</span><span>品牌</span><span>推荐</span><span>引用</span></div>
          <button v-for="item in visibleEvidence" :key="item.sample_id" type="button" class="evidence-row evidence-item" @click="selectedEvidence = item">
            <span class="evidence-id">{{ item.ref }}</span>
            <span class="evidence-prompt"><strong>{{ item.prompt }}</strong><small>{{ item.intent }} · 第 {{ item.repetition }} 次</small></span>
            <span><strong>{{ item.platform }}</strong><small><DataSourceBadge :source="item.data_source" /></small></span>
            <span v-if="item.status !== 'valid'" class="blocked"><el-icon><WarningFilled /></el-icon>{{ statusLabel(item.status) }}</span>
            <span v-else :class="item.brand_mentioned ? 'yes' : 'no'"><el-icon><component :is="item.brand_mentioned ? 'CircleCheckFilled' : 'CircleCloseFilled'" /></el-icon>{{ item.brand_mentioned ? '提及' : '未提及' }}</span>
            <span v-if="item.status !== 'valid'" class="muted">不适用</span><span v-else :class="item.recommended ? 'yes' : 'no'">{{ item.recommended ? '是' : '否' }}</span>
            <span v-if="item.status !== 'valid'" class="muted">不适用</span><span v-else :class="item.has_citation ? 'yes' : 'muted'">{{ item.has_citation ? `${item.citations.length} 条` : '无' }}</span>
          </button>
        </div>
        <div class="evidence-footer"><span>显示 {{ visibleEvidence.length }} / {{ filteredEvidence.length }} 条匹配证据</span><button v-if="visibleEvidence.length < filteredEvidence.length" type="button" @click="evidenceLimit += 12">加载更多</button></div>
      </section>
    </div>

    <el-drawer v-model="drawerOpen" size="min(560px, 92vw)" :with-header="false" class="evidence-drawer">
      <div v-if="selectedEvidence" class="drawer-content">
        <header class="drawer-head"><div><span class="eyebrow">{{ selectedEvidence.ref }} · {{ isReference ? 'IMPORTED EVIDENCE' : 'RAW EVIDENCE' }}</span><h2>{{ isReference ? '公开样本结构化摘要' : '原始回答证据' }}</h2></div><button type="button" aria-label="关闭证据" @click="selectedEvidence = null"><el-icon><Close /></el-icon></button></header>
        <div class="drawer-source"><DataSourceBadge :source="selectedEvidence.data_source" /><span>{{ selectedEvidence.platform }}</span><span>{{ selectedEvidence.captured_at?.replace('T', ' ') }}</span></div>
        <section class="drawer-section"><span class="eyebrow">PROMPT</span><p class="drawer-prompt">{{ selectedEvidence.prompt }}</p><div class="tag-list"><span>{{ selectedEvidence.intent }}</span><span>第 {{ selectedEvidence.repetition }} 次采样</span><span>{{ selectedEvidence.latency_ms }}ms</span></div></section>
        <section class="drawer-section answer-section"><span class="eyebrow">{{ isReference ? 'NORMALIZED EXCERPT' : 'RAW ANSWER' }}</span><p>{{ selectedEvidence.raw_answer || `本次没有可分析回答：${statusLabel(selectedEvidence.status)}` }}</p></section>
        <section class="drawer-section"><span class="eyebrow">EXTRACTION</span><div class="extraction-grid"><span><small>品牌提及</small><strong :class="selectedEvidence.brand_mentioned ? 'yes' : 'no'">{{ selectedEvidence.status === 'valid' ? (selectedEvidence.brand_mentioned ? '是' : '否') : '不适用' }}</strong></span><span><small>明确推荐</small><strong :class="selectedEvidence.recommended ? 'yes' : 'no'">{{ selectedEvidence.status === 'valid' ? (selectedEvidence.recommended ? '是' : '否') : '不适用' }}</strong></span><span><small>有效引用</small><strong>{{ selectedEvidence.status === 'valid' ? selectedEvidence.citations.length : '不适用' }}</strong></span></div><div class="competitor-tags"><small>竞品命中</small><span v-for="item in selectedEvidence.competitor_mentions" :key="item">{{ item }}</span></div></section>
        <section class="drawer-section"><span class="eyebrow">CITATIONS</span><div v-if="selectedEvidence.citations.length" class="citation-list"><a v-for="citation in selectedEvidence.citations" :key="citation.url" :href="citation.url" target="_blank" rel="noreferrer"><el-icon><Link /></el-icon><span><strong>{{ citation.title }}</strong><small>{{ citation.domain }}</small></span><el-icon><TopRight /></el-icon></a></div><p v-else class="no-citation">该回答没有返回可核验引用。</p></section>
        <div class="drawer-demo-note"><el-icon><WarningFilled /></el-icon>{{ evidenceNote }}</div>
      </div>
    </el-drawer>
  </ViewState>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { geoApi } from '@/api/geo'
import { useAppStore } from '@/stores/app'
import DataSourceBadge from '@/components/DataSourceBadge.vue'
import QualityStrip from '@/components/QualityStrip.vue'
import ViewState from '@/components/ViewState.vue'

const loading = ref(true)
const error = ref('')
const report = ref(null)
const selectedEvidence = ref(null)
const evidenceSection = ref(null)
const platformFilter = ref('')
const intentFilter = ref('')
const flagFilter = ref('')
const evidenceSearch = ref('')
const evidenceLimit = ref(12)
const appStore = useAppStore()

const quality = computed(() => report.value?.measurement_contract || {})
const isRanking = computed(() => report.value?.measurement_contract?.metric_profile === 'ranking')
const isReference = computed(() => report.value?.measurement_contract?.data_source === 'reference_import')
const isCalibration = computed(() => report.value?.measurement_contract?.metric_profile === 'native_calibration')
const funnelTitle = computed(() => isRanking.value ? '从被提及到进入推荐前排' : (isCalibration.value ? '从采集有效到品牌与来源可见' : '从回答出现到成为引用'))
const battleNote = computed(() => isRanking.value
  ? '蔚来提及率虽为 95%，但 Top 3 仅 40%；问界 Top 3 达 70%，领先 30 个百分点。'
  : (isCalibration.value
      ? '当前 2 条有效回答均未自然提及蔚来，但样本量不足，先补齐豆包并完成多题重复采样，再判断是否形成稳定可见性差距。'
      : '品类发现层与智答云相差 16.6pt；品牌引用率则领先声量罗盘 6.3pt。'))
const sourceSummary = computed(() => isRanking.value
  ? '共 199 次引用'
  : `可见引用 ${report.value?.source_domains?.reduce((sum, item) => sum + item.citations, 0) || 0} 次`)
const evidenceNote = computed(() => {
  if (isReference.value) return '此条来自公开参考案例，页面保存结构化摘要；请通过引用中的 GitHub 链接复核完整原文。它不代表平台当前回答。'
  if (isCalibration.value) return selectedEvidence.value?.status === 'valid'
    ? '此条来自真实消费端 AI 网页；校准样本只用于验证采集与分析链路，不代表稳定排名。'
    : '该平台触发访问挑战，失败样本不会被解释为品牌未提及，也不会由 API 数据替代。'
  return '此条为演示样本，仅用于展示证据链和报告交互，不代表真实平台当前回答。'
})
const drawerOpen = computed({ get: () => Boolean(selectedEvidence.value), set: value => { if (!value) selectedEvidence.value = null } })
const funnelSteps = computed(() => {
  const funnel = report.value?.funnel || {}
  if (isRanking.value) return [
    { key: 'answer', label: '有效回答', value: funnel.answer_coverage, note: '20 / 20 个样本' },
    { key: 'source', label: '包含来源', value: funnel.source_visibility, note: '共 199 次引用' },
    { key: 'mention', label: '品牌提及', value: funnel.brand_mention, note: '19 / 20 个样本' },
    { key: 'recommendation', label: 'Top 5 入选', value: funnel.recommendation, note: '17 / 20 个样本' },
    { key: 'answer', label: 'Top 3 入选', value: funnel.brand_citation, note: '8 / 20 个样本' }
  ]
  if (isCalibration.value) return [
    { key: 'answer', label: '有效回答', value: funnel.answer_coverage, note: `${report.value.measurement_contract.valid_samples} / ${report.value.measurement_contract.planned_samples} 个计划样本` },
    { key: 'source', label: '观察到搜索', value: funnel.source_visibility, note: '只统计有效回答' },
    { key: 'mention', label: '品牌提及', value: funnel.brand_mention, note: '失败样本已排除' },
    { key: 'recommendation', label: '明确推荐', value: funnel.recommendation, note: '失败样本已排除' },
    { key: 'citation', label: '可见引用', value: funnel.brand_citation, note: '回答级可核验链接' }
  ]
  return [
    { key: 'answer', label: '有效回答', value: funnel.answer_coverage, note: '有效样本分母' },
    { key: 'source', label: '来源可见', value: funnel.source_visibility, note: '回答包含来源' },
    { key: 'mention', label: '品牌提及', value: funnel.brand_mention, note: '完整品牌名命中' },
    { key: 'recommendation', label: '明确推荐', value: funnel.recommendation, note: '出现选择建议' },
    { key: 'citation', label: '品牌引用', value: funnel.brand_citation, note: '存在可核验引用' }
  ]
})
const formatRate = value => value === null || value === undefined ? '—' : `${value}%`
const statusLabel = status => ({ challenge_required: '人机验证', auth_required: '需要登录', rate_limited: '平台限流', answer_timeout: '回答超时', parser_failure: '解析失败', search_not_available: '搜索不可用' }[status] || status || '未知状态')
const flagLabel = computed(() => ({ mention: '品牌已提及', recommendation: isRanking.value ? 'Top 5 入选' : '明确推荐', citation: '存在引用', source: '存在引用' }[flagFilter.value] || '全部'))
const filteredEvidence = computed(() => (report.value?.evidence || []).filter(item => {
  const query = evidenceSearch.value.trim().toLowerCase()
  const matchesQuery = !query || `${item.prompt}${item.platform}${item.intent}`.toLowerCase().includes(query)
  const matchesPlatform = !platformFilter.value || item.platform === platformFilter.value
  const matchesIntent = !intentFilter.value || item.intent === intentFilter.value
  const matchesFlag = !flagFilter.value || flagFilter.value === 'answer' || (flagFilter.value === 'mention' && item.brand_mentioned) || (flagFilter.value === 'recommendation' && item.recommended) || (['citation', 'source'].includes(flagFilter.value) && item.has_citation)
  return matchesQuery && matchesPlatform && matchesIntent && matchesFlag
}))
const visibleEvidence = computed(() => filteredEvidence.value.slice(0, evidenceLimit.value))

watch([platformFilter, intentFilter, flagFilter, evidenceSearch], () => { evidenceLimit.value = 12 })

async function loadData() {
  loading.value = true
  error.value = ''
  try {
    const context = await appStore.initProjects()
    report.value = await geoApi.report(context.experiment_id)
  } catch (e) {
    error.value = e.response?.data?.detail || '无法读取证据报告'
  } finally {
    loading.value = false
  }
}

function scrollToEvidence() { evidenceSection.value?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }
function filterPlatform(name) { platformFilter.value = name; scrollToEvidence() }
function filterIntent(name) { intentFilter.value = name; scrollToEvidence() }
function setEvidenceFilter(flag) { flagFilter.value = flag; scrollToEvidence() }
function clearFilters() { platformFilter.value = ''; intentFilter.value = ''; flagFilter.value = ''; evidenceSearch.value = '' }

onMounted(loadData)
</script>

<style scoped>
.source-contract { display: grid; grid-template-columns: 38px 1fr auto; gap: 12px; align-items: center; padding: 14px; color: #4d617a; background: #f0f4f8; border: 1px solid #d4deea; border-radius: 10px; }.source-contract > span { width: 34px; height: 34px; display: grid; place-items: center; color: #587396; background: #e0e8f2; border-radius: 8px; }.source-contract p { margin-top: 4px; color: #687b8d; font-size: 10px; line-height: 1.55; }.source-contract a { display: flex; align-items: center; gap: 5px; color: #486887; text-decoration: none; font-size: 10px; white-space: nowrap; }
.calibration-contract { color: #72532b; background: #fff9ef; border-color: #ecd7b5; }.calibration-contract p { color: #72532b; }.calibration-contract > span { color: #8d5a14; background: #f8e8cc; }.calibration-state { width: auto !important; height: auto !important; padding: 6px 9px; white-space: nowrap; font-size: 10px; font-weight: 700; }.limitations-panel { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; padding: 10px 12px; border: 1px solid var(--border); border-radius: 9px; background: #fafbfa; color: var(--text-muted); font-size: 10px; }.limitations-panel strong { color: var(--text); margin-right: 3px; }.limitations-panel span { padding: 4px 7px; border-radius: 6px; background: #f0f2f1; }
.report-summary { display: grid; grid-template-columns: 42px 1fr auto; gap: 14px; align-items: center; border-left: 3px solid var(--teal); }.summary-mark { width: 38px; height: 38px; display: grid; place-items: center; border-radius: 10px; background: var(--teal-soft); color: var(--teal); font-size: 19px; }.report-summary h2 { margin: 4px 0; font-size: 18px; }.report-summary p { color: var(--text-muted); line-height: 1.58; }.report-summary button { border: 0; background: none; color: var(--teal); display: flex; align-items: center; gap: 5px; cursor: pointer; }
.funnel-panel .panel-header p { color: var(--text-muted); margin-top: 4px; font-size: 11px; }.funnel-base { color: var(--text-faint); font-size: 11px; }.funnel-flow { display: grid; grid-template-columns: repeat(5, 1fr); gap: 0; border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }.funnel-step { display: grid; gap: 12px; padding: 15px; border: 0; border-right: 1px solid var(--border); background: #fff; color: inherit; text-align: left; cursor: pointer; }.funnel-step:last-child { border-right: 0; }.funnel-step:hover { background: #f7faf9; }.funnel-label { display: flex; gap: 7px; color: var(--text-muted); font-size: 11px; }.funnel-label span { color: var(--teal); font-weight: 700; }.funnel-bar { height: 5px; border-radius: 9px; background: #edf0ef; overflow: hidden; }.funnel-bar span { display: block; height: 100%; border-radius: inherit; background: var(--teal); }.funnel-value { display: grid; gap: 4px; }.funnel-value strong { font-size: 22px; }.funnel-value small { color: var(--text-faint); font-size: 10px; }
.report-grid { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(360px, .85fr); gap: 16px; }.report-grid-secondary { grid-template-columns: minmax(0, 1.3fr) minmax(300px, .7fr); }.legend { color: var(--text-faint); font-size: 10px; display: flex; align-items: center; gap: 5px; }.legend i { width: 8px; height: 3px; background: var(--teal); }.legend i:nth-child(2) { background: #8eabb3; }
.analysis-row { display: grid; grid-template-columns: 130px 1fr 56px; gap: 14px; align-items: center; width: 100%; border: 0; border-top: 1px solid var(--border-soft); background: transparent; color: inherit; padding: 14px 0; text-align: left; cursor: pointer; }.analysis-label { display: grid; gap: 4px; }.analysis-label small { color: var(--text-faint); font-size: 10px; }.dual-bars { display: grid; gap: 5px; }.dual-bars > i { height: 5px; border-radius: 8px; background: #edf0ef; overflow: hidden; }.dual-bars b { display: block; height: 100%; background: var(--teal); }.dual-bars i:nth-child(2) b { background: #8eabb3; }.analysis-values { display: grid; text-align: right; gap: 4px; }.analysis-values small { color: var(--text-muted); }
.battle-head, .battle-row { display: grid; grid-template-columns: 1.4fr repeat(3, .6fr); gap: 8px; align-items: center; }.battle-head { color: var(--text-faint); font-size: 10px; text-transform: uppercase; padding: 7px 0; }.battle-row { width: 100%; border: 0; border-top: 1px solid var(--border-soft); background: transparent; padding: 12px 0; color: inherit; text-align: right; cursor: pointer; }.battle-row > span { display: flex; align-items: center; gap: 7px; text-align: left; }.battle-row > span i { width: 26px; height: 26px; border-radius: 7px; background: #e8eeef; display: grid; place-items: center; font-style: normal; }.battle-row em { font-style: normal; color: var(--teal); font-size: 9px; background: var(--teal-soft); border-radius: 999px; padding: 2px 5px; }.battle-row.brand { color: var(--teal-dark); background: #f5faf8; }.battle-note { display: flex; gap: 8px; margin-top: 12px; padding: 10px; color: #5c5966; background: #f5f4f8; border-radius: 8px; font-size: 11px; line-height: 1.5; }
.intent-row { display: grid; grid-template-columns: 115px 1fr 52px minmax(160px, .9fr); gap: 12px; align-items: center; width: 100%; border: 0; border-top: 1px solid var(--border-soft); background: none; color: inherit; padding: 12px 0; text-align: left; cursor: pointer; }.intent-row > span:first-child { display: grid; gap: 3px; }.intent-row small { color: var(--text-faint); }.intent-track { height: 5px; border-radius: 9px; background: #edf0ef; overflow: hidden; }.intent-track i { display: block; height: 100%; background: var(--teal); }.intent-row em { font-style: normal; color: var(--text-muted); font-size: 11px; }.source-owned { color: #9a6114; background: var(--amber-soft); border-radius: 999px; padding: 4px 7px; font-size: 10px; }.source-row { display: grid; grid-template-columns: 26px 1fr auto; gap: 9px; align-items: center; padding: 12px 0; border-top: 1px solid var(--border-soft); }.source-rank { color: var(--text-faint); font-size: 10px; }.source-row > div, .source-count { display: grid; gap: 3px; }.source-row small { color: var(--text-faint); font-size: 10px; }.source-count { text-align: right; }
.findings-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }.finding-card { display: grid; grid-template-columns: 28px 1fr; gap: 10px; padding: 14px; background: #f8f9f8; border: 1px solid var(--border-soft); border-radius: 9px; }.finding-card > span { color: var(--amber); font-size: 10px; font-weight: 700; }.finding-card.high > span { color: var(--red); }.finding-card.opportunity > span { color: var(--teal); }.finding-card > div { display: grid; gap: 6px; }.finding-card p { color: var(--text-muted); line-height: 1.5; }.finding-card button { display: flex; align-items: center; gap: 4px; width: fit-content; border: 0; background: none; color: var(--teal); padding: 0; cursor: pointer; font-size: 10px; }
.evidence-header p { margin-top: 5px; color: var(--text-muted); font-size: 11px; }.evidence-controls { display: flex; align-items: center; gap: 8px; }.search-box { width: 250px; display: flex; align-items: center; gap: 7px; border: 1px solid var(--border); border-radius: 8px; padding: 7px 9px; }.search-box input { min-width: 0; width: 100%; border: 0; outline: 0; font: inherit; }.evidence-controls > button { border: 0; background: none; color: var(--teal); cursor: pointer; }.active-filters { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }.active-filters span { padding: 4px 7px; background: var(--teal-soft); color: var(--teal-dark); border-radius: 6px; font-size: 10px; }.evidence-row { display: grid; grid-template-columns: 52px minmax(280px, 2fr) minmax(130px, .8fr) 75px 65px 60px; gap: 12px; align-items: center; }.evidence-table-head { color: var(--text-faint); font-size: 10px; text-transform: uppercase; padding: 8px 0; }.evidence-item { width: 100%; border: 0; border-top: 1px solid var(--border-soft); background: transparent; color: inherit; padding: 13px 0; text-align: left; cursor: pointer; }.evidence-item:hover { background: #f8faf9; }.evidence-id { color: var(--teal); font-weight: 700; font-size: 11px; }.evidence-prompt, .evidence-item > span:nth-child(3) { display: grid; gap: 5px; }.evidence-prompt small, .evidence-item > span:nth-child(3) > small { color: var(--text-faint); font-size: 10px; }.evidence-item .yes { color: var(--teal); }.evidence-item .no { color: var(--red); }.evidence-item .muted { color: var(--text-faint); }.evidence-item > span:nth-child(n+4) { display: flex; align-items: center; gap: 4px; font-size: 11px; }.evidence-footer { display: flex; justify-content: space-between; align-items: center; padding-top: 14px; color: var(--text-faint); font-size: 10px; }.evidence-footer button { border: 0; background: none; color: var(--teal); cursor: pointer; }
.evidence-item .blocked { color: #8d5a14; }
.drawer-content { padding: 4px 6px 24px; color: var(--text); }.drawer-head { display: flex; align-items: center; justify-content: space-between; padding: 4px 0 18px; border-bottom: 1px solid var(--border); }.drawer-head h2 { margin-top: 5px; }.drawer-head button { border: 0; background: #eff2f1; border-radius: 8px; width: 32px; height: 32px; cursor: pointer; }.drawer-source { display: flex; align-items: center; gap: 8px; color: var(--text-muted); font-size: 11px; padding: 13px 0; }.drawer-source span:last-child { margin-left: auto; }.drawer-section { padding: 17px 0; border-top: 1px solid var(--border-soft); }.drawer-section:first-of-type { border-top: 0; }.drawer-prompt { font-size: 17px; font-weight: 650; line-height: 1.55; margin: 8px 0 11px; }.tag-list { display: flex; flex-wrap: wrap; gap: 6px; }.tag-list span, .competitor-tags span { background: #edf2f1; color: var(--text-muted); border-radius: 6px; padding: 4px 7px; font-size: 10px; }.answer-section p { margin-top: 9px; padding: 14px; background: #f6f7f5; border-left: 2px solid var(--teal); border-radius: 0 8px 8px 0; line-height: 1.8; }.extraction-grid { display: grid; grid-template-columns: repeat(3, 1fr); margin-top: 10px; border: 1px solid var(--border); border-radius: 8px; }.extraction-grid > span { display: grid; gap: 5px; padding: 11px; border-right: 1px solid var(--border); }.extraction-grid > span:last-child { border: 0; }.extraction-grid small { color: var(--text-faint); }.extraction-grid .yes { color: var(--teal); }.extraction-grid .no { color: var(--red); }.competitor-tags { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 12px; }.competitor-tags small { color: var(--text-faint); margin-right: 3px; }.citation-list { display: grid; margin-top: 9px; }.citation-list a { display: grid; grid-template-columns: 24px 1fr auto; gap: 8px; align-items: center; padding: 10px; border: 1px solid var(--border); border-radius: 8px; color: var(--text); text-decoration: none; }.citation-list a > span { display: grid; gap: 4px; }.citation-list small { color: var(--text-faint); }.no-citation { margin-top: 9px; color: var(--text-faint); }.drawer-demo-note { display: flex; gap: 8px; padding: 11px; background: var(--amber-soft); color: #72532b; border-radius: 8px; font-size: 11px; line-height: 1.5; }
@media (max-width: 1100px) { .report-grid, .report-grid-secondary { grid-template-columns: 1fr; }.funnel-flow { grid-template-columns: repeat(3, 1fr); }.funnel-step { border-bottom: 1px solid var(--border); }.funnel-step:nth-child(3) { border-right: 0; } }
@media (max-width: 760px) { .source-contract { grid-template-columns: 34px 1fr; }.source-contract a { grid-column: 2; }.report-summary { grid-template-columns: 38px 1fr; }.report-summary button { grid-column: 2; }.funnel-flow { grid-template-columns: 1fr; }.funnel-step { grid-template-columns: 110px 1fr 80px; align-items: center; border-right: 0; }.funnel-bar { order: 2; }.funnel-value { order: 3; text-align: right; }.findings-grid { grid-template-columns: 1fr; }.evidence-controls { width: 100%; }.search-box { flex: 1; width: auto; }.evidence-table-head { display: none; }.evidence-row { grid-template-columns: 48px 1fr auto; }.evidence-prompt { grid-column: 2 / -1; }.evidence-item > span:nth-child(3) { grid-column: 2; }.evidence-item > span:nth-child(4) { grid-column: 3; grid-row: 2; }.evidence-item > span:nth-child(5), .evidence-item > span:nth-child(6) { display: none; }.evidence-header { flex-wrap: wrap; }.intent-row { grid-template-columns: 100px 1fr 48px; }.intent-row em { grid-column: 1 / -1; }.drawer-source { flex-wrap: wrap; }.drawer-source span:last-child { width: 100%; margin-left: 0; }.extraction-grid { grid-template-columns: 1fr; }.extraction-grid > span { border-right: 0; border-bottom: 1px solid var(--border); }.extraction-grid > span:last-child { border-bottom: 0; } }
</style>

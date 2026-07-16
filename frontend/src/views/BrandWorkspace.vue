<template>
  <ViewState :loading="loading" :error="error" @retry="loadData">
    <div v-if="workspace" class="page-stack research-workspace">
      <section class="page-hero compact-hero">
        <div>
          <div class="hero-meta"><span>BRAND RESEARCH CORE</span><DataSourceBadge :source="workspace.data_source" /></div>
          <h1>品牌与信源研究</h1>
          <p>先完成官网、独立研究、专业媒体与用户渠道取证，再生成问题和启动 AI 采样。</p>
        </div>
        <div class="hero-state" :class="workspace.research_gate.research_complete ? 'ready' : 'blocked'">
          <span>{{ workspace.research_gate.research_complete ? '研究基线完成' : '研究未完成' }}</span>
          <strong>{{ workspace.research_gate.ai_sampling_allowed ? 'AI 采样可启动' : 'AI 采样已暂停' }}</strong>
        </div>
      </section>

      <section class="workspace-summary panel">
        <div class="brand-avatar">{{ workspace.brand.name.slice(0, 1) }}</div>
        <div class="workspace-brand">
          <span class="eyebrow">{{ workspace.research_run?.version || 'RESEARCH NOT STARTED' }}</span>
          <h2>{{ workspace.brand.name }}</h2>
          <p>{{ workspace.brand.description }}</p>
          <div class="tag-list"><span v-for="alias in workspace.brand.aliases" :key="alias">{{ alias }}</span></div>
        </div>
        <div class="readiness-score">
          <div class="score-ring" :style="{ '--score': `${workspace.fact_readiness * 3.6}deg` }"><span>{{ workspace.fact_readiness }}<small>%</small></span></div>
          <div><strong>事实审查通过率</strong><small>{{ workspace.facts.length }} 条事实候选</small></div>
        </div>
      </section>

      <section class="gate-panel panel">
        <div class="gate-intro">
          <span class="eyebrow">RESEARCH GATE</span>
          <h2>研究闸门</h2>
          <p>研究完成不等于自动投放。当前 Prompt Set 为候选状态，需人工审查并发布后才允许网页端 AI 采样。</p>
        </div>
        <div class="gate-checks">
          <span v-for="check in workspace.research_gate.checks" :key="check.key" :class="{ pass: check.passed }">
            <i />{{ check.label }} {{ check.value }}/{{ check.required }}
          </span>
        </div>
        <div class="gate-blocker"><strong>当前阻断</strong><span>{{ workspace.research_gate.blockers.join('；') || '无' }}</span></div>
      </section>

      <section class="coverage-grid">
        <article v-for="item in workspace.research_coverage" :key="item.label" class="coverage-card">
          <span>{{ item.label }}</span><strong>{{ item.value }}</strong><small>{{ item.note }}</small>
        </article>
      </section>

      <section class="research-grid">
        <article class="panel source-layer-panel">
          <header class="panel-header"><div><span class="eyebrow">SOURCE LAYERS</span><h2>四层信源覆盖</h2></div><span class="status-pill">{{ reachableSourceCount }} 条可访问</span></header>
          <div class="layer-list">
            <div v-for="layer in workspace.source_layers" :key="layer.key"><span>{{ layer.label }}</span><strong>{{ layer.count }}</strong><i><b :style="{ width: `${Math.min(layer.count / Math.max(reachableSourceCount, 1) * 100 * 2.4, 100)}%` }" /></i></div>
          </div>
        </article>
        <article class="panel gap-panel">
          <header class="panel-header"><div><span class="eyebrow">RESEARCH GAPS</span><h2>已知缺口</h2></div><span class="status-pill warning">不隐藏失败</span></header>
          <div class="gap-list">
            <div v-for="gap in workspace.research_gaps" :key="gap.title"><el-icon><Warning /></el-icon><div><strong>{{ gap.title }}</strong><p>{{ gap.detail }}</p></div></div>
          </div>
        </article>
      </section>

      <section class="panel source-panel">
        <header class="panel-header"><div><span class="eyebrow">SOURCE LEDGER</span><h2>来源台账</h2><p>“可访问”只表示本轮能抓取并记录，不等于平台已引用，也不等于品牌主张已被第三方证明。</p></div></header>
        <div class="source-table">
          <div class="source-head"><span>来源</span><span>层级 / 类型</span><span>状态</span><span>采集证据</span></div>
          <div v-for="source in workspace.sources" :key="source.source_key" class="source-row">
            <div class="source-identity"><a :href="source.url" target="_blank" rel="noreferrer"><el-icon><Link /></el-icon>{{ source.title }}</a><small>{{ source.publisher }} · {{ source.source_key }}</small></div>
            <div class="source-kind"><span>{{ tierLabel(source.source_tier) }}</span><small>{{ source.source_type }}</small></div>
            <span class="status-pill" :class="source.status === 'reachable' ? 'success' : 'warning'">{{ sourceStatus(source.status) }}</span>
            <p>{{ source.evidence_excerpt }}</p>
          </div>
        </div>
      </section>

      <section class="panel fact-ledger">
        <header class="panel-header"><div><span class="eyebrow">FACT LEDGER</span><h2>事实与主张台账</h2><p>每条事实绑定来源、置信度和有效日期；行业背景不会被外推为蔚来单品牌结论。</p></div></header>
        <div class="fact-grid">
          <article v-for="fact in workspace.facts" :key="fact.fact_key">
            <div class="fact-meta"><span>{{ categoryLabel(fact.category) }}</span><b>{{ fact.confidence }}%</b></div>
            <h3>{{ fact.subject }} · {{ fact.predicate }}</h3>
            <strong class="fact-value">{{ fact.value }}</strong>
            <p>{{ fact.evidence_summary }}</p>
            <footer><span>{{ fact.status === 'approved' ? '有来源' : fact.status }}</span><span>{{ fact.source_ids.length }} 个来源</span><span v-if="fact.valid_at">有效日 {{ shortDate(fact.valid_at) }}</span></footer>
          </article>
        </div>
      </section>

      <section class="research-grid bottom-grid">
        <article class="panel demand-panel">
          <header class="panel-header"><div><span class="eyebrow">DEMAND LANGUAGE</span><h2>用户问题与需求信号</h2><p>保留渠道和用户语言，作为问题生成依据，不把社区观点写成产品事实。</p></div></header>
          <div class="demand-list">
            <div v-for="signal in workspace.demand_signals" :key="signal.signal_key">
              <span class="signal-strength">S{{ signal.strength }}</span>
              <div><small>{{ signal.channel }} · {{ signal.theme }}</small><strong>{{ signal.user_language }}</strong><p>{{ signal.evidence_excerpt }}</p></div>
              <span class="status-pill success">{{ signal.status === 'confirmed' ? '已确认' : signal.status }}</span>
            </div>
          </div>
        </article>

        <article class="panel competitor-panel">
          <header class="panel-header"><div><span class="eyebrow">COMPETITOR EVIDENCE</span><h2>竞品发现与审查</h2><p>区分预设、搜索发现和待复核关系，不把名单导入当成竞品确认。</p></div></header>
          <div class="competitor-list">
            <div v-for="item in workspace.competitor_evidence" :key="item.name">
              <div class="competitor-title"><strong>{{ item.name }}</strong><span class="status-pill" :class="item.review_status === 'confirmed' ? 'success' : 'warning'">{{ item.review_status === 'confirmed' ? '已确认' : '待复核' }}</span></div>
              <p>{{ item.rationale }}</p>
              <footer><span>{{ item.origin }}</span><span>{{ relationLabel(item.relationship) }}</span><span>{{ item.evidence_source_ids.length }} 个证据来源</span></footer>
            </div>
          </div>
        </article>
      </section>
    </div>
  </ViewState>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { geoApi } from '@/api/geo'
import { useAppStore } from '@/stores/app'
import DataSourceBadge from '@/components/DataSourceBadge.vue'
import ViewState from '@/components/ViewState.vue'

const loading = ref(true)
const error = ref('')
const workspace = ref(null)
const appStore = useAppStore()

const reachableSourceCount = computed(() => workspace.value?.sources.filter(item => item.status === 'reachable').length || 0)

const tierLabel = tier => ({ official: '一手官方', authoritative: '独立研究', media: '专业媒体', community: '社区/视频', unclassified: '未分类' }[tier] || tier)
const sourceStatus = status => ({ reachable: '可访问', restricted: '受限', unreachable: '不可访问', declared: '仅声明' }[status] || status)
const categoryLabel = category => ({ company: '公司事实', network: '补能网络', service: '服务事实', product: '产品事实', industry_context: '行业背景' }[category] || category)
const relationLabel = relation => ({ direct: '直接竞品', indirect: '间接替代' }[relation] || relation)
const shortDate = value => value?.slice(0, 10)

async function loadData() {
  loading.value = true
  error.value = ''
  try {
    const context = await appStore.initProjects()
    workspace.value = await geoApi.workspace(context.brand_id)
  } catch (e) {
    error.value = e.response?.data?.detail || '无法读取品牌研究工作区'
  } finally {
    loading.value = false
  }
}

onMounted(loadData)
</script>

<style scoped>
.research-workspace { min-width: 0; }.hero-state { display: grid; gap: 5px; min-width: 170px; padding: 12px 14px; border: 1px solid #ead9bd; background: var(--amber-soft); border-radius: 10px; color: #77531e; }.hero-state span { font-size: 11px; }.hero-state strong { font-size: 13px; }.hero-state.ready { color: var(--teal-dark); background: var(--teal-soft); border-color: #c8dfd9; }
.workspace-summary { display: grid; grid-template-columns: 70px minmax(0, 1fr) auto; gap: 18px; align-items: center; padding: 22px; }.brand-avatar { width: 64px; height: 64px; border-radius: 16px; display: grid; place-items: center; color: #fff; background: var(--navy); font-size: 25px; font-weight: 750; }.workspace-brand h2 { margin: 4px 0 6px; font-size: 23px; }.workspace-brand p { color: var(--text-muted); line-height: 1.5; }.tag-list { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }.tag-list span { padding: 4px 8px; border-radius: 999px; background: #edf5f3; color: var(--teal-dark); font-size: 11px; }.readiness-score { display: flex; align-items: center; gap: 12px; padding-left: 22px; border-left: 1px solid var(--border); }.readiness-score > div:last-child { display: grid; gap: 4px; }.readiness-score small { color: var(--text-muted); }.score-ring { width: 58px; height: 58px; padding: 5px; border-radius: 50%; background: conic-gradient(var(--teal) var(--score), #e7edeb 0); }.score-ring > span { width: 100%; height: 100%; border-radius: 50%; background: #fff; display: grid; place-items: center; font-size: 18px; font-weight: 700; }.score-ring small { font-size: 10px; }
.gate-panel { display: grid; grid-template-columns: minmax(210px, .8fr) minmax(360px, 1.5fr) minmax(170px, .55fr); gap: 22px; align-items: center; border-left: 4px solid var(--teal); }.gate-intro h2 { margin: 4px 0 6px; font-size: 18px; }.gate-intro p { color: var(--text-muted); font-size: 12px; line-height: 1.55; }.gate-checks { display: flex; flex-wrap: wrap; gap: 7px; }.gate-checks span { display: inline-flex; align-items: center; gap: 6px; padding: 6px 8px; border-radius: 7px; color: #8b5f22; background: var(--amber-soft); font-size: 11px; }.gate-checks span.pass { color: var(--teal-dark); background: var(--teal-soft); }.gate-checks i { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }.gate-blocker { display: grid; gap: 5px; padding-left: 18px; border-left: 1px solid var(--border); }.gate-blocker span { color: #8b5f22; font-size: 11px; line-height: 1.45; }
.coverage-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }.coverage-card { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 15px; display: grid; grid-template-columns: 1fr auto; gap: 6px; }.coverage-card span { color: var(--text-muted); font-size: 12px; }.coverage-card strong { font-size: 21px; }.coverage-card small { grid-column: 1 / -1; color: var(--text-faint); }
.research-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start; }.status-pill { display: inline-flex; width: fit-content; white-space: nowrap; padding: 4px 7px; border-radius: 999px; background: #edf1f0; color: var(--text-muted); font-size: 10px; }.status-pill.success { color: var(--teal-dark); background: var(--teal-soft); }.status-pill.warning { color: #8b5f22; background: var(--amber-soft); }.layer-list { display: grid; gap: 14px; }.layer-list > div { display: grid; grid-template-columns: 1fr auto; gap: 7px; font-size: 12px; }.layer-list i { grid-column: 1 / -1; height: 6px; border-radius: 5px; background: #edf1ef; overflow: hidden; }.layer-list b { display: block; height: 100%; background: var(--teal); border-radius: inherit; }.gap-list { display: grid; gap: 10px; }.gap-list > div { display: flex; gap: 10px; padding: 11px; border: 1px solid #ead9bd; border-radius: 8px; background: var(--amber-soft); color: #6b512e; }.gap-list .el-icon { margin-top: 2px; flex: 0 0 auto; }.gap-list p { margin-top: 4px; font-size: 11px; line-height: 1.45; }
.panel-header p { margin-top: 5px; color: var(--text-muted); font-size: 12px; line-height: 1.5; }.source-table { min-width: 0; }.source-head, .source-row { display: grid; grid-template-columns: minmax(220px, 1.1fr) 140px 74px minmax(280px, 1.5fr); gap: 14px; align-items: start; }.source-head { padding: 0 0 10px; color: var(--text-faint); font-size: 10px; text-transform: uppercase; border-bottom: 1px solid var(--border); }.source-row { padding: 13px 0; border-bottom: 1px solid var(--border-soft); }.source-identity, .source-kind { display: grid; gap: 4px; min-width: 0; }.source-identity a { display: flex; align-items: center; gap: 6px; min-width: 0; color: var(--teal-dark); font-weight: 650; text-decoration: none; line-height: 1.4; }.source-identity small, .source-kind small { color: var(--text-faint); overflow-wrap: anywhere; }.source-kind span { font-size: 12px; }.source-row > p { color: var(--text-muted); font-size: 11px; line-height: 1.55; }
.fact-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }.fact-grid article { min-width: 0; display: grid; align-content: start; gap: 8px; padding: 14px; border: 1px solid var(--border-soft); border-radius: 9px; background: #fbfcfc; }.fact-meta { display: flex; justify-content: space-between; color: var(--text-faint); font-size: 10px; }.fact-meta b { color: var(--teal); }.fact-grid h3 { font-size: 12px; line-height: 1.45; }.fact-value { color: var(--navy); font-size: 15px; line-height: 1.35; }.fact-grid p { color: var(--text-muted); font-size: 11px; line-height: 1.5; }.fact-grid footer, .competitor-list footer { display: flex; flex-wrap: wrap; gap: 6px; margin-top: auto; }.fact-grid footer span, .competitor-list footer span { padding: 3px 6px; border-radius: 5px; background: #edf2f1; color: var(--text-faint); font-size: 9px; }
.bottom-grid { grid-template-columns: 1.15fr .85fr; }.demand-list, .competitor-list { display: grid; }.demand-list > div { display: grid; grid-template-columns: 34px minmax(0, 1fr) auto; gap: 10px; align-items: start; padding: 13px 0; border-top: 1px solid var(--border-soft); }.signal-strength { display: grid; place-items: center; width: 30px; height: 30px; border-radius: 8px; background: var(--navy); color: #fff; font-size: 10px; font-weight: 700; }.demand-list > div > div { display: grid; gap: 4px; }.demand-list small { color: var(--teal-dark); }.demand-list strong { line-height: 1.45; }.demand-list p, .competitor-list p { color: var(--text-muted); font-size: 11px; line-height: 1.5; }.competitor-list > div { padding: 13px 0; border-top: 1px solid var(--border-soft); }.competitor-title { display: flex; justify-content: space-between; gap: 8px; margin-bottom: 6px; }.competitor-list footer { margin-top: 8px; }
@media (max-width: 1100px) { .gate-panel { grid-template-columns: 1fr 1.4fr; }.gate-blocker { grid-column: 1 / -1; border-left: 0; border-top: 1px solid var(--border); padding: 12px 0 0; }.fact-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }.source-head, .source-row { grid-template-columns: minmax(210px, 1fr) 125px 70px minmax(220px, 1.2fr); } }
@media (max-width: 820px) { .page-hero { align-items: start; }.workspace-summary { grid-template-columns: 58px minmax(0, 1fr); }.brand-avatar { width: 54px; height: 54px; }.readiness-score { grid-column: 1 / -1; border-left: 0; border-top: 1px solid var(--border); padding: 14px 0 0; }.gate-panel, .research-grid, .bottom-grid { grid-template-columns: 1fr; }.gate-checks { align-content: start; }.coverage-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }.source-head { display: none; }.source-row { grid-template-columns: minmax(0, 1fr) auto; }.source-kind { grid-column: 1; }.source-row > p { grid-column: 1 / -1; }.source-row > .status-pill { grid-column: 2; grid-row: 1; }.fact-grid { grid-template-columns: 1fr; } }
@media (max-width: 520px) { .hero-state { width: 100%; }.workspace-summary { padding: 16px; }.coverage-grid { grid-template-columns: 1fr 1fr; gap: 8px; }.coverage-card { padding: 11px; }.gate-panel { padding: 16px; }.demand-list > div { grid-template-columns: 32px minmax(0, 1fr); }.demand-list > div > .status-pill { grid-column: 2; }.source-row { padding: 14px 0; } }
</style>

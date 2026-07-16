<template>
  <ViewState :loading="loading" :error="error" @retry="loadData">
    <div v-if="overview" class="page-stack dashboard-page">
      <template v-if="overview.research_mode">
        <section class="page-hero compact-hero research-hero">
          <div>
            <div class="hero-meta"><span>RESEARCH FIRST</span><DataSourceBadge :source="overview.data_source" /></div>
            <h1>{{ overview.brand.name }} · 前置研究基线</h1>
            <p>官网与公开信源研究已经先行完成；AI 平台采样仍由人工发布闸门暂停。</p>
          </div>
          <div class="hero-actions"><el-button @click="$router.push('/workspace')">查看全部信源</el-button><el-button type="primary" @click="$router.push('/prompts')">审查问题基线 <el-icon><ArrowRight /></el-icon></el-button></div>
        </section>

        <section class="research-status panel">
          <div><span class="eyebrow">{{ overview.research_run.version }}</span><h2>{{ overview.research_run.name }}</h2><p>完成于 {{ overview.research_run.completed_at?.slice(0, 16).replace('T', ' ') }}</p></div>
          <span class="gate-state">研究完成</span>
          <span class="gate-state blocked">AI 采样暂停</span>
          <p class="gate-copy">{{ overview.research_gate.blockers.join('；') }}</p>
        </section>

        <section class="metric-grid" aria-label="前置研究覆盖">
          <button v-for="metric in overview.coverage" :key="metric.label" class="metric-card-v1" type="button" @click="$router.push(metric.label === '问题候选' ? '/prompts' : '/workspace')">
            <div class="metric-card-head"><span>{{ metric.label }}</span><el-icon><TopRight /></el-icon></div>
            <div class="metric-value">{{ metric.value }}</div><p>{{ metric.detail }}</p>
          </button>
        </section>

        <section class="research-next panel">
          <header class="panel-header"><div><span class="eyebrow">NEXT REVIEW</span><h2>下一步只做研究审查</h2></div></header>
          <button v-for="(item, index) in overview.next_steps" :key="item.title" type="button" @click="$router.push(item.path)"><span>0{{ index + 1 }}</span><div><strong>{{ item.title }}</strong><p>{{ item.detail }}</p></div><el-icon><ArrowRight /></el-icon></button>
        </section>
      </template>
      <template v-else>
      <section class="page-hero compact-hero">
        <div>
          <div class="hero-meta"><span>GEO INTELLIGENCE</span><DataSourceBadge :source="overview.data_source" /></div>
          <h1>{{ overview.brand.name }} · AI 搜索可见性基线</h1>
          <p>从平台回答、引用来源和竞品差距出发，找到下一轮最值得投入的 GEO 动作。</p>
        </div>
        <div class="hero-actions">
          <el-button @click="$router.push('/workspace')">查看品牌事实</el-button>
          <el-button type="primary" @click="$router.push('/reports')">打开证据报告 <el-icon><ArrowRight /></el-icon></el-button>
        </div>
      </section>

      <QualityStrip :quality="overview.quality" :title="overview.experiment.name" />

      <section class="metric-grid" aria-label="核心 GEO 指标">
        <button v-for="metric in overview.metrics" :key="metric.key" class="metric-card-v1" type="button" @click="$router.push('/reports')">
          <div class="metric-card-head"><span>{{ metric.label }}</span><el-icon><TopRight /></el-icon></div>
          <div class="metric-value">{{ metric.value }}<small>{{ metric.unit }}</small></div>
          <p>{{ metric.detail }}</p>
          <div class="metric-meter"><span :style="{ width: `${metric.value}%` }" /></div>
        </button>
      </section>

      <section class="insight-grid">
        <article class="panel platform-panel">
          <header class="panel-header">
            <div><span class="eyebrow">PLATFORM MATRIX</span><h2>不同平台如何回答</h2></div>
            <button type="button" class="text-link" @click="$router.push('/reports')">查看全部证据 <el-icon><ArrowRight /></el-icon></button>
          </header>
          <div class="matrix-header matrix-row">
            <span>平台 / 有效样本</span><span>提及</span><span>{{ overview.metric_profile === 'ranking' ? 'Top 5' : '推荐' }}</span><span>{{ overview.metric_profile === 'ranking' ? 'Top 3' : '引用' }}</span>
          </div>
          <button v-for="platform in overview.platforms" :key="platform.name" class="matrix-row platform-row" type="button" @click="$router.push('/reports')">
            <span class="platform-name"><i :class="`platform-icon ${platformClass(platform.name)}`">{{ platform.name.slice(0, 1) }}</i><strong>{{ platform.name }}</strong><small>n={{ platform.valid }}</small></span>
            <span><b>{{ platform.mention_rate }}%</b><i class="mini-track"><i :style="{ width: `${platform.mention_rate}%` }" /></i></span>
            <span><b>{{ platform.recommendation_rate }}%</b><i class="mini-track"><i :style="{ width: `${platform.recommendation_rate}%` }" /></i></span>
            <span><b>{{ overview.metric_profile === 'ranking' ? platform.top3_rate : platform.citation_rate }}%</b><i class="mini-track"><i :style="{ width: `${overview.metric_profile === 'ranking' ? platform.top3_rate : platform.citation_rate}%` }" /></i></span>
          </button>
          <div class="panel-footnote"><el-icon><InfoFilled /></el-icon>百分比基于有效回答；失败样本未进入分母，仍保留在研究合同中。</div>
        </article>

        <article class="panel competitor-panel">
          <header class="panel-header">
            <div><span class="eyebrow">COMPETITIVE GAP</span><h2>谁占据了回答位置</h2></div>
          </header>
          <div class="competitor-list">
            <button v-for="item in overview.competitors" :key="item.name" type="button" class="competitor-row" :class="{ brand: item.is_brand }" @click="$router.push('/reports')">
              <div class="competitor-rank">{{ rankOf(item) }}</div>
              <div class="competitor-main"><span><strong>{{ item.name }}</strong><em v-if="item.is_brand">本品牌</em></span><div class="rank-track"><i :style="{ width: `${item.mention_rate}%` }" /></div></div>
              <div class="competitor-rate"><strong>{{ item.mention_rate }}%</strong><small>提及率</small></div>
            </button>
          </div>
          <div class="gap-callout"><span>最大差距</span><strong>{{ gapCallout.value }}</strong><p>{{ gapCallout.text }}</p></div>
        </article>
      </section>

      <section class="bottom-grid">
        <article class="panel findings-panel">
          <header class="panel-header"><div><span class="eyebrow">FINDINGS</span><h2>本轮关键发现</h2></div><span class="panel-count">{{ overview.findings.length }} 条</span></header>
          <button v-for="finding in overview.findings" :key="finding.title" class="finding-row" type="button" @click="$router.push('/reports')">
            <span class="severity-dot" :class="finding.severity" />
            <span class="finding-copy"><strong>{{ finding.title }}</strong><small>{{ finding.detail }}</small></span>
            <span class="evidence-ref">{{ finding.evidence }}</span>
            <el-icon><ArrowRight /></el-icon>
          </button>
        </article>

        <article class="panel actions-panel">
          <header class="panel-header"><div><span class="eyebrow">NEXT BEST ACTIONS</span><h2>优先做什么</h2></div><button type="button" class="text-link" @click="$router.push('/optimization')">完整路线</button></header>
          <div v-for="action in overview.recommendations" :key="action.id" class="action-row">
            <span class="priority-pill">{{ action.priority }}</span>
            <div><strong>{{ action.title }}</strong><small>{{ action.success_metric }}</small></div>
            <span class="phase-pill">{{ action.phase }} 天</span>
          </div>
          <el-button class="action-cta" type="primary" @click="$router.push('/optimization')">进入 30/60/90 天优化计划</el-button>
        </article>
      </section>
      </template>
    </div>
  </ViewState>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import { geoApi } from '@/api/geo'
import { useAppStore } from '@/stores/app'
import DataSourceBadge from '@/components/DataSourceBadge.vue'
import QualityStrip from '@/components/QualityStrip.vue'
import ViewState from '@/components/ViewState.vue'

const loading = ref(true)
const error = ref('')
const overview = ref(null)
const appStore = useAppStore()
const gapCallout = computed(() => overview.value?.metric_profile === 'ranking'
  ? { value: '−30pt', text: '蔚来 Top 3 为 40%，问界为 70%；核心问题是“被提及但未成为首选”。' }
  : { value: '−16.6pt', text: '清流 GEO 在“品类发现”回答中落后智答云，主要缺少第三方选择依据。' })

async function loadData() {
  loading.value = true
  error.value = ''
  try {
    const context = await appStore.initProjects()
    overview.value = await geoApi.overview(context.brand_id)
  } catch (e) {
    error.value = e.response?.data?.detail || '无法读取洞察总览'
  } finally {
    loading.value = false
  }
}

function platformClass(name) {
  if (name.includes('ChatGPT')) return 'chatgpt'
  if (name.includes('Perplexity')) return 'perplexity'
  return 'doubao'
}

function rankOf(item) {
  const sorted = [...overview.value.competitors].sort((a, b) => b.mention_rate - a.mention_rate)
  return String(sorted.findIndex(row => row.name === item.name) + 1).padStart(2, '0')
}

onMounted(loadData)
</script>

<style scoped>
.dashboard-page { padding-bottom: 28px; }
.research-status { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: 12px; align-items: center; }.research-status h2 { margin: 5px 0; }.research-status p { color: var(--text-muted); font-size: 12px; }.gate-state { padding: 7px 9px; border-radius: 8px; color: var(--teal-dark); background: var(--teal-soft); font-size: 11px; font-weight: 700; }.gate-state.blocked { color: #8b5f22; background: var(--amber-soft); }.gate-copy { grid-column: 1 / -1; border-top: 1px solid var(--border); padding-top: 10px; }.research-next > button { display: grid; grid-template-columns: 34px 1fr 20px; gap: 12px; align-items: center; width: 100%; padding: 15px 0; border: 0; border-top: 1px solid var(--border-soft); background: transparent; color: inherit; text-align: left; cursor: pointer; }.research-next > button > span { color: var(--teal); font-size: 11px; font-weight: 700; }.research-next > button div { display: grid; gap: 5px; }.research-next > button p { color: var(--text-muted); font-size: 12px; line-height: 1.5; }
.metric-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
.metric-card-v1 { appearance: none; border: 1px solid var(--border); background: #fff; border-radius: var(--radius); padding: 18px; text-align: left; color: inherit; cursor: pointer; box-shadow: var(--shadow-soft); transition: transform .18s ease, border-color .18s ease; }
.metric-card-v1:hover { transform: translateY(-2px); border-color: #99bbb7; }
.metric-card-head { display: flex; justify-content: space-between; color: var(--text-muted); font-size: 13px; }
.metric-card-head .el-icon { color: var(--teal); }
.metric-value { margin-top: 18px; font-size: 34px; line-height: 1; font-weight: 720; letter-spacing: -1.4px; font-variant-numeric: tabular-nums; }
.metric-value small { margin-left: 3px; font-size: 16px; font-weight: 600; color: var(--text-muted); }
.metric-card-v1 p { min-height: 34px; margin: 10px 0 14px; color: var(--text-muted); font-size: 12px; line-height: 1.45; }
.metric-meter { height: 4px; border-radius: 999px; background: #edf1ef; overflow: hidden; }
.metric-meter span { display: block; height: 100%; background: var(--teal); border-radius: inherit; }
.insight-grid { display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(320px, .8fr); gap: 16px; }
.matrix-row { display: grid; grid-template-columns: minmax(190px, 1.45fr) repeat(3, minmax(80px, 1fr)); gap: 18px; align-items: center; }
.matrix-header { padding: 10px 0; color: var(--text-faint); font-size: 11px; text-transform: uppercase; letter-spacing: .04em; }
.platform-row { width: 100%; border: 0; border-top: 1px solid var(--border-soft); background: transparent; padding: 14px 0; text-align: left; color: inherit; cursor: pointer; }
.platform-row:hover { background: #f8faf9; }
.platform-row > span:not(.platform-name) { display: grid; gap: 7px; }
.platform-row b { font-size: 14px; font-variant-numeric: tabular-nums; }
.platform-name { display: grid; grid-template-columns: 34px 1fr auto; align-items: center; gap: 10px; }
.platform-name small { color: var(--text-faint); }
.platform-icon { width: 32px; height: 32px; border-radius: 9px; display: grid; place-items: center; font-style: normal; font-weight: 700; color: #fff; }
.platform-icon.chatgpt { background: #1f766c; }.platform-icon.perplexity { background: #355a73; }.platform-icon.doubao { background: #7b5fa6; }
.mini-track { height: 3px; background: #edf0ef; border-radius: 10px; overflow: hidden; }
.mini-track i { display: block; height: 100%; background: var(--teal); }
.panel-footnote { display: flex; align-items: center; gap: 7px; color: var(--text-faint); font-size: 11px; border-top: 1px solid var(--border-soft); padding-top: 12px; }
.competitor-list { display: grid; }
.competitor-row { display: grid; grid-template-columns: 28px 1fr 58px; gap: 10px; align-items: center; padding: 13px 0; border: 0; border-bottom: 1px solid var(--border-soft); background: transparent; color: inherit; text-align: left; cursor: pointer; }
.competitor-row.brand { color: var(--teal-dark); }
.competitor-rank { color: var(--text-faint); font-size: 12px; font-weight: 700; }
.competitor-main { display: grid; gap: 8px; }
.competitor-main > span { display: flex; align-items: center; gap: 6px; }
.competitor-main em { font-style: normal; color: var(--teal); background: var(--teal-soft); border-radius: 999px; padding: 2px 6px; font-size: 10px; }
.rank-track { height: 4px; background: #edf0ef; border-radius: 8px; overflow: hidden; }.rank-track i { display: block; height: 100%; background: #9caeaf; }.brand .rank-track i { background: var(--teal); }
.competitor-rate { text-align: right; display: grid; }.competitor-rate small { color: var(--text-faint); font-size: 10px; }
.gap-callout { margin-top: 16px; border: 1px solid #efd8b8; background: var(--amber-soft); padding: 13px; border-radius: 9px; display: grid; grid-template-columns: 1fr auto; gap: 2px 10px; }
.gap-callout span { color: #8b5c20; font-size: 11px; }.gap-callout strong { color: #a45f0b; }.gap-callout p { grid-column: 1 / -1; color: #71532f; font-size: 12px; line-height: 1.5; }
.bottom-grid { display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(330px, .7fr); gap: 16px; }
.finding-row { display: grid; grid-template-columns: 10px 1fr auto 18px; gap: 12px; align-items: center; width: 100%; padding: 14px 0; border: 0; border-top: 1px solid var(--border-soft); background: transparent; color: inherit; text-align: left; cursor: pointer; }
.finding-copy { display: grid; gap: 4px; }.finding-copy small { color: var(--text-muted); line-height: 1.4; }.evidence-ref { color: var(--text-faint); font-size: 11px; }
.severity-dot { width: 8px; height: 8px; border-radius: 99px; background: var(--amber); }.severity-dot.high { background: var(--red); }.severity-dot.opportunity { background: var(--teal); }
.panel-count { color: var(--text-faint); font-size: 12px; }
.action-row { display: grid; grid-template-columns: auto 1fr auto; gap: 10px; align-items: start; padding: 14px 0; border-top: 1px solid var(--border-soft); }
.priority-pill { background: #18384d; color: #fff; padding: 3px 6px; border-radius: 5px; font-size: 10px; font-weight: 700; }
.action-row > div { display: grid; gap: 5px; }.action-row small { color: var(--text-muted); line-height: 1.4; }.phase-pill { color: var(--teal); font-size: 11px; font-weight: 700; white-space: nowrap; }
.action-cta { width: 100%; margin-top: 12px; }
@media (max-width: 1180px) { .metric-grid { grid-template-columns: repeat(2, 1fr); }.insight-grid, .bottom-grid { grid-template-columns: 1fr; } }
@media (max-width: 640px) { .metric-grid { grid-template-columns: 1fr 1fr; gap: 10px; }.metric-card-v1 { padding: 14px; }.metric-value { font-size: 28px; }.metric-card-v1 p { min-height: 48px; }.matrix-row { grid-template-columns: 1fr 68px 68px; gap: 8px; }.matrix-row > span:nth-child(4) { display: none; }.platform-name { grid-template-columns: 28px 1fr; }.platform-name small { display: none; }.platform-icon { width: 26px; height: 26px; }.evidence-ref { display: none; }.finding-row { grid-template-columns: 8px 1fr 16px; } }
@media (max-width: 640px) { .research-status { grid-template-columns: 1fr 1fr; }.research-status > div { grid-column: 1 / -1; }.gate-copy { grid-column: 1 / -1; } }
</style>

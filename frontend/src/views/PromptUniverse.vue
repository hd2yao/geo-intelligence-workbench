<template>
  <ViewState :loading="loading" :error="error" @retry="loadData">
    <div v-if="data" class="page-stack">
      <section class="page-hero compact-hero">
        <div>
          <div class="hero-meta"><span>PROMPT UNIVERSE</span><DataSourceBadge :source="data.data_source" /></div>
          <h1>来源驱动的问题宇宙</h1>
          <p>问题由品牌事实、用户需求和竞品证据生成；候选集经人工审查发布后，才允许进入 AI 采样。</p>
        </div>
        <span class="sampling-state" :class="{ allowed: data.research_gate.ai_sampling_allowed }">{{ data.research_gate.ai_sampling_allowed ? 'AI 采样可启动' : 'AI 采样已暂停' }}</span>
      </section>

      <section class="prompt-contract panel">
        <div>
          <span class="eyebrow">CANDIDATE PROMPT SET</span>
          <h2>{{ data.prompt_set.name }} <em>{{ data.prompt_set.version }}</em></h2>
          <p>{{ data.prompt_set.research_goal }}</p>
        </div>
        <div class="contract-stats">
          <span><strong>{{ data.quality.candidate_count }}</strong><small>候选问题</small></span>
          <span><strong>{{ data.quality.baseline_count }}</strong><small>基线候选</small></span>
          <span><strong>{{ data.quality.sourced_count }}</strong><small>已绑定来源</small></span>
        </div>
      </section>

      <section class="gate-note panel">
        <strong>当前阻断</strong><span>{{ data.research_gate.blockers.join('；') || '研究与发布闸门均已通过' }}</span>
      </section>

      <section class="prompt-toolbar panel">
        <div class="search-box"><el-icon><Search /></el-icon><input v-model="search" aria-label="搜索 Prompt" placeholder="搜索问题、意图或研究理由" /></div>
        <div class="filter-tabs" role="tablist">
          <button v-for="item in intentFilters" :key="item.value" type="button" :class="{ active: intent === item.value }" @click="intent = item.value">{{ item.label }}</button>
        </div>
      </section>

      <section class="prompt-layout">
        <article class="panel prompt-table-panel">
          <div class="prompt-table-head prompt-row"><span>Prompt 与来源</span><span>意图 / 阶段</span><span>优先级</span><span>状态</span></div>
          <article v-for="(item, index) in filteredItems" :key="item.id" class="prompt-row prompt-item">
            <div class="prompt-copy">
              <span class="prompt-index">P-{{ String(index + 1).padStart(2, '0') }}</span>
              <div><strong>{{ item.text }}</strong><small>{{ item.rationale }}</small><span class="provenance-line">{{ item.provenance.source_ids.length }} 来源 · {{ item.provenance.fact_keys.length }} 事实 · {{ item.provenance.demand_signal_keys.length }} 需求信号</span></div>
            </div>
            <div class="intent-cell"><span>{{ intentLabel(item.intent) }}</span><small>{{ stageLabel(item.journey_stage) }}</small></div>
            <span class="priority-tag" :class="`priority-${item.priority}`">P{{ item.priority }}</span>
            <span class="active-state" :class="{ candidate: !item.is_active }"><i />{{ item.is_active ? '基线候选' : '扩展候选' }}</span>
          </article>
          <div v-if="!filteredItems.length" class="empty-filter">没有符合当前筛选条件的问题</div>
        </article>

        <aside class="prompt-aside">
          <article class="panel distribution-card">
            <header><span class="eyebrow">JOURNEY COVERAGE</span><h2>用户阶段分布</h2></header>
            <div v-for="row in distributions" :key="row.name" class="distribution-row">
              <div><span>{{ row.name }}</span><strong>{{ row.count }}</strong></div>
              <i><span :style="{ width: `${row.rate}%` }" /></i>
            </div>
          </article>
          <article class="panel quality-card">
            <span class="eyebrow">EVIDENCE CHECK</span><h2>来源完整性</h2>
            <div class="quality-score"><strong>{{ data.quality.sourced_count }}</strong><span>/ {{ data.quality.candidate_count }} 有来源</span></div>
            <ul>
              <li><el-icon><CircleCheckFilled /></el-icon>覆盖 {{ data.quality.intent_count }} 类意图、{{ data.quality.stage_count }} 个阶段</li>
              <li><el-icon><CircleCheckFilled /></el-icon>{{ data.quality.baseline_count }} 个基线候选未自动发布</li>
              <li :class="{ warn: data.quality.unsourced_count > 0 }"><el-icon><WarningFilled /></el-icon>{{ data.quality.unsourced_count }} 个问题缺少来源</li>
            </ul>
          </article>
        </aside>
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
const data = ref(null)
const search = ref('')
const intent = ref('all')
const appStore = useAppStore()

const intentLabel = value => ({ pain_discovery: '痛点发现', category_discovery: '品类发现', selection_criteria: '选择标准', scenario_recommendation: '场景推荐', comparison_alternative: '竞品比较', trust_risk: '信任风险', brand_validation: '品牌核验', decision_action: '决策行动' }[value] || value)
const stageLabel = value => ({ awareness: '认知阶段', consideration: '考虑阶段', decision: '决策阶段', validation: '验证阶段' }[value] || value)
const intentFilters = computed(() => [{ value: 'all', label: '全部' }, ...[...new Set(data.value?.items.map(item => item.intent) || [])].map(value => ({ value, label: intentLabel(value) }))])
const filteredItems = computed(() => (data.value?.items || []).filter(item => {
  const matchesIntent = intent.value === 'all' || item.intent === intent.value
  const query = search.value.trim().toLowerCase()
  return matchesIntent && (!query || `${item.text}${item.intent}${item.rationale}`.toLowerCase().includes(query))
}))
const distributions = computed(() => {
  const items = data.value?.items || []
  const counts = items.reduce((acc, item) => ({ ...acc, [item.journey_stage]: (acc[item.journey_stage] || 0) + 1 }), {})
  return ['awareness', 'consideration', 'decision', 'validation'].map(stage => ({ name: stageLabel(stage), count: counts[stage] || 0, rate: Math.round((counts[stage] || 0) / Math.max(items.length, 1) * 100) }))
})

async function loadData() {
  loading.value = true
  error.value = ''
  try {
    const context = await appStore.initProjects()
    data.value = await geoApi.prompts(context.brand_id)
  } catch (e) {
    error.value = e.response?.data?.detail || '无法读取来源驱动的问题宇宙'
  } finally {
    loading.value = false
  }
}

onMounted(loadData)
</script>

<style scoped>
.sampling-state { display: inline-flex; width: fit-content; padding: 8px 10px; border-radius: 8px; color: #8b5f22; background: var(--amber-soft); border: 1px solid #ead9bd; font-size: 11px; font-weight: 700; }.sampling-state.allowed { color: var(--teal-dark); background: var(--teal-soft); border-color: #c8dfd9; }
.prompt-contract { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 20px; }.prompt-contract h2 { margin: 5px 0 7px; font-size: 20px; }.prompt-contract h2 em { font-style: normal; color: var(--teal); background: var(--teal-soft); padding: 3px 7px; border-radius: 6px; font-size: 11px; vertical-align: middle; }.prompt-contract p { color: var(--text-muted); line-height: 1.5; }.contract-stats { display: flex; gap: 24px; border-left: 1px solid var(--border); padding-left: 24px; }.contract-stats > span { display: grid; text-align: center; gap: 3px; }.contract-stats strong { font-size: 22px; }.contract-stats small { color: var(--text-faint); font-size: 10px; }
.gate-note { display: flex; gap: 10px; padding: 12px 16px; color: #6b512e; background: var(--amber-soft); border-color: #ead9bd; font-size: 12px; }.gate-note span { color: #8b5f22; }
.prompt-toolbar { padding: 10px 12px; display: flex; align-items: center; gap: 12px; }.search-box { width: min(310px, 32%); display: flex; align-items: center; gap: 8px; border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; }.search-box input { border: 0; outline: 0; width: 100%; font: inherit; color: inherit; }.filter-tabs { display: flex; gap: 4px; flex: 1; overflow-x: auto; }.filter-tabs button { border: 0; background: transparent; color: var(--text-muted); border-radius: 7px; padding: 8px 10px; cursor: pointer; font: inherit; font-size: 12px; white-space: nowrap; }.filter-tabs button.active { color: var(--teal-dark); background: var(--teal-soft); font-weight: 650; }
.prompt-layout { display: grid; grid-template-columns: minmax(0, 1fr) 280px; gap: 16px; align-items: start; }.prompt-table-panel { padding-top: 8px; }.prompt-row { display: grid; grid-template-columns: minmax(330px, 2.2fr) minmax(125px, .8fr) 70px 90px; gap: 12px; align-items: center; }.prompt-table-head { color: var(--text-faint); font-size: 10px; text-transform: uppercase; letter-spacing: .04em; padding: 7px 0 10px; }.prompt-item { border-top: 1px solid var(--border-soft); padding: 14px 0; }.prompt-copy { display: grid; grid-template-columns: 38px minmax(0, 1fr); gap: 10px; }.prompt-index { color: var(--text-faint); font-size: 10px; padding-top: 3px; }.prompt-copy > div { display: grid; gap: 5px; }.prompt-copy strong { line-height: 1.45; }.prompt-copy small { color: var(--text-muted); line-height: 1.35; }.provenance-line { width: fit-content; padding: 3px 6px; border-radius: 5px; background: #edf5f3; color: var(--teal-dark); font-size: 9px; }.intent-cell { display: grid; gap: 4px; }.intent-cell small { color: var(--text-faint); }.priority-tag { width: fit-content; font-size: 10px; font-weight: 700; padding: 4px 7px; border-radius: 5px; background: #e9eff2; color: #38566b; }.priority-tag.priority-1 { background: #fbe9e6; color: #ad4c40; }.active-state { display: flex; align-items: center; gap: 5px; color: var(--teal); font-size: 11px; }.active-state.candidate { color: var(--text-muted); }.active-state i { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }.empty-filter { padding: 42px; text-align: center; color: var(--text-faint); }
.prompt-aside { display: grid; gap: 16px; }.distribution-card h2, .quality-card h2 { font-size: 17px; margin: 5px 0 16px; }.distribution-row { display: grid; gap: 7px; margin-top: 15px; }.distribution-row > div { display: flex; justify-content: space-between; font-size: 12px; }.distribution-row > i { height: 5px; background: #edf0ef; border-radius: 8px; overflow: hidden; }.distribution-row > i span { display: block; height: 100%; background: var(--teal); }.quality-card { background: var(--navy); color: #fff; border-color: transparent; }.quality-card .eyebrow { color: #7eb2b1; }.quality-score { display: flex; align-items: baseline; gap: 4px; }.quality-score strong { font-size: 42px; }.quality-score span { color: #9db2bf; }.quality-card ul { list-style: none; margin-top: 14px; display: grid; gap: 10px; }.quality-card li { display: flex; align-items: center; gap: 8px; color: #c8d5dc; font-size: 11px; }.quality-card li .el-icon { color: #57c5ad; }.quality-card li.warn .el-icon { color: #e9ad5b; }
@media (max-width: 1050px) { .prompt-layout { grid-template-columns: 1fr; }.prompt-aside { grid-template-columns: 1fr 1fr; }.prompt-toolbar { flex-wrap: wrap; }.search-box { width: 100%; } }
@media (max-width: 760px) { .prompt-contract { grid-template-columns: 1fr; }.contract-stats { border: 0; border-top: 1px solid var(--border); padding: 14px 0 0; justify-content: space-around; }.prompt-table-head { display: none; }.prompt-row { grid-template-columns: 1fr auto; }.prompt-copy { grid-column: 1 / -1; }.intent-cell { display: flex; gap: 8px; }.prompt-aside { grid-template-columns: 1fr; }.filter-tabs { flex-basis: 100%; } }
</style>

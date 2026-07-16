<template>
  <ViewState :loading="loading" :error="error" @retry="loadData">
    <div v-if="plan" class="page-stack">
      <section class="page-hero compact-hero">
        <div>
          <div class="hero-meta"><span>OPTIMIZATION ROADMAP</span><DataSourceBadge :source="plan.data_source" /></div>
          <h1>30 / 60 / 90 天优化路线</h1>
          <p>每个动作都回链到证据、目标 Prompt 和复测指标，优先级由影响、置信度、可控性与成本共同决定。</p>
        </div>
        <div class="hero-actions"><el-button><el-icon><Download /></el-icon>导出计划</el-button><el-button type="primary" @click="$router.push('/reports')">返回证据报告</el-button></div>
      </section>

      <section class="plan-summary panel">
        <div class="plan-progress">
          <div class="progress-ring" :style="{ '--progress': `${completion * 3.6}deg` }"><span>{{ completion }}<small>%</small></span></div>
          <div><span class="eyebrow">PLAN PROGRESS</span><h2>{{ doneCount }} / {{ plan.items.length }} 个动作已完成</h2><p>建议先完成 P0 品牌事实与方法论资产，再扩大外部传播。</p></div>
        </div>
        <div class="plan-kpis"><span><strong>{{ p0Count }}</strong><small>P0 动作</small></span><span><strong>{{ targetPromptCount }}</strong><small>目标 Prompt</small></span><span><strong>{{ gapKpi.value }}</strong><small>{{ gapKpi.label }}</small></span></div>
      </section>

      <section class="priority-explainer">
        <span><el-icon><InfoFilled /></el-icon><strong>优先级口径</strong></span>
        <p>优先得分 = 影响 × 置信度 × 可控性 ÷ 工作量。得分用于排序，不代替业务判断。</p>
        <button type="button">查看计算说明</button>
      </section>

      <section class="timeline-shell">
        <article v-for="phase in phases" :key="phase.value" class="timeline-phase">
          <div class="timeline-marker"><span>{{ phase.value }}</span><small>DAY</small></div>
          <div class="phase-content">
            <header class="phase-header"><div><span class="eyebrow">{{ phase.eyebrow }}</span><h2>{{ phase.title }}</h2><p>{{ phase.description }}</p></div><span>{{ phaseItems(phase.value).length }} 个动作</span></header>
            <div class="action-cards">
              <article v-for="item in phaseItems(phase.value)" :key="item.id" class="plan-action" :class="{ completed: item.status === 'done' }">
                <header>
                  <span class="priority-pill" :class="item.priority.toLowerCase()">{{ item.priority }}</span>
                  <span class="action-status" :class="item.status"><i />{{ statusText(item.status) }}</span>
                  <div class="action-menu">
                    <el-dropdown trigger="click" @command="status => updateStatus(item, status)">
                      <button type="button" aria-label="更新状态"><el-icon><MoreFilled /></el-icon></button>
                      <template #dropdown><el-dropdown-menu><el-dropdown-item command="todo">待开始</el-dropdown-item><el-dropdown-item command="in_progress">进行中</el-dropdown-item><el-dropdown-item command="done">已完成</el-dropdown-item></el-dropdown-menu></template>
                    </el-dropdown>
                  </div>
                </header>
                <h3>{{ item.title }}</h3>
                <p>{{ item.description }}</p>
                <div class="score-strip"><span><small>影响</small><b>{{ item.impact }}</b></span><span><small>置信</small><b>{{ item.confidence }}</b></span><span><small>可控</small><b>{{ item.controllability }}</b></span><span><small>成本</small><b>{{ item.effort }}</b></span><span class="priority-score"><small>优先得分</small><b>{{ item.priority_score }}</b></span></div>
                <div class="action-evidence"><span><el-icon><Link /></el-icon>证据 {{ item.evidence_refs.join(' · ') }}</span><button type="button" @click="$router.push('/reports')">打开证据</button></div>
                <div class="success-metric"><span>复测标准</span><strong>{{ item.success_metric }}</strong></div>
              </article>
            </div>
          </div>
        </article>
      </section>

      <section class="retest-contract panel">
        <div class="retest-icon"><el-icon><RefreshRight /></el-icon></div>
        <div><span class="eyebrow">RETEST CONTRACT</span><h2>第 90 天按同一测量合同复测</h2><p>{{ retestCopy }}</p></div>
        <div class="retest-targets"><span><small>有效样本率</small><strong>≥ 90%</strong></span><span><small>{{ retestTargets[0].label }}</small><strong>{{ retestTargets[0].value }}</strong></span><span><small>{{ retestTargets[1].label }}</small><strong>{{ retestTargets[1].value }}</strong></span></div>
      </section>
    </div>
  </ViewState>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { geoApi } from '@/api/geo'
import { useAppStore } from '@/stores/app'
import DataSourceBadge from '@/components/DataSourceBadge.vue'
import ViewState from '@/components/ViewState.vue'

const loading = ref(true)
const error = ref('')
const plan = ref(null)
const appStore = useAppStore()
const activeProject = computed(() => appStore.activeProject)
const phases = [
  { value: '30', eyebrow: 'FOUNDATION', title: '建立可引用事实底座', description: '先补齐品牌事实、方法论与竞品选择依据。' },
  { value: '60', eyebrow: 'DISTRIBUTION', title: '扩大第三方证据与覆盖', description: '让外部来源开始复述并引用品牌的方法。' },
  { value: '90', eyebrow: 'VALIDATION', title: '复测并收敛下一轮', description: '使用同一合同验证改动是否真的改变回答。' }
]
const doneCount = computed(() => plan.value?.items.filter(item => item.status === 'done').length || 0)
const completion = computed(() => Math.round(doneCount.value / Math.max(plan.value?.items.length || 0, 1) * 100))
const p0Count = computed(() => plan.value?.items.filter(item => item.priority === 'P0').length || 0)
const targetPromptCount = computed(() => new Set((plan.value?.items || []).flatMap(item => item.target_prompts || [])).size)
const gapKpi = computed(() => activeProject.value?.data_source === 'browser_native'
  ? { value: '1', label: '平台阻断' }
  : activeProject.value?.data_source === 'reference_import'
    ? { value: '30pt', label: 'Top 3 差距' }
    : { value: '12pt', label: '提及率目标增量' })
const retestCopy = computed(() => activeProject.value?.data_source === 'browser_native'
  ? '先恢复豆包可审计采样，再锁定 12 个 Prompt × 3 个国内平台 × 3 次独立新会话，计划 108 个样本；平台阻断继续单独记录。'
  : activeProject.value?.data_source === 'reference_import'
    ? '保持 4 个 Prompt × 5 次重复，并扩展到 DeepSeek、豆包、千问、元宝与文心；原生表面分别记录。'
    : '继续使用 9 个 Prompt × 3 个平台 × 2 次重复；记录模型、地区、时间与失败样本，才能判断变化来自优化还是环境漂移。')
const retestTargets = computed(() => activeProject.value?.data_source === 'browser_native'
  ? [{ label: '国内基线样本', value: '108' }, { label: '品牌可见性', value: '建立基线' }]
  : activeProject.value?.data_source === 'reference_import'
    ? [{ label: 'Top 3 入选率', value: '≥ 70%' }, { label: 'Top 1 入选率', value: '≥ 20%' }]
    : [{ label: '品牌提及率', value: '≥ 68%' }, { label: '自有域引用率', value: '≥ 20%' }])
const phaseItems = phase => plan.value?.items.filter(item => item.phase === phase) || []
const statusText = status => ({ todo: '待开始', in_progress: '进行中', done: '已完成' }[status] || status)

async function loadData() {
  loading.value = true
  error.value = ''
  try {
    const context = await appStore.initProjects()
    plan.value = await geoApi.recommendations(context.brand_id)
  } catch (e) {
    error.value = e.response?.data?.detail || '无法读取优化路线'
  } finally {
    loading.value = false
  }
}

async function updateStatus(item, status) {
  try {
    const updated = await geoApi.updateRecommendation(item.id, status)
    Object.assign(item, updated)
    ElMessage.success(`已更新为“${statusText(status)}”`)
  } catch (e) {
    // 全局请求拦截器会显示错误详情。
  }
}

onMounted(loadData)
</script>

<style scoped>
.plan-summary { display: flex; align-items: center; justify-content: space-between; gap: 24px; }.plan-progress { display: flex; align-items: center; gap: 15px; }.plan-progress h2 { margin: 5px 0; font-size: 18px; }.plan-progress p { color: var(--text-muted); font-size: 11px; }.progress-ring { width: 66px; height: 66px; padding: 6px; border-radius: 50%; background: conic-gradient(var(--teal) var(--progress), #e6ecea 0); }.progress-ring > span { width: 100%; height: 100%; background: #fff; border-radius: 50%; display: grid; place-items: center; font-size: 20px; font-weight: 700; }.progress-ring small { font-size: 9px; }.plan-kpis { display: flex; gap: 30px; border-left: 1px solid var(--border); padding-left: 28px; }.plan-kpis > span { display: grid; gap: 4px; text-align: center; }.plan-kpis strong { font-size: 21px; }.plan-kpis small { color: var(--text-faint); font-size: 10px; }
.priority-explainer { display: grid; grid-template-columns: auto 1fr auto; gap: 12px; align-items: center; padding: 11px 14px; border: 1px solid #d4e1df; background: #f0f7f5; border-radius: 9px; color: #46605f; font-size: 11px; }.priority-explainer > span { display: flex; align-items: center; gap: 6px; color: var(--teal-dark); }.priority-explainer button { border: 0; background: none; color: var(--teal); cursor: pointer; }
.timeline-shell { display: grid; gap: 20px; }.timeline-phase { display: grid; grid-template-columns: 64px 1fr; gap: 16px; position: relative; }.timeline-phase:not(:last-child)::before { content: ''; position: absolute; left: 31px; top: 58px; bottom: -22px; width: 1px; background: #cbd8d6; }.timeline-marker { position: relative; z-index: 1; width: 62px; height: 62px; border-radius: 18px; background: var(--navy); color: #fff; display: grid; place-items: center; align-content: center; }.timeline-marker span { font-size: 22px; font-weight: 720; }.timeline-marker small { color: #83afaf; font-size: 8px; letter-spacing: .14em; }.phase-content { min-width: 0; }.phase-header { display: flex; justify-content: space-between; align-items: start; margin-bottom: 11px; }.phase-header h2 { margin: 4px 0; font-size: 19px; }.phase-header p { color: var(--text-muted); font-size: 11px; }.phase-header > span { color: var(--text-faint); font-size: 10px; }.action-cards { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }.plan-action { border: 1px solid var(--border); border-radius: 11px; background: #fff; padding: 16px; box-shadow: var(--shadow-soft); transition: opacity .2s; }.plan-action.completed { opacity: .65; }.plan-action > header { display: flex; align-items: center; gap: 7px; }.priority-pill { font-size: 9px; font-weight: 750; padding: 3px 6px; border-radius: 5px; background: #eef1f2; color: #48606c; }.priority-pill.p0 { background: #fbe9e7; color: #ac4a3f; }.priority-pill.p1 { background: var(--amber-soft); color: #996117; }.action-status { display: flex; align-items: center; gap: 4px; font-size: 9px; color: var(--text-faint); }.action-status i { width: 5px; height: 5px; border-radius: 50%; background: currentColor; }.action-status.in_progress { color: var(--amber); }.action-status.done { color: var(--teal); }.action-menu { margin-left: auto; }.action-menu button { border: 0; background: none; color: var(--text-faint); cursor: pointer; }.plan-action h3 { margin: 13px 0 7px; font-size: 16px; }.plan-action > p { min-height: 42px; color: var(--text-muted); line-height: 1.55; }.score-strip { display: grid; grid-template-columns: repeat(4, 1fr) 1.5fr; margin: 14px 0; background: #f5f7f6; border-radius: 8px; }.score-strip > span { display: grid; gap: 4px; padding: 8px; text-align: center; border-right: 1px solid var(--border); }.score-strip > span:last-child { border: 0; }.score-strip small { color: var(--text-faint); font-size: 8px; }.score-strip b { font-size: 13px; }.score-strip .priority-score { color: var(--teal-dark); background: var(--teal-soft); border-radius: 0 8px 8px 0; }.action-evidence { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 9px 0; border-top: 1px solid var(--border-soft); color: var(--text-faint); font-size: 10px; }.action-evidence span { display: flex; align-items: center; gap: 4px; }.action-evidence button { border: 0; background: none; color: var(--teal); cursor: pointer; }.success-metric { display: grid; gap: 4px; padding-top: 9px; border-top: 1px solid var(--border-soft); }.success-metric span { color: var(--text-faint); font-size: 9px; }.success-metric strong { font-size: 11px; line-height: 1.45; }
.retest-contract { display: grid; grid-template-columns: 46px 1fr auto; align-items: center; gap: 14px; background: var(--navy); color: #fff; border: 0; }.retest-icon { width: 42px; height: 42px; display: grid; place-items: center; border-radius: 10px; background: #1b4052; color: #63c5b8; font-size: 20px; }.retest-contract .eyebrow { color: #79acab; }.retest-contract h2 { margin: 5px 0; font-size: 18px; }.retest-contract p { color: #aabdc7; font-size: 11px; line-height: 1.5; }.retest-targets { display: flex; gap: 18px; border-left: 1px solid #345164; padding-left: 20px; }.retest-targets > span { display: grid; gap: 5px; text-align: center; }.retest-targets small { color: #8da8b5; font-size: 9px; }.retest-targets strong { color: #7bd1c2; }
@media (max-width: 1000px) { .action-cards { grid-template-columns: 1fr; }.retest-contract { grid-template-columns: 42px 1fr; }.retest-targets { grid-column: 1 / -1; border: 0; border-top: 1px solid #345164; padding: 14px 0 0; justify-content: space-around; } }
@media (max-width: 760px) { .plan-summary { align-items: flex-start; flex-direction: column; }.plan-kpis { width: 100%; border: 0; border-top: 1px solid var(--border); padding: 14px 0 0; justify-content: space-around; }.priority-explainer { grid-template-columns: auto 1fr; }.priority-explainer p { grid-column: 1 / -1; }.priority-explainer button { display: none; }.timeline-phase { grid-template-columns: 44px 1fr; gap: 10px; }.timeline-marker { width: 42px; height: 50px; border-radius: 13px; }.timeline-marker span { font-size: 17px; }.timeline-phase:not(:last-child)::before { left: 21px; top: 48px; }.phase-header { flex-direction: column; gap: 5px; }.phase-header > span { display: none; }.score-strip { grid-template-columns: repeat(5, 1fr); }.score-strip > span { padding: 7px 3px; }.retest-targets { gap: 8px; }.retest-targets strong { font-size: 12px; } }
</style>

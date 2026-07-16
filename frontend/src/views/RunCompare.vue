<template>
  <section class="page-stack">
    <header class="page-hero"><div><span class="eyebrow">VERSION COMPARISON</span><h1>{{ project?.brand_name || '版本对比' }}</h1><p v-if="left && right">v{{ left.version }} → v{{ right.version }}；旧版本保持只读。</p></div></header>
    <div v-if="loading" class="panel">正在计算版本差异…</div><div v-else-if="error" class="panel error-box">{{ error }}</div>
    <template v-else>
      <div class="panel"><div class="section-head"><div><span class="eyebrow">INPUT SNAPSHOT</span><h2>配置变化</h2></div><span>{{ changes.length }} 项变化</span></div><div v-if="!changes.length" class="empty">输入快照没有结构化变化。</div><div v-for="item in changes" :key="item.key" class="change-row"><strong>{{ inputLabels[item.key] || item.key }}</strong><code>{{ format(item.before) }}</code><span>→</span><code>{{ format(item.after) }}</code></div></div>
      <div class="panel"><div class="section-head"><div><span class="eyebrow">EVIDENCE DECISIONS</span><h2>阶段复用与失效</h2></div><span>每项均保留原因</span></div><div v-for="item in decisions" :key="item.evidence_key" class="decision-row"><span :class="`decision-${item.decision}`">{{ decisionLabels[item.decision] || item.decision }}</span><div><strong>{{ stageLabels[item.evidence_key] || item.evidence_key }}</strong><p>{{ item.reason }}</p></div></div></div>
    </template>
  </section>
</template>
<script setup>
import { computed, onMounted, ref } from 'vue';import{useRoute}from'vue-router';import{workbenchApi}from'@/api/workbench'
const route=useRoute(),project=ref(null),left=ref(null),right=ref(null),decisions=ref([]),loading=ref(true),error=ref('')
const stageLabels={scope_confirmation:'品牌范围确认',public_research:'公开研究',research_synthesis:'事实、需求与竞品',prompt_planning:'Prompt 规划',ai_sampling:'AI 平台采样',diagnosis:'声明与引用诊断',opportunity_planning:'机会规划',report_review:'报告审核'}
const inputLabels={region:'市场地区',language:'研究语言',source_scope:'信源范围',competitors:'竞品',target_users:'目标用户',prompts:'Prompt',platforms:'AI 平台',repetitions:'重复次数'}
const decisionLabels={reused:'已复用',invalidated:'需重跑',unavailable:'无可复用资产'}
const changes=computed(()=>{if(!left.value||!right.value)return[];const keys=new Set([...Object.keys(left.value.input_snapshot),...Object.keys(right.value.input_snapshot)]);return[...keys].filter(key=>key!=='source'&&JSON.stringify(left.value.input_snapshot[key])!==JSON.stringify(right.value.input_snapshot[key])).map(key=>({key,before:left.value.input_snapshot[key],after:right.value.input_snapshot[key]}))})
const format=value=>value===undefined?'未设置':typeof value==='string'?value:JSON.stringify(value)
onMounted(async()=>{try{project.value=await workbenchApi.project(route.params.projectId);left.value=project.value.runs.find(item=>item.id===Number(route.params.leftRunId));right.value=project.value.runs.find(item=>item.id===Number(route.params.rightRunId));if(!left.value||!right.value)throw new Error('missing');decisions.value=(await workbenchApi.reuse(right.value.id)).items}catch{error.value='无法读取这两个分析版本。'}finally{loading.value=false}})
</script>
<style scoped>.section-head,.change-row,.decision-row{display:flex;align-items:center;gap:16px}.section-head{justify-content:space-between;margin-bottom:12px}.section-head>span,.empty,.decision-row p{color:var(--text-muted)}.change-row,.decision-row{padding:14px 0;border-top:1px solid var(--border)}.change-row strong{min-width:140px}.change-row code{flex:1;padding:8px;border-radius:6px;background:var(--bg);overflow-wrap:anywhere}.decision-row>span{min-width:90px;padding:5px 8px;border-radius:999px;text-align:center;font-size:10px;font-weight:700}.decision-reused{background:var(--teal-soft);color:var(--teal)}.decision-invalidated{background:var(--amber-soft);color:var(--amber)}.decision-unavailable{background:var(--bg);color:var(--text-muted)}.decision-row div{display:grid;gap:4px}.error-box{color:var(--red)}@media(max-width:620px){.section-head,.change-row{align-items:flex-start;flex-direction:column}.change-row code{width:100%}.decision-row{align-items:flex-start}}
</style>

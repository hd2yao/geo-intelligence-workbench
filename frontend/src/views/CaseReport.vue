<template>
  <section class="page-stack">
    <header class="page-hero"><div><span class="eyebrow">VERIFIED CASE</span><h1>{{ data?.title || '实际案例报告' }}</h1><p>公开案例导入，仅代表注明时间与样本口径，不是当前实时结果。</p></div><DataSourceBadge v-if="data" :source="data.data_source" /></header>
    <div v-if="loading" class="panel">正在读取案例证据…</div>
    <div v-else-if="error" class="panel form-error">{{ error }}</div>
    <template v-else>
      <div class="truth-banner"><strong>参考案例 · 非实时</strong><span>采集时间 {{ formatTime(data.captured_at) }}；公开网页只有可见摘要，没有完整正文，因此声明支持关系仍为预诊断并待人工复核。</span></div>
      <div class="metric-grid">
        <article v-for="item in metrics" :key="item.label" class="panel metric"><span>{{ item.label }}</span><strong>{{ item.value }}</strong><small>{{ item.note }}</small></article>
      </div>
      <div class="panel provenance"><div><span class="eyebrow">PROVENANCE</span><h2>来源与许可</h2></div><p>{{ data.provenance.import_note }}</p><a :href="data.provenance.url" target="_blank" rel="noreferrer">查看公开案例源 · {{ data.provenance.commit }}</a></div>
      <article class="panel report"><div class="section-head"><div><span class="eyebrow">FULL AUDIT</span><h2>完整审计正文</h2></div><span>结构化报告原文</span></div><pre>{{ data.report_markdown }}</pre></article>
    </template>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import DataSourceBadge from '@/components/DataSourceBadge.vue'
import { workbenchApi } from '@/api/workbench'
const data=ref(null),loading=ref(true),error=ref('')
const metrics=computed(()=>data.value?[{label:'前置研究信源',value:data.value.metrics.research_sources,note:`${data.value.metrics.facts} 条事实 · ${data.value.metrics.demand_signals} 个需求信号`},{label:'有效 AI 样本',value:data.value.metrics.valid_samples,note:`${data.value.metrics.citation_occurrences} 次引用观察`},{label:'规范化页面',value:data.value.metrics.canonical_pages,note:`${data.value.metrics.domains} 个独立域名`},{label:'回答声明',value:data.value.metrics.claims,note:`${data.value.metrics.pending_review_edges} 条声明—来源边待复核`}]:[])
const formatTime=value=>value?new Date(value).toLocaleString('zh-CN'):'未知'
onMounted(async()=>{try{data.value=await workbenchApi.nioReferenceCase()}catch{error.value='实际案例报告不可用。'}finally{loading.value=false}})
</script>

<style scoped>
.truth-banner{display:grid;gap:5px;padding:15px 18px;border:1px solid #e5c873;border-radius:10px;background:#fff9e7}.truth-banner span,.metric span,.metric small,.provenance p,.section-head>span{color:var(--text-muted)}.metric-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.metric{display:grid;gap:7px}.metric strong{font-size:28px}.provenance{display:grid;grid-template-columns:1fr 2fr auto;align-items:center;gap:20px}.provenance a{color:var(--teal);font-weight:650}.section-head{display:flex;align-items:center;justify-content:space-between;gap:16px}.report pre{max-height:760px;margin-top:18px;padding:20px;overflow:auto;border-radius:8px;background:#f7f8f8;color:var(--text);font:13px/1.7 ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap}.form-error{color:var(--red)}@media(max-width:980px){.metric-grid{grid-template-columns:1fr 1fr}.provenance{grid-template-columns:1fr}}@media(max-width:560px){.metric-grid{grid-template-columns:1fr}.section-head{align-items:flex-start;flex-direction:column}.report pre{padding:14px}}
</style>

<template>
  <section class="page-stack">
    <header class="page-hero">
      <div><span class="eyebrow">BRAND PROJECT</span><h1>{{ project?.brand_name || '品牌项目' }}</h1><p>历史运行只读保留；新配置会创建新版本，不覆盖旧报告。</p></div>
      <DataSourceBadge v-if="project" :source="project.data_source" />
    </header>
    <div v-if="loading" class="panel">正在读取项目…</div>
    <div v-else-if="error" class="panel form-error">{{ error }}</div>
    <template v-else>
      <div class="panel action-panel">
        <div><h2>下一次分析</h2><p>{{ latest ? '基于最近版本继续补充更深诊断。' : '从最低信息开始一次快速摸底。' }}</p></div>
        <div class="actions">
          <el-button v-if="!latest" type="primary" :loading="creating" @click="start('reconnaissance')">开始快速摸底</el-button>
          <el-button v-else data-test="start-diagnostic" type="primary" :loading="creating" @click="start('diagnostic')">创建深度诊断版本</el-button>
          <el-button v-if="latest" :loading="creating" @click="start('incremental')">创建增量更新</el-button>
        </div>
      </div>
      <div class="panel">
        <div class="section-head"><div><span class="eyebrow">VERSION HISTORY</span><h2>分析历史</h2></div><span>{{ project.runs.length }} 个版本</span></div>
        <div v-if="!project.runs.length" class="empty">尚无分析运行；等待状态不会生成虚假结果。</div>
        <div v-for="run in project.runs" :key="run.id" class="run-row">
          <button @click="router.push(`/projects/${project.id}/runs/${run.id}`)"><strong>v{{ run.version }} · {{ runLabels[run.run_type] }}</strong><span>{{ statusLabels[run.status] || run.status }}</span><time>{{ formatTime(run.created_at) }}</time></button>
          <button v-if="run.parent_run_id" class="compare-link" @click="router.push(`/projects/${project.id}/compare/${run.parent_run_id}/${run.id}`)">比较父版本</button>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import DataSourceBadge from '@/components/DataSourceBadge.vue'
import { workbenchApi } from '@/api/workbench'

const route = useRoute(), router = useRouter(), project = ref(null), loading = ref(true), creating = ref(false), error = ref('')
const latest = computed(() => project.value?.runs?.[0] || null)
const runLabels = { reconnaissance: '快速摸底', diagnostic: '深度诊断', incremental: '增量更新' }
const statusLabels = { pending: '等待开始', running: '执行中', waiting_for_user: '等待用户', partial: '部分完成', completed: '已完成', failed: '失败' }
const formatTime = value => value ? new Date(value).toLocaleString('zh-CN') : '未知'
async function load(){try{project.value=await workbenchApi.project(route.params.projectId)}catch{error.value='无法读取品牌项目。'}finally{loading.value=false}}
async function start(runType){if(creating.value)return;creating.value=true;error.value='';try{const payload={run_type:runType,input_snapshot:{source:'project_home'}};if(latest.value)payload.parent_run_id=latest.value.id;const run=await workbenchApi.createRun(Number(route.params.projectId),payload);router.push(`/projects/${route.params.projectId}/runs/${run.id}`)}catch(cause){error.value=cause.response?.data?.detail||'无法创建分析版本。'}finally{creating.value=false}}
onMounted(load)
</script>

<style scoped>
.action-panel,.section-head{display:flex;align-items:center;justify-content:space-between;gap:18px}.action-panel p,.section-head>span,.run-row span,.run-row time,.empty{color:var(--text-muted)}.actions{display:flex;gap:10px;flex-wrap:wrap}.run-row{display:flex;align-items:center;gap:12px;width:100%;padding:12px 0;border-top:1px solid var(--border)}.run-row>button:first-child{display:grid;grid-template-columns:minmax(220px,1fr) auto auto;align-items:center;gap:18px;flex:1;padding:4px 0;border:0;background:transparent;text-align:left;cursor:pointer}.run-row strong{color:var(--text)}.compare-link{border:0;background:transparent;color:var(--teal);font-weight:650;cursor:pointer}.empty{padding:28px 0;text-align:center}.form-error{color:var(--red)}@media(max-width:640px){.action-panel,.section-head{align-items:flex-start;flex-direction:column}.actions,.actions button{width:100%}.run-row{align-items:flex-start;flex-direction:column}.run-row>button:first-child{width:100%;grid-template-columns:1fr auto}.run-row time{grid-column:1/-1;margin:0}}
</style>

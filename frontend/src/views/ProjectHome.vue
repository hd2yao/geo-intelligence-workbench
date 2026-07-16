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
      <div class="panel expert-panel">
        <div class="section-head"><div><span class="eyebrow">EXPERT SETTINGS</span><h2>后续补充配置</h2></div><button class="text-button" @click="expertOpen=!expertOpen">{{expertOpen?'收起':'展开'}}</button></div>
        <p>竞品、信源范围和平台可在后续补充；保存后创建新版本，旧运行不变。</p>
        <div v-if="expertOpen" class="expert-form">
          <label><span>行业/品类</span><input v-model.trim="expert.industry" placeholder="例如：家用净水" /></label>
          <label><span>竞品（逗号分隔）</span><input v-model="expert.competitors" placeholder="竞品甲，竞品乙" /></label>
          <label><span>信源范围</span><input v-model="expert.source_scope" placeholder="official，media，community" /></label>
          <label><span>优先平台</span><input v-model="expert.platforms" placeholder="DeepSeek，豆包" /></label>
          <label><span>重复次数</span><input v-model.number="expert.repetitions" type="number" min="1" max="10" /></label>
          <button class="primary-action" :disabled="creating" @click="saveAndIncrement">保存并创建增量版本</button>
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
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import DataSourceBadge from '@/components/DataSourceBadge.vue'
import { workbenchApi } from '@/api/workbench'

const route = useRoute(), router = useRouter(), project = ref(null), loading = ref(true), creating = ref(false), error = ref('')
const expertOpen=ref(false),expert=reactive({industry:'',competitors:'',source_scope:'official, media, community',platforms:'',repetitions:1})
const latest = computed(() => project.value?.runs?.[0] || null)
const runLabels = { reconnaissance: '快速摸底', diagnostic: '深度诊断', incremental: '增量更新' }
const statusLabels = { pending: '等待开始', running: '执行中', waiting_for_user: '等待用户', partial: '部分完成', completed: '已完成', failed: '失败' }
const formatTime = value => value ? new Date(value).toLocaleString('zh-CN') : '未知'
const split=value=>value.split(/[,，]/).map(item=>item.trim()).filter(Boolean)
async function load(){try{project.value=await workbenchApi.project(route.params.projectId);const settings=project.value.settings||{};expert.industry=settings.industry||'';expert.competitors=(settings.competitors||[]).join(', ');expert.source_scope=(settings.source_scope||['official','media','community']).join(', ');expert.platforms=(settings.platforms||[]).join(', ');expert.repetitions=settings.repetitions||1}catch{error.value='无法读取品牌项目。'}finally{loading.value=false}}
async function start(runType){if(creating.value)return;creating.value=true;error.value='';try{const payload={run_type:runType,input_snapshot:{source:'project_home'}};if(latest.value)payload.parent_run_id=latest.value.id;const run=await workbenchApi.createRun(Number(route.params.projectId),payload);router.push(`/projects/${route.params.projectId}/runs/${run.id}`)}catch(cause){error.value=cause.response?.data?.detail||'无法创建分析版本。'}finally{creating.value=false}}
async function saveAndIncrement(){if(!latest.value||creating.value)return;creating.value=true;error.value='';const settings={industry:expert.industry||null,competitors:split(expert.competitors),source_scope:split(expert.source_scope),platforms:split(expert.platforms),repetitions:Number(expert.repetitions)||1};try{await workbenchApi.updateProject(Number(route.params.projectId),settings);const run=await workbenchApi.createRun(Number(route.params.projectId),{run_type:'incremental',parent_run_id:latest.value.id,input_snapshot:{source:'expert_update',...settings}});router.push(`/projects/${route.params.projectId}/runs/${run.id}`)}catch(cause){error.value=cause.response?.data?.detail||'无法保存专家配置。'}finally{creating.value=false}}
onMounted(load)
</script>

<style scoped>
.action-panel,.section-head{display:flex;align-items:center;justify-content:space-between;gap:18px}.action-panel p,.section-head>span,.run-row span,.run-row time,.empty,.expert-panel>p{color:var(--text-muted)}.actions{display:flex;gap:10px;flex-wrap:wrap}.text-button,.compare-link{border:0;background:transparent;color:var(--teal);font-weight:650;cursor:pointer}.expert-form{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:18px}.expert-form label{display:grid;gap:7px;color:var(--text-muted);font-size:10px}.expert-form input{min-height:40px;padding:0 10px;border:1px solid var(--border);border-radius:7px}.primary-action{align-self:end;min-height:40px;border:0;border-radius:7px;background:var(--teal);color:#fff;font-weight:700;cursor:pointer}.run-row{display:flex;align-items:center;gap:12px;width:100%;padding:12px 0;border-top:1px solid var(--border)}.run-row>button:first-child{display:grid;grid-template-columns:minmax(220px,1fr) auto auto;align-items:center;gap:18px;flex:1;padding:4px 0;border:0;background:transparent;text-align:left;cursor:pointer}.run-row strong{color:var(--text)}.empty{padding:28px 0;text-align:center}.form-error{color:var(--red)}@media(max-width:640px){.action-panel,.section-head{align-items:flex-start;flex-direction:column}.actions,.actions button{width:100%}.expert-form{grid-template-columns:1fr}.run-row{align-items:flex-start;flex-direction:column}.run-row>button:first-child{width:100%;grid-template-columns:1fr auto}.run-row time{grid-column:1/-1;margin:0}}
</style>

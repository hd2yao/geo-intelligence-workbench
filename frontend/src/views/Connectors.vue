<template>
  <ViewState :loading="loading" :error="error" @retry="loadData">
    <div v-if="connectors" class="page-stack platform-page">
      <section class="page-hero compact-hero">
        <div>
          <div class="hero-meta"><span>AI PLATFORM COVERAGE</span><span class="coverage-pill">国内 {{ connectors.summary.domestic }} · 海外 {{ connectors.summary.global }}</span></div>
          <h1>AI 平台能力矩阵</h1>
          <p>按消费端原生搜索、开发者 API 和数据导入分层管理。平台名称相同，也不会把 API 回答误算成消费端搜索结果。</p>
        </div>
        <div class="hero-actions"><el-button @click="importVisible = true"><el-icon><Upload /></el-icon>导入样本</el-button><el-button type="primary" @click="openNioCase">查看蔚来验证 <el-icon><ArrowRight /></el-icon></el-button></div>
      </section>

      <section class="truth-banner">
        <span><el-icon><WarningFilled /></el-icon></span>
        <div><strong>能力已建档，不等于已经真实测过</strong><p>只有 DeepSeek 显示“参考案例可用”；其他原生平台在获得浏览器授权前不会产生样本。页面中的权重是项目内默认配置，可按行业与市场调整，不代表客观市场份额。</p></div>
        <DataSourceBadge source="reference_import" />
      </section>

      <section class="connector-overview">
        <article><span>国内平台</span><strong>{{ connectors.summary.domestic }}</strong><small>DeepSeek / 豆包 / 千问 / 元宝 / 文心 / Kimi</small></article>
        <article><span>海外平台</span><strong>{{ connectors.summary.global }}</strong><small>ChatGPT Search 权重最高，Gemini 次之</small></article>
        <article><span>已有可审阅案例</span><strong class="safe">{{ connectors.summary.reference_available }}</strong><small>蔚来 · DeepSeek · 20 条公开样本</small></article>
        <article><span>等待真实授权</span><strong class="warn">{{ connectors.summary.awaiting_authorization }}</strong><small>未授权平台不会伪造测试结果</small></article>
      </section>

      <section class="platform-toolbar panel">
        <div class="market-tabs" role="tablist" aria-label="平台市场筛选">
          <button v-for="item in marketTabs" :key="item.value" type="button" :class="{ active: market === item.value }" @click="market = item.value">{{ item.label }} <span>{{ item.count }}</span></button>
        </div>
        <div class="surface-legend"><span><i class="native" />原生搜索</span><span><i class="api" />API 通道</span><span><i class="reference" />参考数据</span></div>
      </section>

      <section v-for="group in visibleGroups" :key="group.market" class="market-section">
        <header class="market-header">
          <div><span class="eyebrow">{{ group.eyebrow }}</span><h2>{{ group.title }}</h2><p>{{ group.description }}</p></div>
          <span>{{ group.items.length }} 个平台</span>
        </header>
        <div class="platform-grid">
          <article v-for="item in group.items" :key="item.id" class="platform-card" :class="{ featured: item.name === 'ChatGPT Search', reference: item.status === 'reference_available' }">
            <header class="platform-card-head">
              <span class="platform-mark" :class="item.market">{{ shortName(item.name) }}</span>
              <div><strong>{{ item.name }}</strong><small>{{ item.vendor }} · {{ surfaceText(item.surface) }}</small></div>
              <span class="weight-chip"><small>默认权重</small><b>{{ item.default_weight }}</b></span>
            </header>
            <div class="status-line"><span class="connector-status" :class="statusClass(item.status)"><i />{{ statusText(item.status) }}</span><span>{{ authText(item.auth_type) }}</span></div>
            <div class="capability-matrix">
              <span :class="capabilityClass(item.capabilities.native_search)"><el-icon><Search /></el-icon>原生搜索<strong>{{ capabilityText(item.capabilities.native_search) }}</strong></span>
              <span :class="capabilityClass(item.capabilities.citations)"><el-icon><Link /></el-icon>引用来源<strong>{{ capabilityText(item.capabilities.citations) }}</strong></span>
              <span :class="capabilityClass(item.capabilities.api)"><el-icon><Connection /></el-icon>API<strong>{{ capabilityText(item.capabilities.api) }}</strong></span>
            </div>
            <p>{{ item.note }}</p>
            <footer>
              <DataSourceBadge :source="item.data_source" />
              <button v-if="item.status === 'reference_available'" type="button" @click="openNioCase">打开案例 <el-icon><ArrowRight /></el-icon></button>
              <button v-else-if="item.status === 'awaiting_secret'" type="button" @click="openSecretDialog(item)">配置 Secret Ref</button>
              <button v-else type="button" @click="openDetail(item)">查看接入边界</button>
            </footer>
          </article>
        </div>
      </section>

      <section class="connection-principles">
        <article><span>01</span><div><strong>原生表面优先</strong><p>品牌可见性结论以用户实际看到的消费端搜索回答为准。</p></div></article>
        <article><span>02</span><div><strong>API 单独成组</strong><p>API 适合稳定批量运行，但模型、搜索工具和产品界面必须单独标记。</p></div></article>
        <article><span>03</span><div><strong>来源不可丢失</strong><p>公开案例、手工导入和实时采样都必须保存平台、时间、Prompt 与授权来源。</p></div></article>
      </section>
    </div>

    <el-dialog v-model="detailVisible" :title="activeConnector?.name || '平台接入边界'" width="min(540px, 92vw)">
      <div v-if="activeConnector" class="detail-dialog">
        <DataSourceBadge :source="activeConnector.data_source" />
        <h3>{{ statusText(activeConnector.status) }}</h3>
        <p>{{ activeConnector.note }}</p>
        <dl><div><dt>产品表面</dt><dd>{{ surfaceText(activeConnector.surface) }}</dd></div><div><dt>授权方式</dt><dd>{{ authText(activeConnector.auth_type) }}</dd></div><div><dt>运行规则</dt><dd>授权、验证码与平台条款确认后，才允许创建真实样本。</dd></div></dl>
      </div>
      <template #footer><el-button @click="detailVisible = false">关闭</el-button><el-button type="primary" disabled>等待授权接入</el-button></template>
    </el-dialog>

    <el-dialog v-model="secretVisible" title="配置 Secret Ref" width="min(480px, 92vw)">
      <div class="dialog-copy"><p>为 <strong>{{ activeConnector?.name }}</strong> 指定环境变量或密钥库引用。这里不接受真实密钥值。</p><label>Secret Ref</label><el-input v-model="secretRef" placeholder="env:OPENAI_API_KEY" /><small>支持 <code>env:</code> 或 <code>vault:</code> 前缀。</small></div>
      <template #footer><el-button @click="secretVisible = false">取消</el-button><el-button type="primary" :loading="saving" @click="saveSecretRef">保存引用</el-button></template>
    </el-dialog>

    <el-dialog v-model="importVisible" title="导入真实或公开平台样本" width="min(560px, 92vw)">
      <div class="import-placeholder"><span><el-icon><DocumentAdd /></el-icon></span><h3>样本导入合同</h3><p>必须包含 Prompt、平台产品表面、采样时间、回答或明确标注的摘要、引用链接、数据许可与授权来源。系统不会把参考数据标成实时测评。</p><div><strong>JSONL / CSV</strong><small>建议单批不超过 5,000 条</small></div></div>
      <template #footer><el-button @click="importVisible = false">关闭</el-button><el-button type="primary" disabled>选择文件（生产接入项）</el-button></template>
    </el-dialog>
  </ViewState>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { geoApi } from '@/api/geo'
import { useAppStore } from '@/stores/app'
import DataSourceBadge from '@/components/DataSourceBadge.vue'
import ViewState from '@/components/ViewState.vue'

const router = useRouter()
const appStore = useAppStore()
const loading = ref(true)
const error = ref('')
const connectors = ref(null)
const market = ref('all')
const secretVisible = ref(false)
const detailVisible = ref(false)
const importVisible = ref(false)
const activeConnector = ref(null)
const secretRef = ref('')
const saving = ref(false)

const marketTabs = computed(() => [
  { value: 'all', label: '全部平台', count: (connectors.value?.summary.domestic || 0) + (connectors.value?.summary.global || 0) },
  { value: 'domestic', label: '国内', count: connectors.value?.summary.domestic || 0 },
  { value: 'global', label: '海外', count: connectors.value?.summary.global || 0 },
  { value: 'infrastructure', label: '执行与导入', count: connectors.value?.items.filter(item => !['domestic', 'global'].includes(item.market)).length || 0 }
])

const groups = computed(() => [
  { market: 'domestic', eyebrow: 'CHINA MARKET', title: '国内 AI 搜索平台', description: '优先覆盖用户真实使用的消费端产品，并保留各自原生检索差异。', items: connectors.value?.items.filter(item => item.market === 'domestic') || [] },
  { market: 'global', eyebrow: 'GLOBAL MARKET', title: '海外 AI 搜索平台', description: 'ChatGPT Search 作为默认高权重入口，同时补齐 Gemini、Perplexity 与 Claude。', items: connectors.value?.items.filter(item => item.market === 'global') || [] },
  { market: 'infrastructure', eyebrow: 'EXECUTION LAYER', title: '执行与数据导入', description: 'API 和导入通道为实验提供规模化能力，但不替代消费端原生结果。', items: connectors.value?.items.filter(item => !['domestic', 'global'].includes(item.market)) || [] }
])
const visibleGroups = computed(() => groups.value.filter(group => market.value === 'all' || group.market === market.value))

async function loadData() {
  loading.value = true
  error.value = ''
  try {
    await appStore.initProjects()
    connectors.value = await geoApi.connectors()
  } catch (e) {
    error.value = e.response?.data?.detail || '无法读取平台能力矩阵'
  } finally {
    loading.value = false
  }
}

function openNioCase() {
  const project = appStore.projects.find(item => item.brand_name === '蔚来')
  if (project) appStore.setActiveProject(project.brand_id)
  router.push('/reports')
}
function openDetail(item) { activeConnector.value = item; detailVisible.value = true }
function openSecretDialog(item) { activeConnector.value = item; secretRef.value = item.secret_ref || ''; secretVisible.value = true }
async function saveSecretRef() {
  saving.value = true
  try {
    const updated = await geoApi.updateSecretRef(activeConnector.value.id, secretRef.value)
    Object.assign(activeConnector.value, updated)
    secretVisible.value = false
    ElMessage.success('Secret Ref 已保存，未存储任何密钥值')
  } finally { saving.value = false }
}

const shortName = name => ({ 'ChatGPT Search': 'GPT', '通义千问': 'QW', '腾讯元宝': '元', '百度文心一言': '文', DeepSeek: 'DS', Gemini: 'G', Perplexity: 'P', Claude: 'C', Kimi: 'K', 豆包: '豆', 'OpenAI API': 'API', '手工样本导入': '入' }[name] || name.slice(0, 1))
const surfaceText = value => ({ consumer_search: '消费端原生搜索', developer_api: '开发者 API', dataset_import: '数据集导入' }[value] || value)
const statusText = value => ({ reference_available: '参考案例可用', awaiting_authorization: '等待原生授权', awaiting_secret: '等待 Secret Ref', ready: '可导入', configured: '已配置' }[value] || value)
const statusClass = value => value === 'reference_available' ? 'reference' : ['ready', 'configured'].includes(value) ? 'ready' : 'waiting'
const authText = value => ({ browser_session: '浏览器会话授权', secret_ref: 'Secret Ref', none: '无需平台凭证' }[value] || value)
const capabilityText = value => value === true ? '支持' : value === 'varies' ? '因回答而异' : '不适用'
const capabilityClass = value => value === true ? 'supported' : value === 'varies' ? 'varies' : 'unsupported'

onMounted(loadData)
</script>

<style scoped>
.coverage-pill { padding: 3px 7px; border-radius: 999px; color: var(--teal-dark); background: var(--teal-soft); letter-spacing: 0; }
.truth-banner { display: grid; grid-template-columns: 38px 1fr auto; gap: 12px; align-items: center; padding: 14px; color: #485e73; background: #f0f4f8; border: 1px solid #d6e0ea; border-radius: 10px; }.truth-banner > span:first-child { width: 34px; height: 34px; display: grid; place-items: center; color: #4f6d8e; background: #e0e9f2; border-radius: 8px; }.truth-banner p { margin-top: 4px; color: #687b8d; font-size: 11px; line-height: 1.55; }
.connector-overview { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }.connector-overview article { display: grid; grid-template-columns: 1fr auto; gap: 5px; padding: 15px; background: #fff; border: 1px solid var(--border); border-radius: 10px; }.connector-overview span { color: var(--text-muted); font-size: 11px; }.connector-overview strong { font-size: 21px; }.connector-overview small { grid-column: 1 / -1; color: var(--text-faint); font-size: 10px; line-height: 1.4; }.connector-overview .safe { color: var(--teal); }.connector-overview .warn { color: var(--amber); }
.platform-toolbar { padding: 9px 12px; display: flex; align-items: center; justify-content: space-between; gap: 14px; }.market-tabs { display: flex; gap: 4px; }.market-tabs button { display: flex; align-items: center; gap: 6px; border: 0; padding: 7px 10px; border-radius: 7px; color: var(--text-muted); background: transparent; cursor: pointer; }.market-tabs button.active { color: var(--teal-dark); background: var(--teal-soft); font-weight: 700; }.market-tabs span { color: var(--text-faint); font-size: 9px; }.surface-legend { display: flex; gap: 12px; color: var(--text-faint); font-size: 10px; }.surface-legend span { display: flex; align-items: center; gap: 5px; }.surface-legend i { width: 7px; height: 7px; border-radius: 50%; }.surface-legend i.native { background: var(--teal); }.surface-legend i.api { background: #587792; }.surface-legend i.reference { background: #7d6ca5; }
.market-section { display: grid; gap: 12px; }.market-header { display: flex; align-items: end; justify-content: space-between; gap: 16px; padding: 4px 2px 0; }.market-header h2 { margin: 5px 0 3px; font-size: 19px; }.market-header p { color: var(--text-muted); font-size: 11px; }.market-header > span { color: var(--text-faint); font-size: 10px; }
.platform-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }.platform-card { min-width: 0; padding: 16px; border: 1px solid var(--border); border-radius: 11px; background: #fff; box-shadow: var(--shadow-soft); }.platform-card.featured { border-color: #a8cbc6; box-shadow: inset 0 3px var(--teal); }.platform-card.reference { border-color: #bec9dc; box-shadow: inset 0 3px #63799a; }.platform-card-head { display: grid; grid-template-columns: 42px 1fr auto; gap: 10px; align-items: center; }.platform-mark { width: 40px; height: 40px; display: grid; place-items: center; border-radius: 11px; color: #fff; background: var(--navy); font-size: 11px; font-weight: 800; }.platform-mark.domestic { background: #176d66; }.platform-mark.global { background: #35536d; }.platform-card-head > div { display: grid; gap: 4px; min-width: 0; }.platform-card-head small { color: var(--text-faint); font-size: 9px; }.weight-chip { display: grid; gap: 1px; padding: 5px 7px; border-radius: 7px; background: #f3f5f4; text-align: right; }.weight-chip b { font-size: 15px; }.status-line { display: flex; align-items: center; justify-content: space-between; margin: 14px 0 10px; color: var(--text-faint); font-size: 9px; }.connector-status { display: flex; align-items: center; gap: 5px; font-size: 10px; }.connector-status i { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }.connector-status.reference { color: #567095; }.connector-status.ready { color: var(--teal); }.connector-status.waiting { color: var(--amber); }
.capability-matrix { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }.capability-matrix > span { display: grid; grid-template-columns: auto 1fr; gap: 4px; padding: 8px; border: 1px solid var(--border-soft); border-radius: 7px; color: var(--text-muted); font-size: 9px; }.capability-matrix strong { grid-column: 1 / -1; color: var(--text); font-size: 10px; }.capability-matrix .supported { background: #f4faf8; }.capability-matrix .supported .el-icon { color: var(--teal); }.capability-matrix .varies { background: #fff9f0; }.capability-matrix .varies .el-icon { color: var(--amber); }.capability-matrix .unsupported { opacity: .55; }.platform-card > p { min-height: 48px; margin: 12px 0; color: var(--text-muted); font-size: 10px; line-height: 1.55; }.platform-card footer { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding-top: 11px; border-top: 1px solid var(--border-soft); }.platform-card footer button { display: flex; align-items: center; gap: 4px; border: 0; color: var(--teal); background: transparent; font-size: 10px; cursor: pointer; }
.connection-principles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }.connection-principles article { display: grid; grid-template-columns: 28px 1fr; gap: 10px; padding: 14px; border: 1px solid var(--border); border-radius: 10px; background: #fff; }.connection-principles article > span { color: var(--teal); font-size: 9px; font-weight: 800; }.connection-principles p { margin-top: 4px; color: var(--text-muted); font-size: 10px; line-height: 1.5; }
.detail-dialog { display: grid; gap: 12px; }.detail-dialog h3 { font-size: 20px; }.detail-dialog > p { color: var(--text-muted); line-height: 1.6; }.detail-dialog dl { display: grid; border: 1px solid var(--border); border-radius: 8px; }.detail-dialog dl div { display: grid; grid-template-columns: 100px 1fr; gap: 10px; padding: 10px; border-top: 1px solid var(--border-soft); }.detail-dialog dl div:first-child { border-top: 0; }.detail-dialog dt { color: var(--text-faint); }.dialog-copy { display: grid; gap: 10px; }.dialog-copy p { color: var(--text-muted); line-height: 1.5; }.dialog-copy label { font-weight: 650; }.dialog-copy small { color: var(--text-faint); }.import-placeholder { display: grid; place-items: center; text-align: center; gap: 10px; padding: 18px; border: 1px dashed var(--border); border-radius: 10px; }.import-placeholder > span { width: 44px; height: 44px; display: grid; place-items: center; background: #edf4f2; color: var(--teal); border-radius: 12px; font-size: 21px; }.import-placeholder p { max-width: 430px; color: var(--text-muted); line-height: 1.6; }.import-placeholder > div { display: grid; gap: 4px; }.import-placeholder small { color: var(--text-faint); }
@media (max-width: 1180px) { .platform-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }.connector-overview { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 760px) { .truth-banner { grid-template-columns: 34px 1fr; }.truth-banner > .source-badge { grid-column: 2; }.platform-toolbar { align-items: flex-start; flex-direction: column; }.market-tabs { width: 100%; overflow-x: auto; }.market-tabs button { white-space: nowrap; }.surface-legend { flex-wrap: wrap; }.platform-grid { grid-template-columns: 1fr; }.connection-principles { grid-template-columns: 1fr; } }
@media (max-width: 460px) { .connector-overview { grid-template-columns: 1fr 1fr; gap: 8px; }.connector-overview article { padding: 12px; }.platform-card { padding: 14px; }.capability-matrix { gap: 4px; }.capability-matrix > span { padding: 7px 5px; } }
</style>

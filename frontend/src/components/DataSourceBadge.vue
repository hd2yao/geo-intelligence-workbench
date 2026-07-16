<template>
  <span class="source-badge" :class="`source-${source}`">
    <span class="source-dot" />{{ labels[source] || source }}
  </span>
</template>

<script setup>
defineProps({ source: { type: String, default: 'demo' } })

const labels = {
  demo: '演示数据',
  real_api: '真实 API',
  native_search: '原生检索',
  browser_native: '网页原生实测',
  manual: '手工导入',
  reference_import: '公开参考数据',
  public_web_research: '公开信源研究',
  live_web_research: '本次真实联网研究',
  research_snapshot: '研究快照'
}
</script>

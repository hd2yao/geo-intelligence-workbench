<template>
  <section class="quality-strip" aria-label="本次研究合同">
    <div class="quality-lead">
      <span class="eyebrow">MEASUREMENT CONTRACT</span>
      <strong>{{ title }}</strong>
    </div>
    <div class="quality-cell">
      <span>计划样本</span><strong>{{ quality.planned_samples }}</strong>
    </div>
    <div class="quality-cell good">
      <span>有效样本</span><strong>{{ quality.valid_samples }}</strong>
    </div>
    <div class="quality-cell warn">
      <span>失败样本</span><strong>{{ quality.failed_samples }}</strong>
    </div>
    <div class="quality-cell">
      <span>覆盖</span><strong>{{ quality.platform_count }} 平台 × {{ quality.repetitions }} 次</strong>
    </div>
    <DataSourceBadge :source="quality.data_source" />
  </section>
</template>

<script setup>
import DataSourceBadge from './DataSourceBadge.vue'

defineProps({
  title: { type: String, default: '最近一次基线研究' },
  quality: { type: Object, required: true }
})
</script>

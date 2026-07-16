<template>
  <div v-if="loading" class="view-state">
    <el-icon class="is-loading"><Loading /></el-icon>
    <p>正在装载研究证据…</p>
  </div>
  <div v-else-if="error" class="view-state error-state">
    <el-icon><WarningFilled /></el-icon>
    <h3>页面暂时无法读取</h3>
    <p>{{ error }}</p>
    <el-button type="primary" @click="$emit('retry')">重新加载</el-button>
  </div>
  <slot v-else />
</template>

<script setup>
defineProps({ loading: Boolean, error: { type: String, default: '' } })
defineEmits(['retry'])
</script>

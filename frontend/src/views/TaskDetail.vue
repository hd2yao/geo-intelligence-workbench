<template>
  <div class="page-container">
    <el-page-header @back="$router.push('/tasks')" content="任务详情" />

    <!-- 任务概览 -->
    <el-card style="margin-top: 20px">
      <el-descriptions :column="3" border>
        <el-descriptions-item label="任务ID">{{ task.id }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusType(task.status)">{{ statusText(task.status) }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="品牌">
          <el-link type="primary" @click="$router.push(`/brands/${task.brand_id}`)">
            {{ task.brand_name || '品牌#' + task.brand_id }}
          </el-link>
        </el-descriptions-item>
        <el-descriptions-item label="进度">
          <el-progress :percentage="task.progress_percent || 0" style="width: 200px" />
          {{ task.completed_questions }}/{{ task.total_questions || '-' }}
        </el-descriptions-item>
        <el-descriptions-item label="平台数">{{ task.total_platforms }}</el-descriptions-item>
        <el-descriptions-item label="预估费用">
          {{ task.estimated_cost ? `¥${task.estimated_cost.toFixed(3)}` : '-' }}
        </el-descriptions-item>
      </el-descriptions>

      <div style="margin-top: 16px">
        <el-button v-if="task.status === 'completed'" type="primary" @click="showReport = true">
          查看报告
        </el-button>
        <el-button @click="refresh">刷新状态</el-button>
      </div>
    </el-card>

    <!-- 报告摘要 -->
    <el-card v-if="task.status === 'completed' && report" style="margin-top: 20px">
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center">
          <span>报告摘要</span>
          <el-button link type="primary" @click="exportReport">导出 Markdown</el-button>
        </div>
      </template>

      <el-row :gutter="16">
        <el-col :span="4">
          <div class="stat-card">
            <div class="value info">{{ report.overall_score?.toFixed(1) || '-' }}</div>
            <div class="label">综合评分</div>
          </div>
        </el-col>
        <el-col :span="4">
          <div class="stat-card">
            <div class="value success">{{ ((report.brand_hit_rate || 0) * 100).toFixed(0) }}%</div>
            <div class="label">品牌命中率</div>
          </div>
        </el-col>
        <el-col :span="4">
          <div class="stat-card">
            <div class="value">{{ report.brand_hit_count || 0 }}/{{ report.total_questions || 0 }}</div>
            <div class="label">命中/总数</div>
          </div>
        </el-col>
        <el-col :span="4">
          <div class="stat-card">
            <div class="value">{{ report.positive_count || 0 }}</div>
            <div class="label">正面评价</div>
          </div>
        </el-col>
        <el-col :span="4">
          <div class="stat-card">
            <div class="value">{{ report.negative_count || 0 }}</div>
            <div class="label">负面评价</div>
          </div>
        </el-col>
        <el-col :span="4">
          <div class="stat-card">
            <div class="value">{{ report.avg_brand_position || '-' }}</div>
            <div class="label">平均位置</div>
          </div>
        </el-col>
      </el-row>

      <el-divider />
      <p style="color: #606266; line-height: 1.8">{{ report.summary }}</p>
    </el-card>

    <!-- 检测结果列表 -->
    <el-card style="margin-top: 20px">
      <template #header>
        <span>检测结果 ({{ results.length }})</span>
      </template>

      <el-table :data="results" stripe v-loading="loadingResults">
        <el-table-column type="index" width="50" />
        <el-table-column prop="question_text" label="问题" min-width="250" show-overflow-tooltip />
        <el-table-column prop="engine_name" label="平台" width="100" />
        <el-table-column label="品牌命中" width="100">
          <template #default="{ row }">
            <el-tag v-if="row.analysis?.brand_mentioned" type="success">命中</el-tag>
            <el-tag v-else type="info">未命中</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="位置" width="80">
          <template #default="{ row }">
            {{ row.analysis?.brand_position || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="情绪" width="80">
          <template #default="{ row }">
            <span :style="{ color: sentimentColor(row.analysis?.sentiment) }">
              {{ sentimentLabel(row.analysis?.sentiment) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="评分" width="80">
          <template #default="{ row }">
            {{ row.analysis?.brand_mentioned ? '✓' : '✗' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="showDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 详情对话框 -->
    <el-dialog v-model="showDetailDialog" title="检测详情" width="700px" top="5vh">
      <div v-if="selectedResult">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="问题" :span="2">{{ selectedResult.question_text }}</el-descriptions-item>
          <el-descriptions-item label="平台">{{ selectedResult.engine_name }}</el-descriptions-item>
          <el-descriptions-item label="Token">{{ selectedResult.total_tokens || '-' }}</el-descriptions-item>
          <el-descriptions-item label="耗时">{{ selectedResult.latency_ms }}ms</el-descriptions-item>
          <el-descriptions-item label="品牌命中">
            <el-tag :type="selectedResult.analysis?.brand_mentioned ? 'success' : 'info'">
              {{ selectedResult.analysis?.brand_mentioned ? '命中' : '未命中' }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="情绪">
            <span :style="{ color: sentimentColor(selectedResult.analysis?.sentiment) }">
              {{ sentimentLabel(selectedResult.analysis?.sentiment) }}
            </span>
          </el-descriptions-item>
          <el-descriptions-item label="推荐强度">
            {{ selectedResult.analysis?.recommendation_strength || '-' }}
          </el-descriptions-item>
        </el-descriptions>

        <el-divider content-position="left">AI 原始回答</el-divider>
        <el-input type="textarea" :rows="6" :model-value="selectedResult.raw_answer" readonly />

        <template v-if="selectedResult.analysis">
          <el-divider content-position="left">分析摘要</el-divider>
          <p>{{ selectedResult.analysis.answer_summary || '-' }}</p>

          <el-divider content-position="left">优化建议</el-divider>
          <el-alert
            v-if="selectedResult.analysis.improvement_suggestion"
            type="warning"
            :closable="false"
          >
            {{ selectedResult.analysis.improvement_suggestion }}
          </el-alert>
          <p v-else>-</p>

          <el-divider content-position="left">缺失话题</el-divider>
          <p>{{ selectedResult.analysis.missing_topics || '-' }}</p>
        </template>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { taskApi } from '@/api/task'
import { ElMessage } from 'element-plus'

const route = useRoute()
const taskId = route.params.id

const task = ref({})
const report = ref(null)
const results = ref([])
const loadingResults = ref(false)
const showDetailDialog = ref(false)
const selectedResult = ref(null)
const showReport = ref(false)

let pollTimer = null

onMounted(async () => {
  await refresh()
  // 如果任务在运行，轮询刷新
  pollTimer = setInterval(async () => {
    if (task.value.status === 'pending' || task.value.status === 'running') {
      await refresh()
    } else {
      clearInterval(pollTimer)
    }
  }, 5000)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})

const refresh = async () => {
  task.value = await taskApi.get(taskId)
  if (task.value.status === 'completed' && task.value.report_id) {
    try {
      report.value = await taskApi.getReport(taskId)
    } catch (e) {
      // 报告可能还没生成
    }
  }
  if (task.value.completed_questions > 0 || task.value.status === 'completed') {
    loadingResults.value = true
    try {
      results.value = await taskApi.getResults(taskId)
    } finally {
      loadingResults.value = false
    }
  }
}

const showDetail = (row) => {
  selectedResult.value = row
  showDetailDialog.value = true
}

const exportReport = () => {
  window.open(taskApi.exportReport(taskId), '_blank')
}

const statusType = (s) => ({
  pending: 'info', running: 'warning', completed: 'success', failed: 'danger'
}[s] || 'info')

const statusText = (s) => ({
  pending: '待执行', running: '执行中', completed: '已完成', failed: '失败'
}[s] || s)

const sentimentColor = (s) => ({
  positive: '#67c23a', neutral: '#909399', negative: '#f56c6c', not_found: '#909399'
}[s] || '#909399')

const sentimentLabel = (s) => ({
  positive: '正面', neutral: '中性', negative: '负面', not_found: '未提及'
}[s] || s || '-')
</script>

<style scoped>
.stat-card {
  text-align: center;
  padding: 16px 8px;
}
.stat-card .value {
  font-size: 28px;
  font-weight: 600;
  margin-bottom: 8px;
}
.stat-card .value.success { color: #67c23a; }
.stat-card .value.warning { color: #e6a23c; }
.stat-card .value.danger { color: #f56c6c; }
.stat-card .value.info { color: #409eff; }
.stat-card .label {
  font-size: 13px;
  color: #909399;
}
</style>

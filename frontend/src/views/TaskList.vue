<template>
  <div class="page-container">
    <div class="page-header">
      <h2 class="page-title">检测任务</h2>
      <el-button type="primary" @click="$router.push('/tasks/create')">新建检测</el-button>
    </div>

    <el-card>
      <el-table :data="tasks" stripe v-loading="loading">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="brand_name" label="品牌" min-width="120">
          <template #default="{ row }">
            <el-link type="primary" @click="$router.push(`/brands/${row.brand_id}`)">
              {{ row.brand_name || '品牌#' + row.brand_id }}
            </el-link>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)">{{ statusText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="completed_questions" label="进度" width="180">
          <template #default="{ row }">
            <el-progress
              :percentage="row.progress_percent || 0"
              :status="row.status === 'completed' ? 'success' : row.status === 'failed' ? 'exception' : undefined"
            />
            <span style="font-size: 12px; color: #909399">
              {{ row.completed_questions }}/{{ row.total_questions || '-' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="total_platforms" label="平台数" width="80">
          <template #default="{ row }">{{ row.total_platforms || '-' }}</template>
        </el-table-column>
        <el-table-column prop="estimated_cost" label="预估费用" width="100">
          <template #default="{ row }">
            {{ row.estimated_cost ? `¥${row.estimated_cost.toFixed(3)}` : '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="170">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="$router.push(`/tasks/${row.id}`)">
              {{ row.status === 'completed' ? '查看报告' : '查看' }}
            </el-button>
            <el-button link type="danger" @click="handleDelete(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { taskApi } from '@/api/task'
import { ElMessage, ElMessageBox } from 'element-plus'
import dayjs from 'dayjs'

const tasks = ref([])
const loading = ref(false)

onMounted(async () => {
  loading.value = true
  try {
    tasks.value = await taskApi.list()
  } finally {
    loading.value = false
  }
})

const statusType = (s) => ({
  pending: 'info', running: 'warning', completed: 'success', failed: 'danger', partial: 'warning'
}[s] || 'info')

const statusText = (s) => ({
  pending: '待执行', running: '执行中', completed: '已完成', failed: '失败', partial: '部分完成'
}[s] || s)

const formatTime = (t) => t ? dayjs(t).format('YYYY-MM-DD HH:mm') : '-'

const handleDelete = async (id) => {
  await ElMessageBox.confirm('确定要删除这个任务吗？', '提示', { type: 'warning' })
  await taskApi.delete(id)
  ElMessage.success('删除成功')
  tasks.value = await taskApi.list()
}
</script>

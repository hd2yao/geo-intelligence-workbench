<template>
  <div class="page-container">
    <el-page-header @back="$router.push('/tasks')" content="新建检测任务" />

    <el-card style="margin-top: 20px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="120px">
        <el-form-item label="选择品牌" prop="brand_id">
          <el-select v-model="form.brand_id" placeholder="请选择品牌" style="width: 400px" @change="onBrandChange">
            <el-option v-for="b in brands" :key="b.id" :label="b.name" :value="b.id" />
          </el-select>
        </el-form-item>

        <el-form-item label="问题分组" prop="question_group_id">
          <el-select v-model="form.question_group_id" placeholder="请先选择品牌" style="width: 400px" @change="onGroupChange">
            <el-option
              v-for="g in questionGroups"
              :key="g.id"
              :label="`${g.name} (${g.question_count}个问题)`"
              :value="g.id"
            />
          </el-select>
          <div v-if="questionGroups.length > 0" style="margin-top: 8px; color: #909399; font-size: 13px">
            共 {{ activeGroupQuestionCount }} 个问题，已启用 {{ activeGroupEnabledCount }} 个
          </div>
        </el-form-item>

        <el-form-item label="AI 平台" prop="engine_ids">
          <el-checkbox-group v-model="form.engine_ids">
            <el-checkbox v-for="e in engines" :key="e.id" :label="e.id" :value="e.id">
              {{ e.name }} ({{ e.model_id }})
            </el-checkbox>
          </el-checkbox-group>
        </el-form-item>

        <el-form-item label="问题数量限制" prop="max_questions">
          <el-input-number v-model="form.max_questions" :min="1" :max="200" />
          <span style="margin-left: 12px; color: #909399; font-size: 13px">
            设为 0 表示不限制
          </span>
        </el-form-item>

        <el-form-item>
          <el-alert
            v-if="estimate"
            type="info"
            :closable="false"
            style="max-width: 600px"
          >
            <template #title>
              预估信息：
              约 {{ estimate.questions }} 个问题 × {{ estimate.platforms }} 个平台
              = {{ estimate.total }} 次 API 调用，预估费用约 ¥{{ estimate.cost }}
            </template>
          </el-alert>
        </el-form-item>

        <el-form-item>
          <el-button type="primary" :loading="submitting" size="large" @click="handleSubmit">
            开始检测
          </el-button>
          <el-button size="large" @click="$router.push('/tasks')">取消</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { brandApi } from '@/api/brand'
import { questionApi } from '@/api/question'
import { engineApi } from '@/api/engine'
import { taskApi } from '@/api/task'
import { ElMessage } from 'element-plus'

const router = useRouter()
const formRef = ref()
const submitting = ref(false)

const brands = ref([])
const questionGroups = ref([])
const engines = ref([])

const form = reactive({
  brand_id: null,
  question_group_id: null,
  engine_ids: [],
  max_questions: 50
})

const rules = {
  brand_id: [{ required: true, message: '请选择品牌', trigger: 'change' }],
  question_group_id: [{ required: true, message: '请选择问题分组', trigger: 'change' }]
}

const activeGroupQuestionCount = computed(() => {
  const g = questionGroups.value.find(g => g.id === form.question_group_id)
  return g?.question_count || 0
})

const activeGroupEnabledCount = computed(() => {
  // 简化：默认全部启用
  return activeGroupQuestionCount.value
})

const estimate = computed(() => {
  if (!form.question_group_id || !form.engine_ids.length) return null
  const questions = Math.min(form.max_questions || 9999, activeGroupQuestionCount.value)
  const platforms = form.engine_ids.length
  const total = questions * platforms
  return {
    questions,
    platforms,
    total,
    cost: (total * 0.003).toFixed(3)
  }
})

onMounted(async () => {
  brands.value = await brandApi.list()
  engines.value = await engineApi.list()
  // 默认选中所有活跃平台
  form.engine_ids = engines.value.filter(e => e.is_active).map(e => e.id)
})

const onBrandChange = async (brandId) => {
  form.question_group_id = null
  const allGroups = await questionApi.listGroups()
  questionGroups.value = allGroups.filter(g => g.brand_id === brandId)
}

const onGroupChange = () => {
  // 重新计算预估
}

const handleSubmit = async () => {
  await formRef.value.validate()
  submitting.value = true
  try {
    const result = await taskApi.create({
      brand_id: form.brand_id,
      question_group_id: form.question_group_id,
      engine_ids: form.engine_ids,
      max_questions: form.max_questions || 50
    })
    ElMessage.success('任务已创建，正在后台执行')
    router.push(`/tasks/${result.id}`)
  } finally {
    submitting.value = false
  }
}
</script>

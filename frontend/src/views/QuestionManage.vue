<template>
  <div class="page-container">
    <div class="page-header">
      <h2 class="page-title">问题库管理</h2>
      <el-button type="primary" @click="handleCreateGroup">新建分组</el-button>
    </div>

    <el-row :gutter="16">
      <!-- 分组列表 -->
      <el-col :span="6">
        <el-card class="group-list-card">
          <template #header>
            <span>问题分组</span>
          </template>
          <el-menu :default-active="activeGroupId + ''" @select="selectGroup">
            <el-menu-item v-for="g in groups" :key="g.id" :index="g.id + ''">
              <span>{{ g.name }}</span>
              <el-badge :value="g.question_count" class="badge" />
            </el-menu-item>
          </el-menu>
        </el-card>
      </el-col>

      <!-- 问题列表 -->
      <el-col :span="18">
        <el-card v-if="activeGroupId">
          <template #header>
            <div class="card-header">
              <span>{{ activeGroupName }}</span>
              <div>
                <el-button type="primary" size="small" @click="showBatchDialog = true">批量添加</el-button>
                <el-button type="success" size="small" @click="showSingleDialog = true">单条添加</el-button>
              </div>
            </div>
          </template>
          <el-table :data="questions" stripe>
            <el-table-column type="index" width="60" />
            <el-table-column prop="text" label="问题内容" min-width="300" show-overflow-tooltip />
            <el-table-column prop="intent_type" label="意图类型" width="120">
              <template #default="{ row }">
                <el-tag size="small">{{ intentLabel(row.intent_type) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="priority" label="优先级" width="80">
              <template #default="{ row }">
                <el-rate v-model="row.priority" :max="10" disabled size="small" />
              </template>
            </el-table-column>
            <el-table-column prop="is_active" label="启用" width="60">
              <template #default="{ row }">
                <el-switch v-model="row.is_active" @change="toggleActive(row)" />
              </template>
            </el-table-column>
            <el-table-column label="操作" width="120">
              <template #default="{ row }">
                <el-button link type="primary" @click="editQuestion(row)">编辑</el-button>
                <el-button link type="danger" @click="deleteQuestion(row.id)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
        <el-empty v-else description="请选择一个分组" />
      </el-col>
    </el-row>

    <!-- 新建分组 -->
    <el-dialog v-model="showGroupDialog" title="新建分组" width="400px">
      <el-form :model="groupForm" label-width="80px">
        <el-form-item label="分组名称">
          <el-input v-model="groupForm.name" placeholder="如：适老化产品问题" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="groupForm.description" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="所属品牌">
          <el-select v-model="groupForm.brand_id" placeholder="请选择品牌" style="width: 100%">
            <el-option v-for="b in brands" :key="b.id" :label="b.name" :value="b.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showGroupDialog = false">取消</el-button>
        <el-button type="primary" @click="handleCreateGroupSubmit">创建</el-button>
      </template>
    </el-dialog>

    <!-- 单条添加 -->
    <el-dialog v-model="showSingleDialog" title="添加问题" width="600px">
      <el-form :model="singleForm" label-width="100px">
        <el-form-item label="问题内容" required>
          <el-input v-model="singleForm.text" type="textarea" :rows="2" placeholder="用户会问 AI 的自然语言问题" />
        </el-form-item>
        <el-form-item label="意图类型">
          <el-select v-model="singleForm.intent_type" style="width: 100%">
            <el-option v-for="t in intentTypes" :key="t.value" :label="t.label" :value="t.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="优先级">
          <el-slider v-model="singleForm.priority" :min="1" :max="10" show-stops />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showSingleDialog = false">取消</el-button>
        <el-button type="primary" @click="handleAddSingle">添加</el-button>
      </template>
    </el-dialog>

    <!-- 批量添加 -->
    <el-dialog v-model="showBatchDialog" title="批量添加问题" width="700px">
      <el-alert type="info" :closable="false" style="margin-bottom: 16px">
        每行一个问题，支持设置优先级：用 "问题内容 [优先级]" 格式，如："哪个品牌的智能养老产品好 [8]"
      </el-alert>
      <el-input v-model="batchText" type="textarea" :rows="10" placeholder="适合老年人的智能设备有哪些 [10]
上海有哪些适老化改造方案 [9]
老人防跌倒监测产品推荐 [8]" />
      <template #footer>
        <el-button @click="showBatchDialog = false">取消</el-button>
        <el-button type="primary" @click="handleAddBatch">批量添加</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'
import { brandApi } from '@/api/brand'
import { questionApi } from '@/api/question'
import { ElMessage } from 'element-plus'

const route = useRoute()

const groups = ref([])
const brands = ref([])
const questions = ref([])
const activeGroupId = ref(null)
const showGroupDialog = ref(false)
const showSingleDialog = ref(false)
const showBatchDialog = ref(false)
const batchText = ref('')

const groupForm = reactive({ name: '', description: '', brand_id: null })
const singleForm = reactive({ text: '', intent_type: 'recommendation', priority: 5 })

const activeGroupName = computed(() => {
  const g = groups.value.find(g => g.id === activeGroupId.value)
  return g?.name || ''
})

const intentTypes = [
  { label: '推荐类', value: 'recommendation' },
  { label: '对比类', value: 'comparison' },
  { label: '科普类', value: 'education' },
  { label: '购买类', value: 'purchase' },
  { label: '解决方案', value: 'solution' }
]

const intentLabel = (t) => intentTypes.find(it => it.value === t)?.label || t

onMounted(async () => {
  brands.value = await brandApi.list()
  groups.value = await questionApi.listGroups()

  // 如果 URL 有 groupId 参数，自动选中
  const urlGroupId = route.query.groupId
  if (urlGroupId) {
    selectGroup(parseInt(urlGroupId))
  }
})

const selectGroup = async (id) => {
  activeGroupId.value = id
  questions.value = await questionApi.listQuestions(id)
}

const handleCreateGroup = () => {
  // 如果有 URL 参数中的 brandId，自动填入
  if (route.query.brandId) {
    groupForm.brand_id = parseInt(route.query.brandId)
  }
  showGroupDialog.value = true
}

const handleCreateGroupSubmit = async () => {
  if (!groupForm.name || !groupForm.brand_id) {
    ElMessage.warning('请填写分组名称并选择品牌')
    return
  }
  await questionApi.createGroup({ ...groupForm })
  ElMessage.success('创建成功')
  showGroupDialog.value = false
  groups.value = await questionApi.listGroups()
  Object.assign(groupForm, { name: '', description: '', brand_id: null })
}

const handleAddSingle = async () => {
  if (!singleForm.text) return
  await questionApi.createQuestions([{ ...singleForm, group_id: activeGroupId.value }])
  ElMessage.success('添加成功')
  showSingleDialog.value = false
  questions.value = await questionApi.listQuestions(activeGroupId.value)
  groups.value = await questionApi.listGroups()
  Object.assign(singleForm, { text: '', intent_type: 'recommendation', priority: 5 })
}

const handleAddBatch = async () => {
  const lines = batchText.value.split('\n').filter(l => l.trim())
  const items = lines.map(line => {
    const match = line.match(/^(.+?)\s*\[(\d+)\]\s*$/)
    if (match) {
      return { text: match[1].trim(), intent_type: 'recommendation', priority: parseInt(match[2]), group_id: activeGroupId.value }
    }
    return { text: line.trim(), intent_type: 'recommendation', priority: 5, group_id: activeGroupId.value }
  }).filter(i => i.text)

  if (!items.length) return
  await questionApi.createQuestions(items)
  ElMessage.success(`成功添加 ${items.length} 个问题`)
  showBatchDialog.value = false
  questions.value = await questionApi.listQuestions(activeGroupId.value)
  groups.value = await questionApi.listGroups()
  batchText.value = ''
}

const toggleActive = async (row) => {
  await questionApi.updateQuestion(row.id, { is_active: row.is_active })
}

const deleteQuestion = async (id) => {
  await questionApi.deleteQuestion(id)
  ElMessage.success('删除成功')
  questions.value = await questionApi.listQuestions(activeGroupId.value)
  groups.value = await questionApi.listGroups()
}

const editQuestion = (row) => {
  singleForm.text = row.text
  singleForm.intent_type = row.intent_type
  singleForm.priority = row.priority
  showSingleDialog.value = true
}
</script>

<style scoped>
.group-list-card {
  min-height: 400px;
}
.badge {
  margin-left: 8px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>

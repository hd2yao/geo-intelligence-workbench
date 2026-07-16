<template>
  <div class="page-container">
    <div class="page-header">
      <h2 class="page-title">AI 平台配置</h2>
      <el-button type="primary" @click="showDialog = true">添加平台</el-button>
    </div>

    <el-alert type="info" :closable="false" style="margin-bottom: 20px">
      <template #title>
        配置说明：<br>
        1. 本系统使用火山引擎 OpenAI 兼容接口，共用同一个 API Key<br>
        2. <strong>检测模型</strong>（豆包）：用于批量检测，回答用户问题<br>
        3. <strong>分析模型</strong>（DeepSeek）：用于二次分析，判断情绪和生成建议<br>
        4. 请在火山引擎控制台获取 API Key，并确认模型 ID
      </template>
    </el-alert>

    <el-card>
      <el-table :data="engines" stripe>
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="名称" width="120">
          <template #default="{ row }">
            <el-tag>{{ row.name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="purpose" label="用途" width="100">
          <template #default="{ row }">
            <el-tag :type="row.purpose === 'detection' ? 'primary' : 'success'" size="small">
              {{ row.purpose === 'detection' ? '检测' : '分析' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="model_id" label="模型 ID" min-width="200" show-overflow-tooltip />
        <el-table-column prop="temperature" label="Temperature" width="100" />
        <el-table-column prop="max_tokens" label="Max Tokens" width="100" />
        <el-table-column prop="is_active" label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="handleTest(row)">
              {{ testingId === row.id ? '测试中...' : '测试' }}
            </el-button>
            <el-button link type="primary" size="small" @click="edit(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="handleDelete(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 添加/编辑对话框 -->
    <el-dialog v-model="showDialog" :title="editingId ? '编辑平台' : '添加平台'" width="600px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="120px">
        <el-form-item label="平台名称" prop="name">
          <el-input v-model="form.name" placeholder="如：豆包-检测" />
        </el-form-item>
        <el-form-item label="用途" prop="purpose">
          <el-radio-group v-model="form.purpose">
            <el-radio label="detection">检测（豆包，用于回答用户问题）</el-radio>
            <el-radio label="analysis">分析（DeepSeek，用于情绪判断和建议）</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="Base URL" prop="base_url">
          <el-input v-model="form.base_url" placeholder="https://ark.cn-beijing.volces.com/api/v3" />
        </el-form-item>
        <el-form-item label="API Key" prop="api_key">
          <el-input v-model="form.api_key" placeholder="EV-ak-xxxxxxxxxxxxx" show-password />
        </el-form-item>
        <el-form-item label="模型 ID" prop="model_id">
          <el-input v-model="form.model_id" placeholder="如：doubao-seed-1-5-20250501" />
        </el-form-item>
        <el-form-item label="Temperature">
          <el-input-number v-model="form.temperature" :min="0" :max="2" :step="0.1" />
        </el-form-item>
        <el-form-item label="Max Tokens">
          <el-input-number v-model="form.max_tokens" :min="100" :max="8192" :step="100" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="form.is_active" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDialog = false">取消</el-button>
        <el-button type="primary" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { engineApi } from '@/api/engine'
import { ElMessage, ElMessageBox } from 'element-plus'

const engines = ref([])
const showDialog = ref(false)
const editingId = ref(null)
const testingId = ref(null)
const formRef = ref()

const form = reactive({
  name: '',
  provider: 'volcengine',
  purpose: 'detection',
  base_url: 'https://ark.cn-beijing.volces.com/api/v3',
  api_key: '',
  model_id: '',
  temperature: 0.7,
  max_tokens: 2048,
  is_active: true
})

const rules = {
  name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
  base_url: [{ required: true, message: '请输入 Base URL', trigger: 'blur' }],
  api_key: [{ required: true, message: '请输入 API Key', trigger: 'blur' }],
  model_id: [{ required: true, message: '请输入模型 ID', trigger: 'blur' }]
}

onMounted(async () => {
  engines.value = await engineApi.list()
})

const edit = (row) => {
  editingId.value = row.id
  Object.assign(form, {
    name: row.name,
    provider: row.provider,
    purpose: row.purpose,
    base_url: row.base_url,
    api_key: row.api_key,
    model_id: row.model_id,
    temperature: row.temperature,
    max_tokens: row.max_tokens,
    is_active: row.is_active
  })
  showDialog.value = true
}

const handleSave = async () => {
  await formRef.value.validate()
  if (editingId.value) {
    await engineApi.update(editingId.value, { ...form })
    ElMessage.success('更新成功')
  } else {
    await engineApi.create({ ...form })
    ElMessage.success('添加成功')
  }
  showDialog.value = false
  editingId.value = null
  engines.value = await engineApi.list()
  Object.assign(form, {
    name: '', provider: 'volcengine', purpose: 'detection',
    base_url: 'https://ark.cn-beijing.volces.com/api/v3', api_key: '',
    model_id: '', temperature: 0.7, max_tokens: 2048, is_active: true
  })
}

const handleTest = async (row) => {
  testingId.value = row.id
  try {
    const result = await engineApi.test(row.id)
    if (result.success) {
      ElMessage.success(`测试成功！模型：${result.model}，耗时：${result.latency_ms}ms`)
    } else {
      ElMessage.error(`测试失败：${result.message}`)
    }
  } finally {
    testingId.value = null
  }
}

const handleDelete = async (id) => {
  await ElMessageBox.confirm('确定要删除这个平台配置吗？', '提示', { type: 'warning' })
  await engineApi.delete(id)
  ElMessage.success('删除成功')
  engines.value = await engineApi.list()
}
</script>

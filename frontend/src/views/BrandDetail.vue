<template>
  <div class="page-container">
    <el-page-header @back="$router.push('/brands')" content="品牌详情" />

    <el-tabs v-model="activeTab" style="margin-top: 20px">
      <el-tab-pane label="基本信息" name="info">
        <el-card>
          <el-form ref="formRef" :model="brand" label-width="120px" :disabled="!editing">
            <el-form-item label="品牌名称" prop="name">
              <el-input v-model="brand.name" />
            </el-form-item>
            <el-form-item label="别名">
              <el-select v-model="brand.aliases" multiple filterable allow-create style="width: 100%">
                <el-option v-for="a in brand.aliases" :key="a" :label="a" :value="a" />
              </el-select>
            </el-form-item>
            <el-form-item label="官网">
              <el-input v-model="brand.website" />
            </el-form-item>
            <el-form-item label="行业">
              <el-input v-model="brand.industry" />
            </el-form-item>
            <el-form-item label="产品简介">
              <el-input v-model="brand.description" type="textarea" :rows="2" />
            </el-form-item>
            <el-form-item label="核心卖点">
              <el-input v-model="brand.selling_points" type="textarea" :rows="3" />
            </el-form-item>
            <el-form-item label="目标用户">
              <el-input v-model="brand.target_users" />
            </el-form-item>
            <el-form-item label="目标地区">
              <el-input v-model="brand.target_regions" />
            </el-form-item>
            <el-form-item label="关键词">
              <el-select v-model="brand.keywords" multiple filterable allow-create style="width: 100%">
                <el-option v-for="k in brand.keywords" :key="k" :label="k" :value="k" />
              </el-select>
            </el-form-item>
            <el-form-item label="歧义说明">
              <el-input v-model="brand.ambiguity_notes" type="textarea" :rows="2" />
            </el-form-item>
            <el-form-item v-if="editing">
              <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
              <el-button @click="editing = false; loadBrand()">取消</el-button>
            </el-form-item>
          </el-form>
          <div v-if="!editing">
            <el-button type="primary" @click="editing = true">编辑</el-button>
          </div>
        </el-card>
      </el-tab-pane>

      <el-tab-pane label="竞品管理" name="competitors">
        <el-card>
          <div class="competitor-header">
            <h4>竞品列表</h4>
            <el-button type="primary" size="small" @click="showCompDialog = true">添加竞品</el-button>
          </div>
          <el-table :data="competitors" stripe style="margin-top: 16px">
            <el-table-column prop="name" label="竞品名称" />
            <el-table-column prop="aliases" label="别名">
              <template #default="{ row }">
                {{ row.aliases?.join(', ') || '-' }}
              </template>
            </el-table-column>
            <el-table-column prop="website" label="官网">
              <template #default="{ row }">
                <a v-if="row.website" :href="row.website" target="_blank">{{ row.website }}</a>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column prop="description" label="描述" show-overflow-tooltip />
            <el-table-column label="操作" width="120">
              <template #default="{ row }">
                <el-button link type="danger" @click="handleDeleteComp(row.id)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>

      <el-tab-pane label="问题分组" name="groups">
        <el-card>
          <div class="competitor-header">
            <h4>问题分组</h4>
            <el-button type="primary" size="small" @click="showGroupDialog = true">新建分组</el-button>
          </div>
          <el-table :data="questionGroups" stripe style="margin-top: 16px">
            <el-table-column prop="name" label="分组名称" />
            <el-table-column prop="description" label="描述" show-overflow-tooltip />
            <el-table-column prop="question_count" label="问题数" width="100" />
            <el-table-column label="操作" width="200">
              <template #default="{ row }">
                <el-button link type="primary" @click="goToQuestions(row.id)">管理问题</el-button>
                <el-button link type="danger" @click="handleDeleteGroup(row.id)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>

      <el-tab-pane label="检测历史" name="history">
        <el-card>
          <el-empty description="暂无检测记录">
            <el-button type="primary" @click="$router.push('/tasks/create')">发起检测</el-button>
          </el-empty>
        </el-card>
      </el-tab-pane>
    </el-tabs>

    <!-- 添加竞品对话框 -->
    <el-dialog v-model="showCompDialog" title="添加竞品" width="500px">
      <el-form :model="compForm" label-width="80px">
        <el-form-item label="竞品名称">
          <el-input v-model="compForm.name" />
        </el-form-item>
        <el-form-item label="别名">
          <el-select v-model="compForm.aliases" multiple filterable allow-create style="width: 100%">
            <el-option v-for="a in compForm.aliases" :key="a" :label="a" :value="a" />
          </el-select>
        </el-form-item>
        <el-form-item label="官网">
          <el-input v-model="compForm.website" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="compForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCompDialog = false">取消</el-button>
        <el-button type="primary" @click="handleAddComp">添加</el-button>
      </template>
    </el-dialog>

    <!-- 新建分组对话框 -->
    <el-dialog v-model="showGroupDialog" title="新建问题分组" width="500px">
      <el-form :model="groupForm" label-width="80px">
        <el-form-item label="分组名称">
          <el-input v-model="groupForm.name" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="groupForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showGroupDialog = false">取消</el-button>
        <el-button type="primary" @click="handleAddGroup">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { brandApi } from '@/api/brand'
import { questionApi } from '@/api/question'
import { ElMessage } from 'element-plus'

const route = useRoute()
const router = useRouter()
const brandId = route.params.id

const brand = ref({})
const competitors = ref([])
const questionGroups = ref([])
const activeTab = ref('info')
const editing = ref(false)
const saving = ref(false)
const showCompDialog = ref(false)
const showGroupDialog = ref(false)
const formRef = ref()

const compForm = reactive({ name: '', aliases: [], website: '', description: '' })
const groupForm = reactive({ name: '', description: '' })

const loadBrand = async () => {
  brand.value = await brandApi.get(brandId)
}

onMounted(async () => {
  await loadBrand()
  competitors.value = await brandApi.listCompetitors(brandId)
  // 加载该品牌的问题分组
  const groups = await questionApi.listGroups()
  questionGroups.value = (groups || []).filter(g => g.brand_id == brandId)
})

const handleSave = async () => {
  saving.value = true
  try {
    await brandApi.update(brandId, { ...brand.value })
    ElMessage.success('保存成功')
    editing.value = false
  } finally {
    saving.value = false
  }
}

const handleAddComp = async () => {
  if (!compForm.name) return
  await brandApi.addCompetitor(brandId, { ...compForm })
  ElMessage.success('添加成功')
  showCompDialog.value = false
  competitors.value = await brandApi.listCompetitors(brandId)
  Object.assign(compForm, { name: '', aliases: [], website: '', description: '' })
}

const handleDeleteComp = async (compId) => {
  await brandApi.deleteCompetitor(brandId, compId)
  ElMessage.success('删除成功')
  competitors.value = await brandApi.listCompetitors(brandId)
}

const handleAddGroup = async () => {
  if (!groupForm.name) return
  await questionApi.createGroup({ ...groupForm, brand_id: brandId })
  ElMessage.success('创建成功')
  showGroupDialog.value = false
  const groups = await questionApi.listGroups()
  questionGroups.value = (groups || []).filter(g => g.brand_id == brandId)
  Object.assign(groupForm, { name: '', description: '' })
}

const handleDeleteGroup = async (groupId) => {
  await questionApi.deleteGroup(groupId)
  ElMessage.success('删除成功')
  const groups = await questionApi.listGroups()
  questionGroups.value = (groups || []).filter(g => g.brand_id == brandId)
}

const goToQuestions = (groupId) => {
  router.push({ path: '/questions', query: { groupId, brandId, brandName: brand.value.name } })
}
</script>

<style scoped>
.competitor-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.competitor-header h4 {
  margin: 0;
}
</style>

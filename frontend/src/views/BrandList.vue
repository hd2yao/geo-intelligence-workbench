<template>
  <div class="page-container">
    <div class="page-header">
      <h2 class="page-title">品牌档案</h2>
      <el-button type="primary" @click="showDialog = true">新建品牌</el-button>
    </div>

    <el-row :gutter="16">
      <el-col v-for="brand in brands" :key="brand.id" :span="8">
        <el-card class="brand-card" shadow="hover">
          <template #header>
            <div class="card-header">
              <span>{{ brand.name }}</span>
              <el-button link type="primary" @click="$router.push(`/brands/${brand.id}`)">
                编辑
              </el-button>
            </div>
          </template>
          <div class="brand-info">
            <p v-if="brand.industry"><strong>行业：</strong>{{ brand.industry }}</p>
            <p v-if="brand.website"><strong>官网：</strong><a :href="brand.website" target="_blank">{{ brand.website }}</a></p>
            <p v-if="brand.description"><strong>简介：</strong>{{ brand.description?.slice(0, 80) }}...</p>
            <p><strong>别名：</strong>{{ brand.aliases?.length ? brand.aliases.join(', ') : '无' }}</p>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-empty v-if="!brands.length" description="暂无品牌，点击新建开始" />

    <!-- 新建品牌对话框 -->
    <el-dialog v-model="showDialog" title="新建品牌" width="600px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-form-item label="品牌名称" prop="name">
          <el-input v-model="form.name" placeholder="如：智居科技" />
        </el-form-item>
        <el-form-item label="别名">
          <el-select v-model="form.aliases" multiple filterable allow-create placeholder="输入后回车添加" style="width: 100%">
            <el-option v-for="a in form.aliases" :key="a" :label="a" :value="a" />
          </el-select>
        </el-form-item>
        <el-form-item label="官网">
          <el-input v-model="form.website" placeholder="https://..." />
        </el-form-item>
        <el-form-item label="行业">
          <el-input v-model="form.industry" placeholder="如：智能养老" />
        </el-form-item>
        <el-form-item label="产品简介">
          <el-input v-model="form.description" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="核心卖点">
          <el-input v-model="form.selling_points" type="textarea" :rows="3" placeholder="品牌最核心的差异化卖点，多条用换行分隔" />
        </el-form-item>
        <el-form-item label="目标用户">
          <el-input v-model="form.target_users" placeholder="如：60岁以上老年人及其子女" />
        </el-form-item>
        <el-form-item label="目标地区">
          <el-input v-model="form.target_regions" placeholder="如：上海、北京、广州" />
        </el-form-item>
        <el-form-item label="关键词">
          <el-select v-model="form.keywords" multiple filterable allow-create placeholder="品牌相关关键词" style="width: 100%">
            <el-option v-for="k in form.keywords" :key="k" :label="k" :value="k" />
          </el-select>
        </el-form-item>
        <el-form-item label="歧义说明">
          <el-input v-model="form.ambiguity_notes" type="textarea" :rows="2" placeholder="如：'小米' 可能指手机或粮食，需结合上下文判断" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { brandApi } from '@/api/brand'
import { ElMessage } from 'element-plus'

const brands = ref([])
const showDialog = ref(false)
const saving = ref(false)
const formRef = ref()

const form = reactive({
  name: '',
  aliases: [],
  website: '',
  industry: '',
  description: '',
  selling_points: '',
  target_users: '',
  target_regions: '',
  keywords: [],
  ambiguity_notes: ''
})

const rules = {
  name: [{ required: true, message: '请输入品牌名称', trigger: 'blur' }]
}

onMounted(async () => {
  brands.value = await brandApi.list()
})

const handleSave = async () => {
  await formRef.value.validate()
  saving.value = true
  try {
    await brandApi.create({ ...form })
    ElMessage.success('创建成功')
    showDialog.value = false
    brands.value = await brandApi.list()
    // 重置表单
    Object.assign(form, {
      name: '', aliases: [], website: '', industry: '', description: '',
      selling_points: '', target_users: '', target_regions: '', keywords: [], ambiguity_notes: ''
    })
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.brand-card {
  margin-bottom: 16px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.brand-info p {
  margin: 4px 0;
  font-size: 13px;
  color: #606266;
}
.brand-info strong {
  color: #303133;
}
</style>

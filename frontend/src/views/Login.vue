<template>
  <div class="login-container">
    <el-card class="login-card">
      <template #header>
        <div class="card-header">
          <h2>GEO MVP</h2>
          <p>品牌 AI 搜索检测系统</p>
        </div>
      </template>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="Token" prop="token">
          <el-input v-model="form.token" placeholder="请输入管理 Token" show-password />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="loading" style="width: 100%" @click="handleLogin">
            登录
          </el-button>
        </el-form-item>
      </el-form>
      <div class="tip">
        <el-alert type="info" :closable="false">
          自用系统，Token 在后端 .env 文件中配置
        </el-alert>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAppStore } from '@/stores/app'

const router = useRouter()
const store = useAppStore()

const formRef = ref()
const loading = ref(false)
const form = reactive({
  token: ''
})

const rules = {
  token: [{ required: true, message: '请输入 Token', trigger: 'blur' }]
}

const handleLogin = async () => {
  await formRef.value.validate()
  loading.value = true

  store.setToken(form.token)
  ElMessage.success('登录成功')
  router.push('/')
  loading.value = false
}
</script>

<style scoped>
.login-container {
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}
.login-card {
  width: 400px;
}
.card-header {
  text-align: center;
}
.card-header h2 {
  margin: 0 0 8px;
  color: #303133;
}
.card-header p {
  margin: 0;
  color: #909399;
  font-size: 14px;
}
.tip {
  margin-top: 16px;
}
</style>

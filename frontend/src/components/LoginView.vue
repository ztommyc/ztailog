<template>
  <div class="login-wrap">
    <el-card class="login-card">
      <div class="login-logo">
        <el-icon :size="30"><Monitor /></el-icon>
        <h2>Ztailog</h2>
      </div>
      <p class="login-tip">请输入账号密码以访问日志平台</p>
      <el-form :model="form" @keyup.enter="submit">
        <el-form-item>
          <el-input v-model="form.username" placeholder="账号" autocomplete="username" />
        </el-form-item>
        <el-form-item>
          <el-input v-model="form.password" type="password" placeholder="密码"
                    autocomplete="current-password" show-password />
        </el-form-item>
        <el-button type="primary" class="login-btn" :loading="loading" @click="submit">登录</el-button>
      </el-form>
      <p v-if="error" class="login-error">{{ error }}</p>
    </el-card>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Monitor } from '@element-plus/icons-vue'
import api from '../stores/api'

const emit = defineEmits(['logged-in'])
const form = ref({ username: '', password: '' })
const loading = ref(false)
const error = ref('')

const submit = async () => {
  if (!form.value.username || !form.value.password) {
    error.value = '请输入账号和密码'
    return
  }
  loading.value = true
  error.value = ''
  try {
    await api.post('/auth/login', form.value)
    ElMessage.success('登录成功')
    emit('logged-in')
  } catch (e) {
    error.value = e.response?.data?.detail || '登录失败，请检查账号密码'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-wrap {
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f8fafc;
}
.login-card {
  width: 360px;
  padding: 16px;
  text-align: center;
}
.login-logo {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: #60a5fa;
}
.login-logo h2 {
  margin: 0;
  font-size: 20px;
  color: #1e293b;
}
.login-tip {
  color: #64748b;
  font-size: 13px;
  margin: 16px 0 24px;
}
.login-btn {
  width: 100%;
}
.login-error {
  color: #f56c6c;
  font-size: 12px;
  margin: 12px 0 0;
}
</style>

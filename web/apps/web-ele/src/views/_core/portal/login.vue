<script lang="ts" setup>
import { reactive, ref } from 'vue';
import { useRouter } from 'vue-router';

import { ElButton, ElForm, ElFormItem, ElInput, ElMessage } from 'element-plus';

import { portalLoginApi } from '#/api/core/portal';

defineOptions({ name: 'PortalLogin' });

const router = useRouter();
const loading = ref(false);
const form = reactive({ username: '', password: '' });

async function onSubmit() {
  if (!form.username || !form.password) {
    ElMessage.warning('请输入用户名和密码');
    return;
  }
  loading.value = true;
  try {
    const res = await portalLoginApi({
      username: form.username,
      password: form.password,
    });
    localStorage.setItem('portal_access_token', res.accessToken);
    localStorage.setItem('portal_refresh_token', res.refreshToken);
    ElMessage.success(`欢迎，${res.supplier_name}`);
    router.replace('/portal/rfq');
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="login-page">
    <div class="login-panel">
      <h1>供应商门户</h1>
      <p class="hint">使用贵司门户账号登录，查看询价、订单与对账</p>
      <ElForm label-position="top" @submit.prevent="onSubmit">
        <ElFormItem label="用户名">
          <ElInput v-model="form.username" autocomplete="username" />
        </ElFormItem>
        <ElFormItem label="密码">
          <ElInput
            v-model="form.password"
            autocomplete="current-password"
            type="password"
            show-password
            @keyup.enter="onSubmit"
          />
        </ElFormItem>
        <ElButton
          :loading="loading"
          style="width: 100%"
          type="primary"
          @click="onSubmit"
        >
          登录
        </ElButton>
      </ElForm>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  background:
    radial-gradient(ellipse at 20% 10%, rgba(46, 90, 68, 0.18), transparent 50%),
    linear-gradient(160deg, #1c2b24 0%, #2f463a 40%, #dfe7e1 100%);
}
.login-panel {
  width: min(400px, 92vw);
  padding: 32px 28px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.94);
  box-shadow: 0 18px 50px rgba(0, 0, 0, 0.18);
}
.login-panel h1 {
  margin: 0 0 8px;
  font-size: 26px;
  font-weight: 700;
  color: #1c2b24;
}
.hint {
  margin: 0 0 20px;
  color: #5a6b62;
  font-size: 13px;
}
</style>

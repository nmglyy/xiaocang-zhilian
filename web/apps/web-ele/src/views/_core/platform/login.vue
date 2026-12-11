<script lang="ts" setup>
import { reactive, ref } from 'vue';
import { useRouter } from 'vue-router';

import { ElButton, ElCard, ElForm, ElFormItem, ElInput, ElMessage } from 'element-plus';

import {
  clearPlatformSession,
  platformLoginApi,
  platformMeApi,
  setPlatformToken,
  setPlatformUser,
} from '#/api/core/platform';
/** 圆形标：与旁侧文字搭配，避免整图再叠「销仓智联」 */
import BrandLogo from '#/asset/logo.png';

defineOptions({ name: 'PlatformLogin' });

const router = useRouter();
const loading = ref(false);
const form = reactive({
  username: 'platformadmin',
  password: '',
});

async function handleLogin() {
  if (!form.username || !form.password) {
    ElMessage.warning('请输入用户名和密码');
    return;
  }
  loading.value = true;
  try {
    clearPlatformSession();
    const res: any = await platformLoginApi({
      username: form.username,
      password: form.password,
    });
    const token = res?.accessToken || res?.data?.accessToken;
    if (!token) {
      throw new Error('未返回 accessToken');
    }
    setPlatformToken(token);
    try {
      const me = await platformMeApi();
      setPlatformUser(me as any);
    } catch {
      setPlatformUser({
        id: res?.id || res?.data?.id,
        username: res?.username || res?.data?.username,
        realName: res?.realName || res?.data?.realName,
        kind: 'platform',
      });
    }
    ElMessage.success('登录成功');
    await router.replace('/platform/tenants');
  } catch (error: any) {
    const msg =
      error?.msg || error?.detail || error?.message || '登录失败，请检查账号密码';
    ElMessage.error(msg);
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="platform-login">
    <ElCard class="platform-login__card" shadow="hover">
      <div class="platform-login__brand">
        <img :src="BrandLogo" width="48" height="48" alt="销仓智联" class="platform-login__mark" />
        <div>
          <h1 class="platform-login__title">销仓智联</h1>
          <p class="platform-login__sub">SaaS 平台管理 · 租户开户 / 套餐 / 启停</p>
        </div>
      </div>
      <ElForm label-position="top" @submit.prevent="handleLogin">
        <ElFormItem label="平台账号">
          <ElInput v-model="form.username" autocomplete="username" />
        </ElFormItem>
        <ElFormItem label="密码">
          <ElInput
            v-model="form.password"
            type="password"
            show-password
            autocomplete="current-password"
            @keyup.enter="handleLogin"
          />
        </ElFormItem>
        <ElButton type="primary" class="platform-login__btn" :loading="loading" @click="handleLogin">
          登录
        </ElButton>
      </ElForm>
    </ElCard>
  </div>
</template>

<style scoped>
.platform-login {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background:
    radial-gradient(ellipse at 20% 20%, #dbeafe 0%, transparent 50%),
    radial-gradient(ellipse at 80% 0%, #1e3a8a22 0%, transparent 45%),
    #0b1220;
}
.platform-login__card {
  width: 400px;
  border-radius: 12px;
}
.platform-login__brand {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}
.platform-login__mark {
  border-radius: 10px;
  object-fit: cover;
  flex-shrink: 0;
}
.platform-login__title {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  color: #0f172a;
}
.platform-login__sub {
  margin: 4px 0 12px;
  color: #64748b;
  font-size: 13px;
}
.platform-login__btn {
  width: 100%;
  margin-top: 8px;
}
</style>

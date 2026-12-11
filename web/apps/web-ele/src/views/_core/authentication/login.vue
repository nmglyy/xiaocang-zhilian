<script lang="ts" setup>
import type { VbenFormSchema } from '@vben/common-ui';

import { computed, markRaw } from 'vue';

import { AuthenticationLogin, SliderCaptcha, z } from '@vben/common-ui';
import { $t } from '@vben/locales';

import { ElMessage } from 'element-plus';

import { getWeComAuthorizeUrlApi } from '#/api/core';
import { useAuthStore } from '#/store';

defineOptions({ name: 'Login' });

const authStore = useAuthStore();

const formSchema = computed((): VbenFormSchema[] => [
  {
    component: 'VbenInput',
    componentProps: {
      placeholder: $t('authentication.usernameTip'),
    },
    defaultValue: '',
    fieldName: 'username',
    label: $t('authentication.username'),
    rules: z.string().min(1, { message: $t('authentication.usernameTip') }),
  },
  {
    component: 'VbenInputPassword',
    componentProps: {
      placeholder: $t('authentication.passwordTip'),
    },
    defaultValue: '',
    fieldName: 'password',
    label: $t('authentication.password'),
    rules: z.string().min(1, { message: $t('authentication.passwordTip') }),
  },
  {
    component: markRaw(SliderCaptcha),
    fieldName: 'captcha',
    rules: z.boolean().refine((value) => value, {
      message: $t('authentication.verifyRequiredTip'),
    }),
  },
]);

async function handleWeComLogin() {
  try {
    const data = await getWeComAuthorizeUrlApi();
    if (data?.authorize_url) {
      window.location.href = data.authorize_url;
      return;
    }
    ElMessage.error($t('authentication.getAuthUrlFailed'));
  } catch (error) {
    console.error('企业微信登录失败:', error);
    ElMessage.error($t('authentication.wecomLoginFailed'));
  }
}
</script>

<template>
  <AuthenticationLogin
    :form-schema="formSchema"
    :loading="authStore.loginLoading"
    :show-code-login="false"
    :show-forget-password="false"
    :show-qrcode-login="false"
    :show-register="false"
    :show-remember-me="true"
    :show-third-party-login="false"
    :sub-title="$t('authentication.loginSubtitle')"
    :title="$t('authentication.welcomeBack')"
    @submit="authStore.authLogin"
  >
    <template #third-party-login>
      <div class="login-extra">
        <span class="login-extra__line" />
        <button type="button" class="login-extra__link" @click="handleWeComLogin">
          企业微信登录
        </button>
        <span class="login-extra__line" />
      </div>
    </template>
  </AuthenticationLogin>
</template>

<style scoped>
.login-extra {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 22px;
}

.login-extra__line {
  flex: 1;
  height: 1px;
  background: #e2e8f0;
}

.login-extra__link {
  flex-shrink: 0;
  border: none;
  background: transparent;
  color: #64748b;
  cursor: pointer;
  font-size: 13px;
  line-height: 1.5;
  padding: 0;
  transition: color 0.15s ease;
}

.login-extra__link:hover {
  color: #2563eb;
}
</style>

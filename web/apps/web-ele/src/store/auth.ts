import type { Recordable, UserInfo } from '@vben/types';

import { ref } from 'vue';
import { useRouter } from 'vue-router';

import { LOGIN_PATH } from '@vben/constants';
import { preferences } from '@vben/preferences';
import { resetAllStores, useAccessStore, useUserStore } from '@vben/stores';

import { ElNotification } from 'element-plus';
import { defineStore } from 'pinia';

import { getAccessCodesApi, getUserInfoApi, loginApi, logoutApi } from '#/api';
import { $t } from '#/locales';

export const useAuthStore = defineStore('auth', () => {
  const accessStore = useAccessStore();
  const userStore = useUserStore();
  const router = useRouter();

  const loginLoading = ref(false);

  function clearAuthSession() {
    // 优先走专用清理，同时清掉 localStorage 共享 token，避免 $reset 再读回来
    if (typeof accessStore.clearAuthTokens === 'function') {
      accessStore.clearAuthTokens();
    } else {
      accessStore.setAccessToken(null);
      accessStore.setRefreshToken(null);
      accessStore.setAccessCodes([]);
      accessStore.setAccessMenus([]);
      accessStore.setAccessRoutes([]);
      accessStore.setIsAccessChecked(false);
      accessStore.setLoginExpired(false);
    }
    userStore.setUserInfo(null);
  }

  /**
   * 异步处理登录操作
   * Asynchronously handle the login process
   * @param params 登录表单数据
   * @param onSuccess
   */
  async function authLogin(
    params: Recordable<any>,
    onSuccess?: () => Promise<void> | void,
  ) {
    // 异步处理用户登录操作并获取 accessToken
    let userInfo: null | UserInfo = null;
    try {
      loginLoading.value = true;
      clearAuthSession();
      const response = await loginApi(params);

      const businessCode = Number((response as any)?.code || 0);
      if (businessCode && businessCode !== 0) {
        const errorMessage =
          (response as any)?.msg ||
          (response as any)?.detail ||
          '登录失败，请检查用户名和密码';
        ElNotification({
          message: errorMessage,
          title: $t('authentication.loginFailed'),
          type: 'error',
        });
        throw new Error(errorMessage);
      }

      // 提取两个 token（支持不同的响应格式）
      const accessToken = response.accessToken;
      const refreshToken = response.refreshToken;

      if (!accessToken) {
        const errorMessage = '登录失败，未获取到有效的访问令牌';
        ElNotification({
          message: errorMessage,
          title: $t('authentication.loginFailed'),
          type: 'error',
        });
        throw new Error(errorMessage);
      }

      // 如果成功获取到 accessToken
      // 将 accessToken 存储到 accessStore 中
      accessStore.setAccessToken(accessToken);
      if (refreshToken) {
        accessStore.setRefreshToken(refreshToken);
      }

      // 获取用户信息并存储到 accessStore 中
      const [fetchUserInfoResult, accessCodes] = await Promise.all([
        fetchUserInfo(),
        getAccessCodesApi(),
      ]);

      userInfo = fetchUserInfoResult;

      userStore.setUserInfo(userInfo);
      accessStore.setAccessCodes(accessCodes);

      if (accessStore.loginExpired) {
        accessStore.setLoginExpired(false);
      } else {
        onSuccess
          ? await onSuccess?.()
          : await router.push(userInfo.homePath || preferences.app.defaultHomePath);
      }

      if (userInfo?.realName) {
        ElNotification({
          message: `${$t('authentication.loginSuccessDesc')}:${userInfo?.realName}`,
          title: $t('authentication.loginSuccess'),
          type: 'success',
        });
      }
    } catch (error) {
      clearAuthSession();
      throw error;
    } finally {
      loginLoading.value = false;
    }

    return {
      userInfo,
    };
  }

  async function logout(redirect: boolean = true) {
    try {
      await logoutApi();
    } catch {
      // 登出接口失败也继续清本地会话
    }

    // 必须先清共享 token，再 $reset；否则 state() 会把 localStorage 里的 token 读回来
    clearAuthSession();
    resetAllStores();
    clearAuthSession();

    await router.replace({
      path: LOGIN_PATH,
      query: redirect
        ? {
            redirect: encodeURIComponent(router.currentRoute.value.fullPath),
          }
        : {},
    });
  }

  async function fetchUserInfo() {
    let userInfo: null | UserInfo = null;
    userInfo = await getUserInfoApi();
    userStore.setUserInfo(userInfo);
    return userInfo;
  }

  function $reset() {
    loginLoading.value = false;
  }

  return {
    $reset,
    authLogin,
    fetchUserInfo,
    loginLoading,
    logout,
  };
});

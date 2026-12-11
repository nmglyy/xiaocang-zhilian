<script lang="ts" setup>
import type { LoginFormData } from '@/api/auth'
import { getOAuthAuthorizeUrl } from '@/api/oauth'
import { useUserStore } from '@/store/userStore'
import { buildOAuthState, detectImClient } from '@/utils/im-env'
import { onLoad } from '@dcloudio/uni-app'
import { useToast } from '@wot-ui/ui'
import { reactive, ref } from 'vue'

definePage({
  name: 'login',
  style: {
    navigationBarTitleText: '登录',
  },
  // 白名单：未登录可进
  excludeLoginPath: true,
})

const loginFormRef = ref()
const toast = useToast()
const loading = ref(false)
const ssoLoading = ref(false)
const userStore = useUserStore()
const imClient = ref(detectImClient())

const loginFormData = reactive<LoginFormData>({
  username: '',
  password: '',
})

const redirect = ref('/pages/work/index')

onLoad((options) => {
  const fromQuery = options?.redirect ? decodeURIComponent(options.redirect) : ''
  if (fromQuery && fromQuery !== '/pages/login/index') {
    redirect.value = fromQuery
  }
  // 钉钉 / 企微内打开：自动走免密授权（可关：带 auto=0）
  const auto = options?.auto
  if (auto !== '0' && (imClient.value === 'dingtalk' || imClient.value === 'wecom')) {
    startImLogin(imClient.value)
  }
})

async function startImLogin(provider: 'dingtalk' | 'wecom') {
  if (ssoLoading.value)
    return
  ssoLoading.value = true
  try {
    const state = buildOAuthState(provider, redirect.value)
    const data = await getOAuthAuthorizeUrl(provider, state, 'h5')
    if (!data?.authorize_url) {
      toast.error('获取授权地址失败，请检查系统配置')
      return
    }
    // #ifdef H5
    window.location.href = data.authorize_url
    // #endif
    // #ifndef H5
    toast.error('请在钉钉/企微内置浏览器中打开')
    // #endif
  }
  catch (e: any) {
    toast.error(e?.message || '授权登录失败')
  }
  finally {
    ssoLoading.value = false
  }
}

async function handleSubmit() {
  try {
    const { valid, errors } = await loginFormRef.value.validate()
    if (!valid)
      return toast.error(errors[0].message)

    loading.value = true
    await userStore.login(loginFormData)
    toast.success('登录成功')
    setTimeout(() => {
      uni.reLaunch({ url: redirect.value })
    }, 300)
  }
  catch (error: any) {
    toast.error(error?.message || '登录失败')
  }
  finally {
    loading.value = false
  }
}
</script>

<template>
  <view class="app-container">
    <wd-img src="/static/images/login-bg.svg" mode="aspectFill" class="login-bg" />

    <view class="login-card">
      <view class="header">
        <wd-img src="/static/logo.png" class="logo" mode="aspectFit" />
        <text class="title">销仓智联</text>
        <text class="subtitle">外勤工作台 · 移动端审批</text>
      </view>

      <view v-if="imClient === 'dingtalk' || imClient === 'wecom'" class="sso-block">
        <wd-button
          type="primary"
          size="large"
          block
          :loading="ssoLoading"
          @click="startImLogin(imClient as 'dingtalk' | 'wecom')"
        >
          {{ imClient === 'dingtalk' ? '钉钉一键登录并审批' : '企业微信一键登录并审批' }}
        </wd-button>
        <text class="sso-tip">首次需管理员配置 OAuth 回调；之后点卡片即可直接审批</text>
      </view>

      <wd-form ref="loginFormRef" :model="loginFormData" class="login-form">
        <wd-cell-group border class="form-group">
          <wd-input
            v-model="loginFormData.username"
            label="账号"
            label-width="100px"
            prefix-icon="user"
            prop="username"
            placeholder="用户名或手机号"
            clearable
            center
            :rules="[{ required: true, message: '请填写账号' }]"
          />
          <wd-input
            v-model="loginFormData.password"
            label="密码"
            label-width="100px"
            prefix-icon="lock-on"
            prop="password"
            show-password
            placeholder="请输入密码"
            clearable
            center
            :rules="[{ required: true, message: '请填写密码' }]"
          />

          <view class="footer">
            <wd-button
              type="primary"
              size="large"
              block
              plain
              :loading="loading"
              @click="handleSubmit"
            >
              {{ loading ? '登录中...' : '账号密码登录' }}
            </wd-button>
          </view>
        </wd-cell-group>
      </wd-form>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.app-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  overflow: hidden;
  min-height: 100vh;

  .login-bg {
    position: absolute;
    width: 100%;
    height: 100%;
  }

  .login-card {
    z-index: 2;
    margin-top: 80rpx;
    width: 92%;

    .header {
      display: flex;
      flex-direction: column;
      align-items: center;
      margin-top: 30rpx;

      .logo {
        width: 200rpx;
        height: 200rpx;
      }

      .title {
        margin-bottom: 16rpx;
        font-size: 48rpx;
        font-weight: bold;
        color: #ffffff;
      }

      .subtitle {
        font-size: 28rpx;
        color: #ffffff;
        text-align: center;
      }
    }

    .sso-block {
      margin-top: 40rpx;
      padding: 0 24rpx;

      .sso-tip {
        display: block;
        margin-top: 16rpx;
        font-size: 22rpx;
        color: rgba(255, 255, 255, 0.85);
        text-align: center;
        line-height: 1.4;
      }
    }

    .login-form {
      margin-top: 32rpx;
      padding: 24rpx;

      .form-group {
        padding: 24rpx;
      }

      .footer {
        margin-top: 40rpx;
      }
    }
  }
}
</style>

<script lang="ts" setup>
import { oauthCallback, type OAuthProvider } from '@/api/oauth'
import { useUserStore } from '@/store/userStore'
import { parseOAuthState } from '@/utils/im-env'
import { onLoad } from '@dcloudio/uni-app'
import { ref } from 'vue'

definePage({
  name: 'oauth-callback',
  style: {
    navigationBarTitleText: '登录中',
  },
  excludeLoginPath: true,
})

const loading = ref(true)
const errorMessage = ref('')
const userStore = useUserStore()

async function finishLogin(provider: OAuthProvider, code: string, state: string) {
  const parsed = parseOAuthState(state)
  const data = await oauthCallback(provider, code, state)
  userStore.setAccessToken(data.access_token)
  userStore.setRefreshToken(data.refresh_token)
  userStore.setUserInfo({
    id: data.user_info.id,
    username: data.user_info.username,
    realName: data.user_info.name || data.user_info.username,
    avatar: data.user_info.avatar || undefined,
  })
  try {
    await userStore.getInfo()
  }
  catch {
    /* 忽略 */
  }
  const redirect = parsed.redirect || '/pages/work/index'
  uni.showToast({ title: '登录成功', icon: 'success' })
  setTimeout(() => {
    uni.reLaunch({ url: redirect.startsWith('/') ? redirect : `/${redirect}` })
  }, 300)
}

onLoad(async (options) => {
  try {
    const code = String(options?.code || '')
    const state = options?.state ? decodeURIComponent(String(options.state)) : ''
    let provider = String(options?.provider || '') as OAuthProvider | ''
    if (!provider) {
      const parsed = parseOAuthState(state)
      provider = (parsed.provider as OAuthProvider) || ''
    }
    if (!code) {
      errorMessage.value = '授权失败：未获取到授权码'
      loading.value = false
      return
    }
    if (provider !== 'dingtalk' && provider !== 'wecom') {
      errorMessage.value = '不支持的登录方式'
      loading.value = false
      return
    }
    await finishLogin(provider, code, state)
  }
  catch (e: any) {
    errorMessage.value = e?.message || '登录失败，请重试'
    loading.value = false
  }
})

function goLogin() {
  uni.reLaunch({ url: '/pages/login/index' })
}
</script>

<template>
  <view class="page">
    <view v-if="loading && !errorMessage" class="box">
      <wd-loading />
      <text class="tip">正在登录…</text>
    </view>
    <view v-else class="box">
      <text class="err">{{ errorMessage || '登录失败' }}</text>
      <wd-button type="primary" size="medium" @click="goLogin">
        返回登录
      </wd-button>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f5f7fa;
}
.box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 24rpx;
  padding: 48rpx;
}
.tip {
  color: #64748b;
  font-size: 28rpx;
}
.err {
  color: #dc2626;
  font-size: 28rpx;
  text-align: center;
  margin-bottom: 16rpx;
}
</style>

<script setup lang="ts">
import { onHide, onLaunch, onShow } from '@dcloudio/uni-app'
import { getCurrentInstance, onMounted, onUnmounted } from 'vue'
import { navigateToInterceptor } from '@/router/interceptor'
import { tabbarStore } from '@/tabbar/store'
import { permission } from '@/router/permission'

const { proxy } = (getCurrentInstance() || {}) as any
const router = proxy?.$router

router && permission.install(router)

onLaunch((options) => {
  console.log('App.vue onLaunch', options)
})
onShow((options) => {
  console.log('App.vue onShow', options)
  // 处理直接进入页面路由的情况：如h5直接输入路由、微信小程序分享后进入等
  // https://github.com/unibest-tech/unibest/issues/192
  if (options?.path) {
    navigateToInterceptor.invoke({ url: `/${options.path}`, query: options.query })
  } else {
    navigateToInterceptor.invoke({ url: '/' })
  }
})
onHide(() => {
  console.log('App Hide')
})

// #ifdef H5
function syncTabbarWhenPageVisible() {
  if (document.visibilityState === 'visible') {
    tabbarStore.syncCurIdxByCurrentPageAsync()
  }
}

onMounted(() => {
  document.addEventListener('visibilitychange', syncTabbarWhenPageVisible)
  window.addEventListener('pageshow', syncTabbarWhenPageVisible)

  // OAuth 回调落在 /m/?code=&state=（无 hash）时，转到回调页完成登录
  try {
    const params = new URLSearchParams(window.location.search || '')
    const code = params.get('code')
    const state = params.get('state') || ''
    if (code) {
      const base = (import.meta.env.VITE_APP_PUBLIC_BASE || '/m/').replace(/\/?$/, '/')
      window.history.replaceState({}, document.title, base)
      const q = `code=${encodeURIComponent(code)}&state=${encodeURIComponent(state)}`
      uni.reLaunch({ url: `/pages/auth/oauth-callback?${q}` })
    }
  }
  catch (e) {
    console.warn('oauth bootstrap failed', e)
  }
})

onUnmounted(() => {
  document.removeEventListener('visibilitychange', syncTabbarWhenPageVisible)
  window.removeEventListener('pageshow', syncTabbarWhenPageVisible)
})
// #endif
</script>

<style lang="scss"></style>

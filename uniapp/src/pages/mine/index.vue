<!-- layout: tabbar -->
<script lang="ts" setup>
import { getMessageUnreadCount } from '@/api/message'
import { getTicketStatistics } from '@/api/workflow'
import { useUserStore } from '@/store/userStore'
import { onShow } from '@dcloudio/uni-app'
import { useToast } from '@wot-ui/ui'
import { computed, ref } from 'vue'

definePage({
  name: 'mine',
  layout: 'tabbar',
  style: {
    navigationBarTitleText: '我的',
  },
})

const toast = useToast()
const userStore = useUserStore()
const defaultAvatar = '/static/images/default-avatar.png'
const isLoading = ref(false)
const unread = ref(0)
const todoCount = ref(0)

const userInfo = computed(() => userStore.userInfo)
const displayName = computed(
  () => userInfo.value?.realName || userInfo.value?.name || userInfo.value?.username || '未登录',
)
const isLogin = computed(() => !!userStore.getAccessToken() && !!userInfo.value)

function handleLogout() {
  uni.showModal({
    title: '提示',
    content: '确认退出登录吗？',
    success(res) {
      if (res.confirm) {
        userStore.logout()
        toast.show('已退出登录')
      }
    },
  })
}

async function loadUserInfo() {
  if (!userStore.getAccessToken())
    return
  isLoading.value = true
  try {
    await userStore.getInfo()
  }
  catch (error) {
    console.error('获取用户信息失败', error)
  }
  finally {
    isLoading.value = false
  }
}

async function loadUnread() {
  if (!userStore.getAccessToken())
    return
  try {
    const c = await getMessageUnreadCount()
    unread.value = c?.total || 0
  }
  catch {
    unread.value = 0
  }
}

async function loadTodoCount() {
  if (!userStore.getAccessToken())
    return
  try {
    const s = await getTicketStatistics()
    todoCount.value = s?.total_todos || 0
  }
  catch {
    todoCount.value = 0
  }
}

function goMessages() {
  uni.navigateTo({ url: '/pages/message/index' })
}

function goWorkflow() {
  uni.navigateTo({ url: '/pages/workflow/todo' })
}

onShow(() => {
  loadUserInfo()
  loadUnread()
  loadTodoCount()
})
</script>

<template>
  <view class="p-3">
    <wd-card type="rectangle">
      <view class="flex items-center gap-3">
        <wd-avatar
          size="medium"
          shape="round"
          :src="userInfo?.avatar || defaultAvatar"
        />
        <view class="flex flex-col">
          <wd-text :text="displayName" size="16px" bold />
          <wd-text
            v-if="userInfo?.username"
            :text="`账号：${userInfo.username}`"
            size="12px"
            color="#999"
          />
        </view>
      </view>
    </wd-card>

    <wd-cell-group border custom-class="mt-3 rounded-2! overflow-hidden">
      <wd-cell
        title="消息中心"
        is-link
        :value="unread ? `${unread} 未读` : ''"
        @click="goMessages"
      />
      <wd-cell
        title="审批待办"
        is-link
        :value="todoCount ? `${todoCount} 待审` : ''"
        @click="goWorkflow"
      />
      <wd-cell title="关于销仓智联" is-link value="移动端" />
    </wd-cell-group>

    <wd-button
      v-if="isLogin"
      class="mt-4"
      size="large"
      block
      type="error"
      plain
      :loading="isLoading"
      @click="handleLogout"
    >
      退出登录
    </wd-button>
  </view>
</template>

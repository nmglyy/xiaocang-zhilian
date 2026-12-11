<script setup lang="ts">
import type { SysMessage, UserAnnouncement } from '@/api/message'
import {
  getMessageList,
  getMessageUnreadCount,
  getMyAnnouncementList,
  markAllMessagesRead,
} from '@/api/message'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { computed, ref, watch } from 'vue'

definePage({
  name: 'message-center',
  style: {
    navigationBarTitleText: '消息中心',
    enablePullDownRefresh: true,
  },
})

const mainTab = ref<'message' | 'announcement'>('message')
const loading = ref(false)
const messages = ref<SysMessage[]>([])
const announcements = ref<UserAnnouncement[]>([])
const unread = ref(0)
const filter = ref<'all' | 'unread'>('all')

const list = computed(() =>
  mainTab.value === 'message' ? messages.value : announcements.value,
)

function formatTime(val?: string | null) {
  if (!val)
    return ''
  return String(val).replace('T', ' ').slice(0, 16)
}

async function fetchMessages() {
  const res = await getMessageList({
    page: 1,
    pageSize: 50,
    status: filter.value === 'unread' ? 'unread' : undefined,
  })
  messages.value = res?.items || []
  try {
    const c = await getMessageUnreadCount()
    unread.value = c?.total || 0
  }
  catch {
    unread.value = 0
  }
}

async function fetchAnnouncements() {
  const res = await getMyAnnouncementList({ page: 1, pageSize: 50 })
  announcements.value = res?.items || []
}

async function refresh() {
  loading.value = true
  try {
    if (mainTab.value === 'message')
      await fetchMessages()
    else
      await fetchAnnouncements()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    loading.value = false
  }
}

function goMessage(item: SysMessage) {
  uni.navigateTo({ url: `/pages/message/detail?id=${item.id}&type=message` })
}

function goAnnouncement(item: UserAnnouncement) {
  uni.navigateTo({ url: `/pages/message/detail?id=${item.id}&type=announcement` })
}

async function readAll() {
  try {
    await markAllMessagesRead()
    uni.showToast({ title: '已全部已读', icon: 'success' })
    await fetchMessages()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '操作失败', icon: 'none' })
  }
}

watch(mainTab, () => refresh())
watch(filter, () => {
  if (mainTab.value === 'message')
    refresh()
})

onShow(() => refresh())

onPullDownRefresh(async () => {
  await refresh()
  uni.stopPullDownRefresh()
})
</script>

<template>
  <view class="page">
    <wd-tabs v-model="mainTab" sticky>
      <wd-tab :title="unread ? `消息(${unread})` : '消息'" name="message" />
      <wd-tab title="公告" name="announcement" />
    </wd-tabs>

    <view v-if="mainTab === 'message'" class="toolbar">
      <wd-radio-group v-model="filter" shape="button" checked-color="var(--wot-color-theme)">
        <wd-radio value="all">全部</wd-radio>
        <wd-radio value="unread">未读</wd-radio>
      </wd-radio-group>
      <wd-button size="small" plain @click="readAll">
        全部已读
      </wd-button>
    </view>

    <view v-if="loading && !list.length" class="state-box">
      <wd-loading />
    </view>
    <view v-else-if="!list.length" class="state-box">
      <wd-empty tip="暂无内容" />
    </view>

    <wd-cell-group v-else-if="mainTab === 'message'" border>
      <wd-cell
        v-for="item in messages"
        :key="item.id"
        :title="item.title"
        :label="[formatTime(item.created_at || item.sys_create_datetime), item.content].filter(Boolean).join(' · ')"
        is-link
        @click="goMessage(item)"
      >
        <template #value>
          <wd-tag v-if="item.status === 'unread'" type="danger" size="small">
            未读
          </wd-tag>
        </template>
      </wd-cell>
    </wd-cell-group>

    <wd-cell-group v-else border>
      <wd-cell
        v-for="item in announcements"
        :key="item.id"
        :title="item.title"
        :label="formatTime(item.published_at || item.sys_create_datetime)"
        is-link
        @click="goAnnouncement(item)"
      >
        <template #value>
          <wd-tag v-if="item.is_read === false" type="danger" size="small">
            未读
          </wd-tag>
        </template>
      </wd-cell>
    </wd-cell-group>
  </view>
</template>

<style lang="scss" scoped>
.page {
  padding-bottom: 32rpx;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16rpx 24rpx;
  gap: 16rpx;
}

.state-box {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 120rpx 24rpx;
}
</style>

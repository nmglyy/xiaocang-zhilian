<script setup lang="ts">
import type { SysMessage, UserAnnouncement } from '@/api/message'
import {
  getMessageDetail,
  getMyAnnouncementDetail,
  markAnnouncementRead,
  markMessageRead,
} from '@/api/message'
import { onLoad } from '@dcloudio/uni-app'
import { ref } from 'vue'

definePage({
  name: 'message-detail',
  style: {
    navigationBarTitleText: '详情',
  },
})

const id = ref('')
const type = ref<'message' | 'announcement'>('message')
const loading = ref(false)
const message = ref<SysMessage | null>(null)
const announcement = ref<UserAnnouncement | null>(null)

function formatTime(val?: string | null) {
  if (!val)
    return '-'
  return String(val).replace('T', ' ').slice(0, 16)
}

async function load() {
  if (!id.value)
    return
  loading.value = true
  try {
    if (type.value === 'message') {
      message.value = await getMessageDetail(id.value)
      if (message.value?.status === 'unread') {
        try {
          await markMessageRead(id.value)
          message.value.status = 'read'
        }
        catch { /* ignore */ }
      }
      if (message.value?.title)
        uni.setNavigationBarTitle({ title: message.value.title })
    }
    else {
      announcement.value = await getMyAnnouncementDetail(id.value)
      try {
        await markAnnouncementRead(id.value)
      }
      catch { /* ignore */ }
      if (announcement.value?.title)
        uni.setNavigationBarTitle({ title: announcement.value.title })
    }
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    loading.value = false
  }
}

onLoad((q) => {
  id.value = (q?.id as string) || ''
  type.value = ((q?.type as string) || 'message') as 'message' | 'announcement'
  load()
})
</script>

<template>
  <view class="page">
    <view v-if="loading" class="state-box">
      <wd-loading />
    </view>
    <template v-else-if="type === 'message' && message">
      <view class="title">{{ message.title }}</view>
      <view class="meta">
        {{ [message.sender_name, formatTime(message.created_at || message.sys_create_datetime)].filter(Boolean).join(' · ') }}
      </view>
      <view class="body">{{ message.content }}</view>
    </template>
    <template v-else-if="type === 'announcement' && announcement">
      <view class="title">{{ announcement.title }}</view>
      <view class="meta">
        {{ formatTime(announcement.published_at || announcement.sys_create_datetime) }}
      </view>
      <view class="body">{{ announcement.content || '无正文' }}</view>
    </template>
    <view v-else class="state-box">
      <wd-empty tip="内容不存在" />
    </view>
  </view>
</template>

<style lang="scss" scoped>
.page {
  padding: 32rpx 28rpx;
}

.state-box {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 120rpx 24rpx;
}

.title {
  font-size: 36rpx;
  font-weight: 600;
  color: var(--wot-color-title, #333);
  line-height: 1.4;
}

.meta {
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #999;
}

.body {
  margin-top: 28rpx;
  font-size: 28rpx;
  line-height: 1.7;
  color: #444;
  white-space: pre-wrap;
}
</style>

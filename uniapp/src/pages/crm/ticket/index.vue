<script setup lang="ts">
import type { CrmTicket } from '@/api/crm'
import { getCrmEngineerPool, getCrmTicketList } from '@/api/crm'
import { useUserStore } from '@/store/userStore'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { computed, ref, watch } from 'vue'

definePage({
  name: 'crm-ticket-hub',
  layout: 'tabbar',
  style: {
    navigationBarTitleText: '工单',
    enablePullDownRefresh: true,
  },
})

const userStore = useUserStore()
const mainTab = ref<'mine' | 'pool'>('mine')
const loading = ref(false)
const mineList = ref<CrmTicket[]>([])
const poolList = ref<CrmTicket[]>([])
const todayOnly = ref(false)

const statusLabel: Record<string, string> = {
  new: '新建',
  assigned: '已分派',
  processing: '处理中',
  pending_visit: '待上门',
  visiting: '上门中',
  pending_parts: '待备件',
  pending_return: '待退换',
  pending_confirm: '待确认',
  closed: '已结案',
  escalated: '已升级',
}

const list = computed(() => (mainTab.value === 'mine' ? mineList.value : poolList.value))

function formatTime(val?: string | null) {
  if (!val)
    return ''
  return val.replace('T', ' ').slice(0, 16)
}

async function fetchMine() {
  const uid = userStore.userInfo?.id
  const res = await getCrmTicketList({
    page: 1,
    pageSize: 50,
    assignee_id: uid || undefined,
  })
  const items = res?.items || []
  mineList.value = uid
    ? items.filter(t => String(t.assignee_id || '') === String(uid))
    : items
}

async function fetchPool() {
  const res = await getCrmEngineerPool(todayOnly.value)
  poolList.value = Array.isArray(res) ? res : []
}

async function refresh() {
  loading.value = true
  try {
    if (mainTab.value === 'mine')
      await fetchMine()
    else
      await fetchPool()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    loading.value = false
  }
}

function goDetail(item: CrmTicket) {
  uni.navigateTo({ url: `/pages/crm/ticket/detail?id=${item.id}` })
}

watch(mainTab, () => refresh())
watch(todayOnly, () => {
  if (mainTab.value === 'pool')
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
      <wd-tab title="我的工单" name="mine" />
      <wd-tab title="接单池" name="pool" />
    </wd-tabs>

    <view v-if="mainTab === 'pool'" class="filter-row">
      <wd-checkbox v-model="todayOnly">
        仅今日预约
      </wd-checkbox>
    </view>

    <view v-if="loading && !list.length" class="state-box">
      <wd-loading />
    </view>
    <view v-else-if="!list.length" class="state-box">
      <wd-empty :tip="mainTab === 'pool' ? '接单池暂无工单' : '暂无我的工单'" />
    </view>
    <view v-else>
      <wd-cell-group border>
        <wd-cell
          v-for="item in list"
          :key="item.id"
          :title="item.subject"
          :label="[
            item.ticket_no,
            item.client_name,
            item.contact_phone,
            formatTime(item.appointment_at),
            item.address,
          ].filter(Boolean).join(' · ')"
          is-link
          @click="goDetail(item)"
        >
          <template #value>
            <wd-tag
              size="small"
              plain
              :type="item.sla_breached ? 'danger' : 'primary'"
            >
              {{ statusLabel[item.status] || item.status }}
            </wd-tag>
          </template>
        </wd-cell>
      </wd-cell-group>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.page {
  padding-bottom: 32rpx;
}

.filter-row {
  padding: 16rpx 24rpx;
}

.state-box {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 120rpx 24rpx;
}
</style>

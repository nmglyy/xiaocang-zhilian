<script setup lang="ts">
import type { WorkflowTicket } from '@/api/workflow'
import {
  getCreatedTickets,
  getDoneTickets,
  getTicketStatistics,
  getTodoTickets,
} from '@/api/workflow'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { computed, ref, watch } from 'vue'

definePage({
  name: 'workflow-todo',
  style: {
    navigationBarTitleText: '审批待办',
    enablePullDownRefresh: true,
  },
})

type TabKey = 'todo' | 'done' | 'created'

const mainTab = ref<TabKey>('todo')
const loading = ref(false)
const list = ref<WorkflowTicket[]>([])
const todoCount = ref(0)

const tabTitle = computed(() => {
  const n = todoCount.value
  return {
    todo: n ? `待我审批(${n})` : '待我审批',
    done: '已审批',
    created: '我发起',
  }
})

function formatTime(val?: string | null) {
  if (!val)
    return ''
  return String(val).replace('T', ' ').slice(0, 16)
}

function subtitle(item: WorkflowTicket) {
  const parts = [
    item.workflow_name || item.business_type,
    item.applicant_name || item.applicant,
    formatTime(item.created_at),
  ].filter(Boolean)
  return parts.join(' · ')
}

async function fetchList() {
  const params = { page: 1, pageSize: 50 }
  let res
  if (mainTab.value === 'todo')
    res = await getTodoTickets(params)
  else if (mainTab.value === 'done')
    res = await getDoneTickets(params)
  else
    res = await getCreatedTickets(params)
  list.value = res?.items || []
}

async function fetchStats() {
  try {
    const s = await getTicketStatistics()
    todoCount.value = s?.total_todos || 0
  }
  catch {
    todoCount.value = 0
  }
}

async function refresh() {
  loading.value = true
  try {
    await Promise.all([fetchList(), fetchStats()])
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    loading.value = false
  }
}

function goDetail(item: WorkflowTicket) {
  uni.navigateTo({ url: `/pages/workflow/detail?id=${item.id}` })
}

watch(mainTab, () => refresh())

onShow(() => refresh())

onPullDownRefresh(async () => {
  await refresh()
  uni.stopPullDownRefresh()
})
</script>

<template>
  <view class="page">
    <wd-tabs v-model="mainTab" sticky>
      <wd-tab :title="tabTitle.todo" name="todo" />
      <wd-tab :title="tabTitle.done" name="done" />
      <wd-tab :title="tabTitle.created" name="created" />
    </wd-tabs>

    <view v-if="loading && !list.length" class="state-box">
      <wd-loading />
    </view>
    <view v-else-if="!list.length" class="state-box">
      <wd-empty tip="暂无审批单" />
    </view>

    <wd-cell-group v-else border>
      <wd-cell
        v-for="item in list"
        :key="item.id"
        :title="item.title || item.sn || '未命名审批'"
        :label="subtitle(item)"
        is-link
        @click="goDetail(item)"
      >
        <template #value>
          <wd-tag
            v-if="mainTab === 'todo' && item.can_approve"
            type="warning"
            size="small"
          >
            待审
          </wd-tag>
          <wd-tag
            v-else-if="item.state_name"
            type="primary"
            plain
            size="small"
          >
            {{ item.state_name }}
          </wd-tag>
          <wd-tag
            v-else-if="item.latest_action_label"
            plain
            size="small"
          >
            {{ item.latest_action_label }}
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

.state-box {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 120rpx 24rpx;
}
</style>

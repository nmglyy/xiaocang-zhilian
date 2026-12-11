<script setup lang="ts">
import type { CrmWorkbenchItem, CrmWorkbenchToday } from '@/api/crm'
import { doneCrmActivity, getCrmWorkbenchToday } from '@/api/crm'
import { useUserStore } from '@/store/userStore'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'

definePage({
  name: 'work',
  type: 'home',
  layout: 'tabbar',
  style: {
    navigationBarTitleText: '工作台',
    enablePullDownRefresh: true,
  },
})

const userStore = useUserStore()
const displayName = computed(
  () => userStore.userInfo?.realName || userStore.userInfo?.username || '同事',
)

const loading = ref(false)
const data = ref<CrmWorkbenchToday | null>(null)
const activeTab = ref<'all' | 'overdue' | 'follow' | 'visit' | 'task'>('all')

const shortcuts = [
  { title: '线索', desc: '跟进 / 转化', path: '/pages/crm/hub/index', tab: true },
  { title: '新建线索', desc: '快速录入', path: '/pages/crm/lead/form' },
  { title: '客户', desc: '档案 / 360', path: '/pages/crm/hub/index', tab: true },
  { title: '工单', desc: '接单 / 上门', path: '/pages/crm/ticket/index', tab: true },
]

const summaryCards = computed(() => {
  const s = data.value?.summary
  if (!s)
    return []
  return [
    { key: 'follow', label: '跟进', value: s.follow },
    { key: 'visit', label: '拜访', value: s.visit },
    { key: 'task', label: '任务', value: s.task },
    { key: 'overdue', label: '逾期', value: s.overdue },
  ] as const
})

const todoList = computed(() => {
  const d = data.value
  if (!d)
    return [] as Array<CrmWorkbenchItem & { _group: string }>
  const map: Record<string, CrmWorkbenchItem[]> = {
    overdue: d.overdue || [],
    follow: d.follow || [],
    visit: d.visit || [],
    task: [...(d.task || []), ...(d.collection || [])],
  }
  if (activeTab.value !== 'all') {
    return (map[activeTab.value] || []).map(i => ({ ...i, _group: activeTab.value }))
  }
  const order = ['overdue', 'follow', 'visit', 'task'] as const
  const list: Array<CrmWorkbenchItem & { _group: string }> = []
  for (const g of order) {
    for (const item of map[g] || [])
      list.push({ ...item, _group: g })
  }
  return list
})

const totalCount = computed(() => {
  const s = data.value?.summary
  if (!s)
    return 0
  return s.follow + s.visit + s.task + s.collection + s.overdue
})

function formatTime(val?: string | null) {
  if (!val)
    return ''
  return val.replace('T', ' ').slice(0, 16)
}

function groupLabel(g: string) {
  const m: Record<string, string> = {
    overdue: '逾期',
    follow: '跟进',
    visit: '拜访',
    task: '任务',
  }
  return m[g] || g
}

async function fetchData() {
  if (!userStore.getAccessToken())
    return
  loading.value = true
  try {
    data.value = await getCrmWorkbenchToday()
  }
  catch (e: any) {
    data.value = null
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    loading.value = false
  }
}

async function completeItem(row: CrmWorkbenchItem) {
  if (String(row.id).startsWith('next-follow-')) {
    if (row.related_type === 'client' && row.related_id) {
      uni.navigateTo({ url: `/pages/crm/account/360?client_id=${row.related_id}` })
      return
    }
    uni.switchTab({ url: '/pages/crm/hub/index' })
    return
  }
  // 拜访未签到 → 去签到页
  if (row.activity_type === 'visit' && !row.checkin_at) {
    const title = encodeURIComponent(row.title || '上门拜访')
    uni.navigateTo({
      url: `/pages/crm/activity/checkin?activity_id=${row.id}&title=${title}`,
    })
    return
  }
  try {
    await doneCrmActivity(row.id)
    uni.showToast({ title: '已完成', icon: 'success' })
    await fetchData()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '操作失败', icon: 'none' })
  }
}

function onShortcut(item: (typeof shortcuts)[0]) {
  if ((item as any).soon || !item.path) {
    uni.showToast({ title: `${item.title}即将开通`, icon: 'none' })
    return
  }
  if ((item as any).tab) {
    uni.switchTab({ url: item.path })
    return
  }
  uni.navigateTo({ url: item.path })
}

onShow(() => {
  if (!userStore.getAccessToken()) {
    uni.reLaunch({ url: '/pages/login/index' })
    return
  }
  fetchData()
})

onPullDownRefresh(async () => {
  await fetchData()
  uni.stopPullDownRefresh()
})
</script>

<template>
  <view class="page">
    <view class="hero">
      <text class="hello">你好，{{ displayName }}</text>
      <text class="sub">
        {{ data?.date || '今日' }} · 待办 {{ totalCount }} 项
        <text v-if="data?.summary?.ar_alert"> · 欠款客户 {{ data.summary.ar_alert }}</text>
      </text>
    </view>

    <view v-if="summaryCards.length" class="summary">
      <view
        v-for="c in summaryCards"
        :key="c.key"
        class="summary-item"
        @click="activeTab = c.key"
      >
        <text class="num" :class="{ danger: c.key === 'overdue' && c.value > 0 }">{{ c.value }}</text>
        <text class="label">{{ c.label }}</text>
      </view>
    </view>

    <view class="section-title">快捷入口</view>
    <wd-grid :column="2" clickable border>
      <wd-grid-item
        v-for="item in shortcuts"
        :key="item.title"
        :text="item.title"
        @itemclick="onShortcut(item)"
      />
    </wd-grid>

    <view class="section-head">
      <text class="section-title">今日待办</text>
      <wd-button size="small" plain :loading="loading" @click="fetchData">
        刷新
      </wd-button>
    </view>

    <wd-tabs v-model="activeTab" slidable="always">
      <wd-tab title="全部" name="all" />
      <wd-tab title="逾期" name="overdue" />
      <wd-tab title="跟进" name="follow" />
      <wd-tab title="拜访" name="visit" />
      <wd-tab title="任务" name="task" />
    </wd-tabs>

    <view v-if="loading && !data" class="state-box">
      <wd-loading />
    </view>
    <view v-else-if="!todoList.length" class="state-box">
      <wd-empty tip="今日暂无待办，去跟进一条线索吧" />
      <wd-button type="primary" size="small" class="mt-3" @click="onShortcut(shortcuts[0])">
        去线索列表
      </wd-button>
    </view>
    <view v-else class="todo-list">
      <wd-cell-group border>
        <wd-cell
          v-for="item in todoList"
          :key="`${item._group}-${item.id}`"
          :title="item.title"
          :label="[
            groupLabel(item._group),
            item.client_name,
            formatTime(item.due_at),
          ].filter(Boolean).join(' · ')"
          is-link
          @click="completeItem(item)"
        >
          <template #value>
            <wd-tag
              v-if="item._group === 'overdue'"
              type="danger"
              size="small"
            >
              逾期
            </wd-tag>
            <wd-tag
              v-else-if="item.status === 'open'"
              type="primary"
              size="small"
              plain
            >
              待办
            </wd-tag>
          </template>
        </wd-cell>
      </wd-cell-group>
      <view class="hint">点击条目可完成任务；拜访未签到会进入签到页</view>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.page {
  padding: 24rpx;
  padding-bottom: 48rpx;
  box-sizing: border-box;
}

.hero {
  margin-bottom: 24rpx;
  padding: 32rpx 28rpx;
  border-radius: 16rpx;
  background: var(--wot-color-theme, #4d80f0);
}

.hello {
  display: block;
  font-size: 36rpx;
  font-weight: 600;
  color: #fff;
}

.sub {
  display: block;
  margin-top: 8rpx;
  font-size: 26rpx;
  color: rgba(255, 255, 255, 0.85);
}

.summary {
  display: flex;
  gap: 16rpx;
  margin-bottom: 8rpx;
}

.summary-item {
  flex: 1;
  padding: 20rpx 0;
  text-align: center;
  border-radius: 12rpx;
  background: var(--wot-color-bg, #fff);
  box-shadow: 0 2rpx 8rpx rgba(0, 0, 0, 0.04);
}

.num {
  display: block;
  font-size: 36rpx;
  font-weight: 700;
  color: var(--wot-color-theme, #4d80f0);

  &.danger {
    color: var(--wot-color-danger, #fa4350);
  }
}

.label {
  display: block;
  margin-top: 4rpx;
  font-size: 22rpx;
  color: var(--wot-color-secondary, #999);
}

.section-title {
  margin: 28rpx 0 16rpx;
  font-size: 30rpx;
  font-weight: 600;
  color: var(--wot-color-title, #333);
}

.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 12rpx;

  .section-title {
    margin: 0;
  }
}

.state-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80rpx 24rpx;
}

.todo-list {
  margin-top: 8rpx;
}

.hint {
  margin-top: 16rpx;
  font-size: 22rpx;
  color: #999;
  text-align: center;
}

.mt-3 {
  margin-top: 24rpx;
}
</style>

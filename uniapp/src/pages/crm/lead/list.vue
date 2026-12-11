<script setup lang="ts">
import type { CrmLead } from '@/api/crm'
import { getCrmLeadList } from '@/api/crm'
import { onPullDownRefresh, onReachBottom, onShow } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'

definePage({
  name: 'crm-lead-list',
  style: {
    navigationBarTitleText: '线索',
    enablePullDownRefresh: true,
  },
})

const loading = ref(false)
const list = ref<CrmLead[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const keyword = ref('')
const status = ref<string>('open')
const finished = ref(false)

const statusTabs = [
  { name: 'open', title: '跟进中' },
  { name: 'converted', title: '已转化' },
  { name: 'discarded', title: '已废弃' },
  { name: '', title: '全部' },
]

const statusLabel: Record<string, string> = {
  open: '跟进中',
  converted: '已转化',
  discarded: '已废弃',
}

const emptyTip = computed(() => (keyword.value ? '没有匹配的线索' : '暂无线索，点右下角新建'))

async function fetchList(reset = false) {
  if (loading.value)
    return
  if (reset) {
    page.value = 1
    finished.value = false
    list.value = []
  }
  if (finished.value && !reset)
    return

  loading.value = true
  try {
    const res = await getCrmLeadList({
      page: page.value,
      pageSize,
      status: status.value || undefined,
      keyword: keyword.value.trim() || undefined,
    })
    const items = res?.items || []
    total.value = res?.total || 0
    list.value = reset ? items : [...list.value, ...items]
    if (list.value.length >= total.value || items.length < pageSize)
      finished.value = true
    else
      page.value += 1
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    loading.value = false
  }
}

function onSearch() {
  fetchList(true)
}

function onStatusChange({ name }: { name: string }) {
  status.value = name
  fetchList(true)
}

function goDetail(item: CrmLead) {
  uni.navigateTo({ url: `/pages/crm/lead/detail?id=${item.id}` })
}

function goCreate() {
  uni.navigateTo({ url: '/pages/crm/lead/form' })
}

function formatTime(val?: string | null) {
  if (!val)
    return ''
  return val.replace('T', ' ').slice(0, 16)
}

onShow(() => {
  fetchList(true)
})

onPullDownRefresh(async () => {
  await fetchList(true)
  uni.stopPullDownRefresh()
})

onReachBottom(() => {
  fetchList(false)
})
</script>

<template>
  <view class="page">
    <view class="search-bar">
      <wd-search
        v-model="keyword"
        placeholder="姓名 / 公司 / 手机"
        hide-cancel
        @search="onSearch"
        @clear="onSearch"
      />
    </view>

    <wd-tabs :model-value="status" @change="onStatusChange">
      <wd-tab
        v-for="t in statusTabs"
        :key="t.name || 'all'"
        :title="t.title"
        :name="t.name"
      />
    </wd-tabs>

    <view v-if="loading && !list.length" class="state-box">
      <wd-loading />
    </view>
    <view v-else-if="!list.length" class="state-box">
      <wd-empty :tip="emptyTip" />
      <wd-button type="primary" size="small" class="mt-3" @click="goCreate">
        新建线索
      </wd-button>
    </view>
    <view v-else>
      <wd-cell-group border>
        <wd-cell
          v-for="item in list"
          :key="item.id"
          :title="item.name"
          :label="[
            item.company,
            item.phone,
            item.owner_name,
            formatTime(item.next_follow_at || item.last_follow_at),
          ].filter(Boolean).join(' · ')"
          is-link
          @click="goDetail(item)"
        >
          <template #value>
            <wd-tag size="small" plain>
              {{ statusLabel[item.status] || item.status }}
            </wd-tag>
          </template>
        </wd-cell>
      </wd-cell-group>
      <view class="footer-tip">
        {{ finished ? `共 ${total} 条` : loading ? '加载中…' : '上拉加载更多' }}
      </view>
    </view>

    <view class="fab">
      <wd-button type="primary" round @click="goCreate">
        新建
      </wd-button>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.page {
  padding-bottom: 140rpx;
  box-sizing: border-box;
}

.search-bar {
  padding: 16rpx 24rpx 0;
}

.state-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 120rpx 24rpx;
}

.footer-tip {
  padding: 24rpx;
  text-align: center;
  font-size: 24rpx;
  color: #999;
}

.fab {
  position: fixed;
  right: 32rpx;
  bottom: calc(32rpx + env(safe-area-inset-bottom));
  z-index: 20;
}

.mt-3 {
  margin-top: 24rpx;
}
</style>

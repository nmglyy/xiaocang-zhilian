<script setup lang="ts">
import type { CrmAccount, CrmLead, CrmOpportunity } from '@/api/crm'
import {
  claimCrmPoolAccount,
  getCrmAccountList,
  getCrmLeadList,
  getCrmOpportunityList,
} from '@/api/crm'
import { onPullDownRefresh, onReachBottom, onShow } from '@dcloudio/uni-app'
import { computed, ref, watch } from 'vue'

definePage({
  name: 'crm-hub',
  layout: 'tabbar',
  style: {
    navigationBarTitleText: '客户',
    enablePullDownRefresh: true,
  },
})

const mainTab = ref<'lead' | 'account' | 'opportunity'>('lead')

const leadLoading = ref(false)
const leadList = ref<CrmLead[]>([])
const leadTotal = ref(0)
const leadPage = ref(1)
const leadFinished = ref(false)
const leadKeyword = ref('')
const leadStatus = ref('open')

const leadStatusTabs = [
  { name: 'open', title: '跟进中' },
  { name: 'converted', title: '已转化' },
  { name: 'discarded', title: '已废弃' },
  { name: '', title: '全部' },
]

const leadStatusLabel: Record<string, string> = {
  open: '跟进中',
  converted: '已转化',
  discarded: '已废弃',
}

const accountLoading = ref(false)
const accountList = ref<CrmAccount[]>([])
const accountTotal = ref(0)
const accountPage = ref(1)
const accountFinished = ref(false)
const accountKeyword = ref('')
const poolStatus = ref('private')
const claimingId = ref('')

const poolTabs = [
  { name: 'private', title: '私海' },
  { name: 'public', title: '公海' },
  { name: '', title: '全部' },
]

const stageLabel: Record<string, string> = {
  prospect: '潜客',
  active: '活跃',
  churn: '流失',
}

const oppLoading = ref(false)
const oppList = ref<CrmOpportunity[]>([])
const oppTotal = ref(0)
const oppPage = ref(1)
const oppFinished = ref(false)
const oppKeyword = ref('')
const oppStatus = ref('open')

const oppStatusTabs = [
  { name: 'open', title: '进行中' },
  { name: 'won', title: '赢单' },
  { name: 'lost', title: '输单' },
  { name: '', title: '全部' },
]

const oppStatusLabel: Record<string, string> = {
  open: '进行中',
  won: '赢单',
  lost: '输单',
}

const pageSize = 20

const emptyLeadTip = computed(() =>
  leadKeyword.value ? '没有匹配的线索' : '暂无线索，点右下角新建',
)
const emptyAccountTip = computed(() =>
  accountKeyword.value ? '没有匹配的客户' : '暂无客户档案',
)
const emptyOppTip = computed(() =>
  oppKeyword.value ? '没有匹配的商机' : '暂无商机',
)

function money(v?: number | string | null) {
  if (v == null || v === '')
    return ''
  const n = Number(v)
  if (!Number.isFinite(n))
    return String(v)
  return `¥${n.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}`
}

async function fetchLeads(reset = false) {
  if (leadLoading.value)
    return
  if (reset) {
    leadPage.value = 1
    leadFinished.value = false
    leadList.value = []
  }
  if (leadFinished.value && !reset)
    return

  leadLoading.value = true
  try {
    const res = await getCrmLeadList({
      page: leadPage.value,
      pageSize,
      status: leadStatus.value || undefined,
      keyword: leadKeyword.value.trim() || undefined,
    })
    const items = res?.items || []
    leadTotal.value = res?.total || 0
    leadList.value = reset ? items : [...leadList.value, ...items]
    if (leadList.value.length >= leadTotal.value || items.length < pageSize)
      leadFinished.value = true
    else
      leadPage.value += 1
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    leadLoading.value = false
  }
}

async function fetchAccounts(reset = false) {
  if (accountLoading.value)
    return
  if (reset) {
    accountPage.value = 1
    accountFinished.value = false
    accountList.value = []
  }
  if (accountFinished.value && !reset)
    return

  accountLoading.value = true
  try {
    const res = await getCrmAccountList({
      page: accountPage.value,
      pageSize,
      pool_status: poolStatus.value || undefined,
      keyword: accountKeyword.value.trim() || undefined,
    })
    const items = res?.items || []
    accountTotal.value = res?.total || 0
    accountList.value = reset ? items : [...accountList.value, ...items]
    if (accountList.value.length >= accountTotal.value || items.length < pageSize)
      accountFinished.value = true
    else
      accountPage.value += 1
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    accountLoading.value = false
  }
}

async function fetchOpps(reset = false) {
  if (oppLoading.value)
    return
  if (reset) {
    oppPage.value = 1
    oppFinished.value = false
    oppList.value = []
  }
  if (oppFinished.value && !reset)
    return

  oppLoading.value = true
  try {
    const res = await getCrmOpportunityList({
      page: oppPage.value,
      pageSize,
      status: oppStatus.value || undefined,
      keyword: oppKeyword.value.trim() || undefined,
    })
    const items = res?.items || []
    oppTotal.value = res?.total || 0
    oppList.value = reset ? items : [...oppList.value, ...items]
    if (oppList.value.length >= oppTotal.value || items.length < pageSize)
      oppFinished.value = true
    else
      oppPage.value += 1
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    oppLoading.value = false
  }
}

function refreshCurrent(reset = true) {
  if (mainTab.value === 'lead')
    return fetchLeads(reset)
  if (mainTab.value === 'opportunity')
    return fetchOpps(reset)
  return fetchAccounts(reset)
}

function formatTime(val?: string | null) {
  if (!val)
    return ''
  return val.replace('T', ' ').slice(0, 16)
}

function goLeadDetail(item: CrmLead) {
  uni.navigateTo({ url: `/pages/crm/lead/detail?id=${item.id}` })
}

function goLeadCreate() {
  uni.navigateTo({ url: '/pages/crm/lead/form' })
}

function goAccount360(item: CrmAccount) {
  if (!item.client_id) {
    uni.showToast({ title: '缺少客户 ID', icon: 'none' })
    return
  }
  uni.navigateTo({ url: `/pages/crm/account/360?client_id=${item.client_id}` })
}

function goOppDetail(item: CrmOpportunity) {
  uni.navigateTo({ url: `/pages/crm/opportunity/detail?id=${item.id}` })
}

async function claimAccount(item: CrmAccount) {
  if (claimingId.value)
    return
  uni.showModal({
    title: '领取公海客户',
    content: `确认领取「${item.client_name || '客户'}」到私海？`,
    success: async (res) => {
      if (!res.confirm)
        return
      claimingId.value = item.id
      try {
        await claimCrmPoolAccount(item.id)
        uni.showToast({ title: '领取成功', icon: 'success' })
        await fetchAccounts(true)
      }
      catch (err: any) {
        uni.showToast({ title: err?.message || '领取失败', icon: 'none' })
      }
      finally {
        claimingId.value = ''
      }
    },
  })
}

watch(mainTab, () => {
  refreshCurrent(true)
})

onShow(() => {
  refreshCurrent(true)
})

onPullDownRefresh(async () => {
  await refreshCurrent(true)
  uni.stopPullDownRefresh()
})

onReachBottom(() => {
  refreshCurrent(false)
})
</script>

<template>
  <view class="page">
    <wd-tabs v-model="mainTab" sticky>
      <wd-tab title="线索" name="lead" />
      <wd-tab title="客户" name="account" />
      <wd-tab title="商机" name="opportunity" />
    </wd-tabs>

    <view v-show="mainTab === 'lead'">
      <view class="search-bar">
        <wd-search
          v-model="leadKeyword"
          placeholder="姓名 / 公司 / 手机"
          hide-cancel
          @search="fetchLeads(true)"
          @clear="fetchLeads(true)"
        />
      </view>
      <wd-tabs v-model="leadStatus" @change="() => fetchLeads(true)">
        <wd-tab
          v-for="t in leadStatusTabs"
          :key="t.name || 'all'"
          :title="t.title"
          :name="t.name"
        />
      </wd-tabs>

      <view v-if="leadLoading && !leadList.length" class="state-box">
        <wd-loading />
      </view>
      <view v-else-if="!leadList.length" class="state-box">
        <wd-empty :tip="emptyLeadTip" />
        <wd-button type="primary" size="small" class="mt-3" @click="goLeadCreate">
          新建线索
        </wd-button>
      </view>
      <view v-else>
        <wd-cell-group border>
          <wd-cell
            v-for="item in leadList"
            :key="item.id"
            :title="item.name"
            :label="[
              item.company,
              item.phone,
              item.owner_name,
              formatTime(item.next_follow_at || item.last_follow_at),
            ].filter(Boolean).join(' · ')"
            is-link
            @click="goLeadDetail(item)"
          >
            <template #value>
              <wd-tag size="small" plain>
                {{ leadStatusLabel[item.status] || item.status }}
              </wd-tag>
            </template>
          </wd-cell>
        </wd-cell-group>
        <view class="footer-tip">
          {{ leadFinished ? `共 ${leadTotal} 条` : leadLoading ? '加载中…' : '上拉加载更多' }}
        </view>
      </view>

      <view class="fab">
        <wd-button type="primary" round @click="goLeadCreate">
          新建
        </wd-button>
      </view>
    </view>

    <view v-show="mainTab === 'account'">
      <view class="search-bar">
        <wd-search
          v-model="accountKeyword"
          placeholder="客户名 / 手机"
          hide-cancel
          @search="fetchAccounts(true)"
          @clear="fetchAccounts(true)"
        />
      </view>
      <wd-tabs v-model="poolStatus" @change="() => fetchAccounts(true)">
        <wd-tab
          v-for="t in poolTabs"
          :key="t.name || 'all'"
          :title="t.title"
          :name="t.name"
        />
      </wd-tabs>

      <view v-if="accountLoading && !accountList.length" class="state-box">
        <wd-loading />
      </view>
      <view v-else-if="!accountList.length" class="state-box">
        <wd-empty :tip="emptyAccountTip" />
      </view>
      <view v-else>
        <wd-cell-group border>
          <wd-cell
            v-for="item in accountList"
            :key="item.id"
            :title="item.client_name || '未命名客户'"
            :label="[
              item.client_phone,
              item.owner_name,
              stageLabel[item.stage] || item.stage,
              formatTime(item.next_follow_at || item.last_follow_at),
            ].filter(Boolean).join(' · ')"
            is-link
            @click="goAccount360(item)"
          >
            <template #value>
              <wd-button
                v-if="item.pool_status === 'public' || poolStatus === 'public'"
                size="small"
                type="primary"
                :loading="claimingId === item.id"
                @click.stop="claimAccount(item)"
              >
                领取
              </wd-button>
              <wd-tag v-else size="small" plain>
                私海
              </wd-tag>
            </template>
          </wd-cell>
        </wd-cell-group>
        <view class="footer-tip">
          {{ accountFinished ? `共 ${accountTotal} 条` : accountLoading ? '加载中…' : '上拉加载更多' }}
        </view>
      </view>
    </view>

    <view v-show="mainTab === 'opportunity'">
      <view class="search-bar">
        <wd-search
          v-model="oppKeyword"
          placeholder="商机名 / 客户"
          hide-cancel
          @search="fetchOpps(true)"
          @clear="fetchOpps(true)"
        />
      </view>
      <wd-tabs v-model="oppStatus" @change="() => fetchOpps(true)">
        <wd-tab
          v-for="t in oppStatusTabs"
          :key="t.name || 'all'"
          :title="t.title"
          :name="t.name"
        />
      </wd-tabs>

      <view v-if="oppLoading && !oppList.length" class="state-box">
        <wd-loading />
      </view>
      <view v-else-if="!oppList.length" class="state-box">
        <wd-empty :tip="emptyOppTip" />
      </view>
      <view v-else>
        <wd-cell-group border>
          <wd-cell
            v-for="item in oppList"
            :key="item.id"
            :title="item.name"
            :label="[
              item.client_name,
              item.stage_name,
              money(item.amount),
              item.owner_name,
            ].filter(Boolean).join(' · ')"
            is-link
            @click="goOppDetail(item)"
          >
            <template #value>
              <wd-tag
                size="small"
                plain
                :type="item.status === 'won' ? 'success' : item.status === 'lost' ? 'danger' : 'primary'"
              >
                {{ oppStatusLabel[item.status] || item.status }}
              </wd-tag>
            </template>
          </wd-cell>
        </wd-cell-group>
        <view class="footer-tip">
          {{ oppFinished ? `共 ${oppTotal} 条` : oppLoading ? '加载中…' : '上拉加载更多' }}
        </view>
      </view>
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

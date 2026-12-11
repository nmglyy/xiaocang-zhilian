<script setup lang="ts">
import type { CrmCustomer360 } from '@/api/crm'
import { createCrmActivity, getCrmCustomer360 } from '@/api/crm'
import { onLoad, onPullDownRefresh } from '@dcloudio/uni-app'
import { computed, reactive, ref } from 'vue'

definePage({
  name: 'crm-customer-360',
  style: {
    navigationBarTitleText: '客户 360',
    enablePullDownRefresh: true,
  },
})

const clientId = ref('')
const loading = ref(false)
const data = ref<CrmCustomer360 | null>(null)
const phaseFilter = ref('')
const followVisible = ref(false)
const acting = ref(false)

const followForm = reactive({
  title: '',
  content: '',
  next_follow_at: '' as string | number,
})

const phases = computed(() => data.value?.journey_phases || [])

const timeline = computed(() => {
  const list = data.value?.timeline || []
  if (!phaseFilter.value)
    return list
  return list.filter(i => i.phase === phaseFilter.value)
})

function money(v?: number | string | null) {
  if (v == null || v === '')
    return '-'
  const n = Number(v)
  if (!Number.isFinite(n))
    return String(v)
  return n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function formatTime(val?: string | null) {
  if (!val)
    return '-'
  return val.replace('T', ' ').slice(0, 16)
}

async function load() {
  if (!clientId.value)
    return
  loading.value = true
  try {
    data.value = await getCrmCustomer360(clientId.value)
    const name = data.value?.client?.name
    if (name)
      uni.setNavigationBarTitle({ title: name })
  }
  catch (e: any) {
    data.value = null
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    loading.value = false
  }
}

function openFollow() {
  followForm.title = `跟进：${data.value?.client?.name || ''}`
  followForm.content = ''
  followForm.next_follow_at = ''
  followVisible.value = true
}

function goCheckin() {
  if (!clientId.value)
    return
  const title = encodeURIComponent(`拜访：${data.value?.client?.name || ''}`)
  uni.navigateTo({
    url: `/pages/crm/activity/checkin?related_type=client&related_id=${clientId.value}&title=${title}`,
  })
}

async function submitFollow() {
  if (!clientId.value || !followForm.title.trim()) {
    uni.showToast({ title: '请填写标题', icon: 'none' })
    return
  }
  acting.value = true
  try {
    let nextFollow: string | undefined
    if (followForm.next_follow_at) {
      const raw = followForm.next_follow_at
      if (typeof raw === 'number') {
        const d = new Date(raw)
        const y = d.getFullYear()
        const m = String(d.getMonth() + 1).padStart(2, '0')
        const day = String(d.getDate()).padStart(2, '0')
        nextFollow = `${y}-${m}-${day}T09:00:00`
      }
      else {
        nextFollow = raw.includes('T') ? raw : `${raw}T09:00:00`
      }
    }
    await createCrmActivity({
      activity_type: 'follow',
      related_type: 'client',
      related_id: clientId.value,
      title: followForm.title.trim(),
      content: followForm.content.trim() || undefined,
      status: 'done',
      next_follow_at: nextFollow,
      channel: 'phone',
    })
    uni.showToast({ title: '已记录', icon: 'success' })
    followVisible.value = false
    await load()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '保存失败', icon: 'none' })
  }
  finally {
    acting.value = false
  }
}

onLoad((q) => {
  clientId.value = (q?.client_id as string) || ''
  load()
})

onPullDownRefresh(async () => {
  await load()
  uni.stopPullDownRefresh()
})
</script>

<template>
  <view class="page">
    <view v-if="loading && !data" class="state-box">
      <wd-loading />
    </view>
    <template v-else-if="data">
      <view class="hero">
        <text class="name">{{ data.client?.name || '客户' }}</text>
        <text class="meta">
          {{ [data.client?.number, data.client?.phone, data.profile?.owner_name].filter(Boolean).join(' · ') }}
        </text>
        <view class="finance">
          <view class="fi">
            <text class="v">{{ money(data.finance?.arrears_amount ?? data.client?.arrears_amount) }}</text>
            <text class="l">欠款</text>
          </view>
          <view class="fi">
            <text class="v">{{ money(data.finance?.credit_limit ?? data.client?.credit_limit) }}</text>
            <text class="l">信用额</text>
          </view>
          <view class="fi">
            <text class="v">{{ data.finance?.aging_bucket_label || '-' }}</text>
            <text class="l">账龄</text>
          </view>
        </view>
      </view>

      <wd-cell-group border title="档案">
        <wd-cell title="联系人" :value="data.client?.contact || '-'" />
        <wd-cell title="地址" :value="data.client?.address || '-'" />
        <wd-cell title="阶段" :value="data.profile?.stage || '-'" />
        <wd-cell title="来源" :value="data.profile?.source || '-'" />
        <wd-cell title="私海/公海" :value="data.profile?.pool_status === 'public' ? '公海' : '私海'" />
        <wd-cell title="下次跟进" :value="formatTime(data.profile?.next_follow_at)" />
        <wd-cell title="标签" :value="(data.profile?.tags || []).join('、') || '-'" />
      </wd-cell-group>

      <wd-cell-group
        v-if="data.contacts?.length"
        border
        title="联系人"
        custom-class="mt-group"
      >
        <wd-cell
          v-for="c in data.contacts"
          :key="c.id"
          :title="c.name + (c.is_primary ? '（主）' : '')"
          :label="[c.title, c.phone, c.role].filter(Boolean).join(' · ')"
        />
      </wd-cell-group>

      <view class="section-head">
        <text class="section-title">旅程时间线</text>
        <view class="head-actions">
          <wd-button size="small" plain type="warning" @click="goCheckin">
            签到
          </wd-button>
          <wd-button size="small" type="primary" plain @click="openFollow">
            写跟进
          </wd-button>
        </view>
      </view>

      <scroll-view scroll-x class="phase-scroll">
        <view class="phase-row">
          <wd-tag
            :type="!phaseFilter ? 'primary' : 'default'"
            round
            @click="phaseFilter = ''"
          >
            全部
          </wd-tag>
          <wd-tag
            v-for="p in phases"
            :key="p.key"
            :type="phaseFilter === p.key ? 'primary' : 'default'"
            round
            class="phase-tag"
            @click="phaseFilter = p.key"
          >
            {{ p.name }}
            <text v-if="data.phase_summary?.[p.key]">
              ({{ data.phase_summary[p.key] }})
            </text>
          </wd-tag>
        </view>
      </scroll-view>

      <view v-if="!timeline.length" class="empty-tl">
        暂无时间线事件
      </view>
      <wd-cell-group v-else border>
        <wd-cell
          v-for="item in timeline"
          :key="`${item.type}-${item.id}`"
          :title="item.title"
          :label="[
            formatTime(item.occurred_at),
            item.subtitle,
            item.ref_no,
            item.amount != null ? `¥${money(item.amount)}` : '',
            item.status,
          ].filter(Boolean).join(' · ')"
        />
      </wd-cell-group>
    </template>
    <view v-else class="state-box">
      <wd-empty tip="无法加载客户 360" />
    </view>

    <wd-popup v-model="followVisible" position="bottom" closable safe-area-inset-bottom>
      <view class="sheet">
        <view class="sheet-title">写跟进</view>
        <wd-input v-model="followForm.title" label="标题" label-width="80px" clearable />
        <wd-textarea
          v-model="followForm.content"
          label="内容"
          label-width="80px"
          placeholder="跟进纪要"
          :maxlength="500"
          show-word-limit
        />
        <wd-datetime-picker
          v-model="followForm.next_follow_at"
          type="date"
          label="下次跟进"
          label-width="80px"
        />
        <wd-button block type="primary" class="mt" :loading="acting" @click="submitFollow">
          保存
        </wd-button>
      </view>
    </wd-popup>
  </view>
</template>

<style lang="scss" scoped>
.page {
  padding: 24rpx;
  padding-bottom: 48rpx;
}

.state-box {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 120rpx 24rpx;
}

.hero {
  margin-bottom: 24rpx;
  padding: 28rpx;
  border-radius: 16rpx;
  background: var(--wot-color-theme, #4d80f0);
  color: #fff;
}

.name {
  display: block;
  font-size: 36rpx;
  font-weight: 600;
}

.meta {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  opacity: 0.9;
}

.finance {
  display: flex;
  margin-top: 24rpx;
  gap: 12rpx;
}

.fi {
  flex: 1;
  text-align: center;
  padding: 12rpx 0;
  border-radius: 12rpx;
  background: rgba(255, 255, 255, 0.15);

  .v {
    display: block;
    font-size: 28rpx;
    font-weight: 600;
  }

  .l {
    display: block;
    margin-top: 4rpx;
    font-size: 20rpx;
    opacity: 0.85;
  }
}

.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 28rpx 0 12rpx;
}

.head-actions {
  display: flex;
  gap: 12rpx;
}

.section-title {
  font-size: 30rpx;
  font-weight: 600;
  color: var(--wot-color-title, #333);
}

.phase-scroll {
  width: 100%;
  white-space: nowrap;
  margin-bottom: 16rpx;
}

.phase-row {
  display: inline-flex;
  gap: 12rpx;
  padding: 4rpx 0;
}

.phase-tag {
  margin-left: 0;
}

.empty-tl {
  padding: 32rpx;
  text-align: center;
  color: #999;
  font-size: 26rpx;
}

.sheet {
  padding: 32rpx 24rpx calc(24rpx + env(safe-area-inset-bottom));
}

.sheet-title {
  margin-bottom: 16rpx;
  font-size: 32rpx;
  font-weight: 600;
  text-align: center;
}

.mt {
  margin-top: 20rpx;
}

:deep(.mt-group) {
  margin-top: 16rpx;
}
</style>

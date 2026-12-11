<script setup lang="ts">
import type { CrmActivity, CrmLead } from '@/api/crm'
import {
  assignCrmLead,
  convertCrmLead,
  createCrmActivity,
  discardCrmLead,
  getCrmActivityList,
  getCrmLeadDetail,
  getUserOptions,
} from '@/api/crm'
import { onLoad } from '@dcloudio/uni-app'
import { computed, reactive, ref } from 'vue'

definePage({
  name: 'crm-lead-detail',
  style: {
    navigationBarTitleText: '线索详情',
  },
})

const id = ref('')
const loading = ref(false)
const acting = ref(false)
const lead = ref<CrmLead | null>(null)
const activities = ref<CrmActivity[]>([])

const followVisible = ref(false)
const convertVisible = ref(false)
const discardVisible = ref(false)
const assignVisible = ref(false)
const userOptions = ref<Array<{ id: string; name: string; username: string }>>([])
const userFilter = ref('')

const filteredUsers = computed(() => {
  const q = userFilter.value.trim().toLowerCase()
  if (!q)
    return userOptions.value.slice(0, 50)
  return userOptions.value
    .filter(u =>
      (u.name || '').toLowerCase().includes(q)
      || (u.username || '').toLowerCase().includes(q),
    )
    .slice(0, 50)
})

const statusLabel: Record<string, string> = {
  open: '跟进中',
  converted: '已转化',
  discarded: '已废弃',
}

const typeLabel: Record<string, string> = {
  follow: '跟进',
  visit: '拜访',
  task: '任务',
  collection: '催收',
}

const canAct = computed(() => lead.value?.status === 'open')

const followForm = reactive({
  activity_type: 'follow' as 'follow' | 'visit',
  title: '',
  content: '',
  next_follow_at: '' as string | number,
})

const convertForm = reactive({
  create_opportunity: true,
  create_contact: true,
  opportunity_name: '',
  amount: '' as string | number,
})

const discardReason = ref('')

function formatTime(val?: string | null) {
  if (!val)
    return '-'
  return val.replace('T', ' ').slice(0, 16)
}

async function load() {
  if (!id.value)
    return
  loading.value = true
  try {
    lead.value = await getCrmLeadDetail(id.value)
    await loadActivities()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    loading.value = false
  }
}

async function loadActivities() {
  try {
    const res = await getCrmActivityList({
      page: 1,
      pageSize: 20,
      related_type: 'lead',
      related_id: id.value,
    })
    activities.value = res?.items || []
  }
  catch {
    activities.value = []
  }
}

function openFollow() {
  followForm.activity_type = 'follow'
  followForm.title = `跟进：${lead.value?.name || ''}`
  followForm.content = ''
  followForm.next_follow_at = ''
  followVisible.value = true
}

function openConvert() {
  convertForm.create_opportunity = true
  convertForm.create_contact = true
  convertForm.opportunity_name = `${lead.value?.company || lead.value?.name || ''}-商机`
  convertForm.amount = lead.value?.budget != null ? String(lead.value.budget) : ''
  convertVisible.value = true
}

function openDiscard() {
  discardReason.value = ''
  discardVisible.value = true
}

function goCheckin() {
  if (!lead.value)
    return
  const title = encodeURIComponent(`拜访：${lead.value.name}`)
  uni.navigateTo({
    url: `/pages/crm/activity/checkin?related_type=lead&related_id=${lead.value.id}&title=${title}`,
  })
}

async function openAssign() {
  assignVisible.value = true
  userFilter.value = ''
  if (!userOptions.value.length) {
    try {
      const list = await getUserOptions()
      userOptions.value = Array.isArray(list) ? list : []
    }
    catch (e: any) {
      uni.showToast({ title: e?.message || '加载用户失败', icon: 'none' })
    }
  }
}

async function doAssign(userId: string, userName: string) {
  if (!lead.value)
    return
  acting.value = true
  try {
    await assignCrmLead(lead.value.id, userId)
    uni.showToast({ title: `已分配给 ${userName}`, icon: 'success' })
    assignVisible.value = false
    await load()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '分配失败', icon: 'none' })
  }
  finally {
    acting.value = false
  }
}

async function submitFollow() {
  if (!lead.value)
    return
  if (!followForm.title.trim()) {
    uni.showToast({ title: '请填写标题', icon: 'none' })
    return
  }
  acting.value = true
  try {
    let nextFollow: string | undefined
    if (followForm.next_follow_at) {
      const raw = followForm.next_follow_at as string | number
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
      activity_type: followForm.activity_type,
      related_type: 'lead',
      related_id: lead.value.id,
      title: followForm.title.trim(),
      content: followForm.content.trim() || undefined,
      status: 'done',
      next_follow_at: nextFollow,
      channel: followForm.activity_type === 'visit' ? 'visit' : 'phone',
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

async function submitConvert() {
  if (!lead.value)
    return
  acting.value = true
  try {
    const amountNum
      = convertForm.amount === '' || convertForm.amount == null
        ? undefined
        : Number(convertForm.amount)
    const result = await convertCrmLead(lead.value.id, {
      create_opportunity: convertForm.create_opportunity,
      create_contact: convertForm.create_contact,
      opportunity_name: convertForm.opportunity_name.trim() || undefined,
      amount: Number.isFinite(amountNum as number) ? (amountNum as number) : undefined,
      contact_role: 'other',
      contact_as_primary: true,
    })
    uni.showToast({ title: '转化成功', icon: 'success' })
    convertVisible.value = false
    await load()
    if (result?.client_id) {
      uni.showModal({
        title: '转化成功',
        content: '已生成客户，是否查看客户 360？',
        success: (res) => {
          if (res.confirm) {
            uni.redirectTo({
              url: `/pages/crm/account/360?client_id=${result.client_id}`,
            })
          }
        },
      })
    }
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '转化失败', icon: 'none' })
  }
  finally {
    acting.value = false
  }
}

async function submitDiscard() {
  if (!lead.value)
    return
  if (!discardReason.value.trim()) {
    uni.showToast({ title: '请填写废弃原因', icon: 'none' })
    return
  }
  acting.value = true
  try {
    await discardCrmLead(lead.value.id, discardReason.value.trim())
    uni.showToast({ title: '已废弃', icon: 'success' })
    discardVisible.value = false
    await load()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '操作失败', icon: 'none' })
  }
  finally {
    acting.value = false
  }
}

onLoad((q) => {
  id.value = (q?.id as string) || ''
  load()
})
</script>

<template>
  <view class="page">
    <view v-if="loading && !lead" class="state-box">
      <wd-loading />
    </view>
    <template v-else-if="lead">
      <wd-cell-group border title="基本信息">
        <wd-cell title="姓名" :value="lead.name" />
        <wd-cell title="公司" :value="lead.company || '-'" />
        <wd-cell title="手机" :value="lead.phone || '-'" />
        <wd-cell title="邮箱" :value="lead.email || '-'" />
        <wd-cell title="来源" :value="lead.source || '-'" />
        <wd-cell title="状态" :value="statusLabel[lead.status] || lead.status" />
        <wd-cell title="负责人" :value="lead.owner_name || '-'" />
        <wd-cell title="预算" :value="lead.budget != null ? String(lead.budget) : '-'" />
        <wd-cell title="意向" :value="lead.intent_category || '-'" />
        <wd-cell title="下次跟进" :value="formatTime(lead.next_follow_at)" />
        <wd-cell title="最近跟进" :value="formatTime(lead.last_follow_at)" />
        <wd-cell title="备注" :value="lead.remark || '-'" />
        <wd-cell
          v-if="lead.status === 'discarded'"
          title="废弃原因"
          :value="lead.discard_reason || '-'"
        />
      </wd-cell-group>

      <view class="section-title">跟进记录</view>
      <view v-if="!activities.length" class="empty-act">
        暂无跟进记录
      </view>
      <wd-cell-group v-else border>
        <wd-cell
          v-for="a in activities"
          :key="a.id"
          :title="a.title"
          :label="[
            typeLabel[a.activity_type] || a.activity_type,
            formatTime(a.done_at || a.sys_create_datetime),
            a.content,
          ].filter(Boolean).join(' · ')"
        />
      </wd-cell-group>

      <view v-if="canAct" class="actions">
        <wd-button block type="primary" @click="openFollow">
          写跟进
        </wd-button>
        <wd-button block plain type="warning" class="mt" @click="goCheckin">
          拜访签到
        </wd-button>
        <wd-button block plain class="mt" @click="openAssign">
          分配负责人
        </wd-button>
        <wd-button block plain type="success" class="mt" @click="openConvert">
          转化为客户
        </wd-button>
        <wd-button block plain type="error" class="mt" @click="openDiscard">
          废弃
        </wd-button>
      </view>
      <view v-else class="tip">
        当前状态不可编辑（仅跟进中可操作）
      </view>
    </template>
    <view v-else class="state-box">
      <wd-empty tip="线索不存在或无权访问" />
    </view>

    <!-- 写跟进 -->
    <wd-popup v-model="followVisible" position="bottom" closable safe-area-inset-bottom>
      <view class="sheet">
        <view class="sheet-title">写跟进</view>
        <wd-cell title="类型" title-width="80px" center>
          <wd-radio-group v-model="followForm.activity_type" shape="button">
            <wd-radio value="follow">电话/跟进</wd-radio>
            <wd-radio value="visit">拜访</wd-radio>
          </wd-radio-group>
        </wd-cell>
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
        <wd-button
          block
          type="primary"
          class="mt"
          :loading="acting"
          @click="submitFollow"
        >
          保存
        </wd-button>
      </view>
    </wd-popup>

    <!-- 转化 -->
    <wd-popup v-model="convertVisible" position="bottom" closable safe-area-inset-bottom>
      <view class="sheet">
        <view class="sheet-title">转化为客户</view>
        <wd-cell title="创建商机" title-width="100px" center>
          <wd-switch v-model="convertForm.create_opportunity" />
        </wd-cell>
        <wd-cell title="写入联系人" title-width="100px" center>
          <wd-switch v-model="convertForm.create_contact" />
        </wd-cell>
        <template v-if="convertForm.create_opportunity">
          <wd-input
            v-model="convertForm.opportunity_name"
            label="商机名称"
            label-width="100px"
            clearable
          />
          <wd-input
            v-model="convertForm.amount"
            label="预计金额"
            label-width="100px"
            type="digit"
            clearable
            placeholder="选填"
          />
        </template>
        <view class="sheet-hint">
          未选合并客户时：有手机号则按手机合并已有客户，否则新建。
        </view>
        <wd-button
          block
          type="success"
          class="mt"
          :loading="acting"
          @click="submitConvert"
        >
          确认转化
        </wd-button>
      </view>
    </wd-popup>

    <!-- 废弃 -->
    <wd-popup v-model="discardVisible" position="bottom" closable safe-area-inset-bottom>
      <view class="sheet">
        <view class="sheet-title">废弃线索</view>
        <wd-textarea
          v-model="discardReason"
          label="原因"
          label-width="80px"
          placeholder="必填"
          :maxlength="200"
          show-word-limit
        />
        <wd-button
          block
          type="error"
          class="mt"
          :loading="acting"
          @click="submitDiscard"
        >
          确认废弃
        </wd-button>
      </view>
    </wd-popup>

    <!-- 分配 -->
    <wd-popup v-model="assignVisible" position="bottom" closable safe-area-inset-bottom>
      <view class="sheet">
        <view class="sheet-title">分配负责人</view>
        <wd-search
          v-model="userFilter"
          placeholder="搜索姓名 / 账号"
          hide-cancel
        />
        <wd-cell-group border>
          <wd-cell
            v-for="u in filteredUsers"
            :key="u.id"
            :title="u.name"
            :label="u.username"
            is-link
            @click="doAssign(u.id, u.name)"
          />
        </wd-cell-group>
        <view v-if="!filteredUsers.length" class="empty-act">
          无匹配用户
        </view>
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

.section-title {
  margin: 28rpx 0 12rpx;
  font-size: 30rpx;
  font-weight: 600;
  color: var(--wot-color-title, #333);
}

.empty-act {
  padding: 24rpx;
  font-size: 26rpx;
  color: #999;
  text-align: center;
}

.actions {
  margin-top: 32rpx;
}

.mt {
  margin-top: 20rpx;
}

.tip {
  margin-top: 32rpx;
  text-align: center;
  font-size: 26rpx;
  color: #999;
}

.sheet {
  padding: 32rpx 24rpx calc(24rpx + env(safe-area-inset-bottom));
  max-height: 80vh;
  overflow-y: auto;
}

.sheet-title {
  margin-bottom: 16rpx;
  font-size: 32rpx;
  font-weight: 600;
  text-align: center;
}

.sheet-hint {
  margin-top: 16rpx;
  font-size: 24rpx;
  color: #999;
  line-height: 1.5;
}
</style>

<script setup lang="ts">
import type { ApprovalRecord, TicketApprovalInfo, WorkflowTicket } from '@/api/workflow'
import {
  APPROVAL_STATUS_LABEL,
  approveTicket,
  getTicketApprovalInfo,
  getWorkflowTicketDetail,
  rejectTicket,
} from '@/api/workflow'
import { onLoad } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'

definePage({
  name: 'workflow-detail',
  style: {
    navigationBarTitleText: '审批详情',
  },
})

const id = ref('')
const loading = ref(false)
const acting = ref(false)
const ticket = ref<WorkflowTicket | null>(null)
const info = ref<TicketApprovalInfo | null>(null)

const actionVisible = ref(false)
const actionType = ref<'approve' | 'reject'>('approve')
const comment = ref('')

const canApprove = computed(() => !!info.value?.can_approve)

function formatTime(val?: string | null) {
  if (!val)
    return '-'
  return String(val).replace('T', ' ').slice(0, 16)
}

function statusText(status: number) {
  return APPROVAL_STATUS_LABEL[status] || `状态${status}`
}

function statusType(status: number): 'success' | 'danger' | 'warning' | 'primary' {
  if (status === 1)
    return 'success'
  if (status === 2)
    return 'danger'
  if (status === 0)
    return 'warning'
  return 'primary'
}

async function load() {
  if (!id.value)
    return
  loading.value = true
  try {
    const [detail, approval] = await Promise.all([
      getWorkflowTicketDetail(id.value),
      getTicketApprovalInfo(id.value),
    ])
    ticket.value = detail
    info.value = approval
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    loading.value = false
  }
}

function openAction(type: 'approve' | 'reject') {
  actionType.value = type
  comment.value = ''
  actionVisible.value = true
}

async function submitAction() {
  if (!id.value)
    return
  if (actionType.value === 'reject' && !comment.value.trim()) {
    uni.showToast({ title: '请填写驳回原因', icon: 'none' })
    return
  }
  acting.value = true
  try {
    if (actionType.value === 'approve')
      await approveTicket(id.value, comment.value.trim())
    else
      await rejectTicket(id.value, comment.value.trim())
    uni.showToast({
      title: actionType.value === 'approve' ? '已通过' : '已驳回',
      icon: 'success',
    })
    actionVisible.value = false
    await load()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '操作失败', icon: 'none' })
  }
  finally {
    acting.value = false
  }
}

function recordLine(r: ApprovalRecord) {
  const parts = [
    r.approver_name || r.approver,
    r.state_name,
    formatTime(r.approval_time || r.sys_create_datetime),
  ].filter(Boolean)
  return parts.join(' · ')
}

onLoad((q) => {
  id.value = String(q?.id || '')
  load()
})
</script>

<template>
  <view class="page">
    <view v-if="loading && !ticket" class="state-box">
      <wd-loading />
    </view>

    <template v-else-if="ticket">
      <wd-card type="rectangle">
        <view class="title">
          {{ ticket.title || ticket.sn }}
        </view>
        <view class="meta">
          <text>单号 {{ ticket.sn || '-' }}</text>
          <wd-tag v-if="ticket.state_name" type="primary" plain size="small">
            {{ ticket.state_name }}
          </wd-tag>
        </view>
      </wd-card>

      <wd-cell-group border custom-class="mt-3">
        <wd-cell title="流程" :value="ticket.workflow_name || '-'" />
        <wd-cell title="申请人" :value="ticket.applicant_name || ticket.applicant || '-'" />
        <wd-cell title="业务单号" :value="ticket.business_number || ticket.business_id || '-'" />
        <wd-cell title="业务类型" :value="ticket.business_type || '-'" />
        <wd-cell title="提交时间" :value="formatTime(ticket.created_at)" />
        <wd-cell
          v-if="ticket.current_approver_names?.length"
          title="当前审批人"
          :value="ticket.current_approver_names.join('、')"
        />
      </wd-cell-group>

      <view class="section-title">
        审批进度
      </view>
      <wd-cell-group v-if="info?.current_approvers?.length" border>
        <wd-cell
          v-for="r in info.current_approvers"
          :key="r.id"
          :title="r.approver_name || r.approver"
          :label="r.state_name || '当前节点'"
        >
          <template #value>
            <wd-tag type="warning" size="small">
              待审批
            </wd-tag>
          </template>
        </wd-cell>
      </wd-cell-group>
      <view v-else class="empty-hint">
        暂无待审人
      </view>

      <view class="section-title">
        审批历史
      </view>
      <wd-cell-group v-if="info?.approval_history?.length" border>
        <wd-cell
          v-for="r in info.approval_history"
          :key="r.id"
          :title="statusText(r.status)"
          :label="[recordLine(r), r.comment].filter(Boolean).join(' · ')"
        >
          <template #value>
            <wd-tag :type="statusType(r.status)" size="small" plain>
              {{ statusText(r.status) }}
            </wd-tag>
          </template>
        </wd-cell>
      </wd-cell-group>
      <view v-else class="empty-hint">
        暂无历史记录
      </view>

      <view v-if="canApprove" class="actions">
        <wd-button type="error" plain block :loading="acting" @click="openAction('reject')">
          驳回
        </wd-button>
        <wd-button type="primary" block :loading="acting" @click="openAction('approve')">
          同意
        </wd-button>
      </view>
    </template>

    <wd-popup v-model="actionVisible" position="bottom" closable round>
      <view class="popup-body">
        <view class="popup-title">
          {{ actionType === 'approve' ? '同意审批' : '驳回审批' }}
        </view>
        <wd-textarea
          v-model="comment"
          :placeholder="actionType === 'approve' ? '可选：填写审批意见' : '请填写驳回原因'"
          :maxlength="200"
        />
        <wd-button
          class="mt-3"
          block
          :type="actionType === 'approve' ? 'primary' : 'error'"
          :loading="acting"
          @click="submitAction"
        >
          确认{{ actionType === 'approve' ? '通过' : '驳回' }}
        </wd-button>
      </view>
    </wd-popup>
  </view>
</template>

<style lang="scss" scoped>
.page {
  padding: 24rpx;
  padding-bottom: 160rpx;
}

.title {
  font-size: 34rpx;
  font-weight: 600;
  line-height: 1.4;
}

.meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 12rpx;
  color: #888;
  font-size: 24rpx;
}

.section-title {
  margin: 28rpx 8rpx 12rpx;
  font-size: 28rpx;
  font-weight: 600;
  color: #333;
}

.empty-hint {
  padding: 24rpx;
  color: #999;
  font-size: 26rpx;
}

.actions {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24rpx;
  padding: 24rpx 32rpx calc(24rpx + env(safe-area-inset-bottom));
  background: #fff;
  box-shadow: 0 -4rpx 20rpx rgba(0, 0, 0, 0.06);
}

.state-box {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 120rpx 24rpx;
}

.popup-body {
  padding: 32rpx;
}

.popup-title {
  margin-bottom: 24rpx;
  font-size: 32rpx;
  font-weight: 600;
}

.mt-3 {
  margin-top: 24rpx;
}
</style>

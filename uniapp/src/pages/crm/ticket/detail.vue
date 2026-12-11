<script setup lang="ts">
import type { CrmTicket } from '@/api/crm'
import {
  acceptCrmTicket,
  checkinCrmTicket,
  completeCrmTicketVisit,
  getCrmTicketDetail,
  reportCrmTicketException,
  saveCrmTicketServiceNote,
} from '@/api/crm'
import { onLoad } from '@dcloudio/uni-app'
import { computed, reactive, ref } from 'vue'

definePage({
  name: 'crm-ticket-detail',
  style: {
    navigationBarTitleText: '工单详情',
  },
})

const id = ref('')
const loading = ref(false)
const acting = ref(false)
const ticket = ref<CrmTicket | null>(null)
const noteVisible = ref(false)
const checkinVisible = ref(false)
const exceptionVisible = ref(false)

const noteForm = reactive({
  service_note: '',
  fault_phenomenon: '',
  treatment_measures: '',
  parts_replaced: '',
})

const checkinForm = reactive({
  address: '',
  lat: null as number | null,
  lng: null as number | null,
  located: false,
  denied: false,
})

const exceptionForm = reactive({
  exception_code: 'customer_absent',
  exception_note: '',
  reschedule_at: '' as string | number,
})

const exceptionOptions = [
  { value: 'customer_absent', label: '客户不在' },
  { value: 'refuse_repair', label: '拒修' },
  { value: 'reschedule', label: '改约' },
  { value: 'other', label: '其他异常' },
]

const statusLabel: Record<string, string> = {
  new: '新建',
  assigned: '已分派',
  processing: '处理中',
  pending_visit: '待上门',
  visiting: '上门中',
  pending_parts: '待备件',
  pending_return: '待退换审核',
  pending_confirm: '待客户确认',
  closed: '已结案',
  escalated: '已升级',
}

const exceptionLabel: Record<string, string> = {
  customer_absent: '客户不在',
  refuse_repair: '拒修',
  reschedule: '改约',
  other: '其他异常',
}

const canAccept = computed(() => {
  const s = ticket.value?.status
  return s === 'assigned' || s === 'pending_visit'
})

const canCheckin = computed(() => {
  const t = ticket.value
  if (!t || t.checkin_at)
    return false
  return ['pending_visit', 'assigned', 'processing'].includes(t.status)
})

const canComplete = computed(() => {
  const t = ticket.value
  if (!t)
    return false
  return t.status === 'visiting' || (!!t.checkin_at && t.status !== 'closed')
})

const canException = computed(() => {
  const s = ticket.value?.status
  return s === 'pending_visit' || s === 'visiting' || s === 'assigned'
})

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
    ticket.value = await getCrmTicketDetail(id.value)
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    loading.value = false
  }
}

async function doAccept() {
  if (!ticket.value)
    return
  acting.value = true
  try {
    await acceptCrmTicket(ticket.value.id)
    uni.showToast({ title: '已接单', icon: 'success' })
    await load()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '接单失败', icon: 'none' })
  }
  finally {
    acting.value = false
  }
}

function openCheckin() {
  checkinForm.address = ticket.value?.address || ''
  checkinForm.lat = null
  checkinForm.lng = null
  checkinForm.located = false
  checkinForm.denied = false
  checkinVisible.value = true
  requestLocation()
}

function requestLocation() {
  uni.getLocation({
    type: 'gcj02',
    success: (res) => {
      checkinForm.lat = res.latitude
      checkinForm.lng = res.longitude
      checkinForm.located = true
      checkinForm.denied = false
    },
    fail: () => {
      checkinForm.located = false
      checkinForm.denied = true
      uni.showToast({ title: '定位失败，请手填地址', icon: 'none' })
    },
  })
}

async function submitCheckin() {
  if (!ticket.value)
    return
  if (!checkinForm.located && !checkinForm.address.trim()) {
    uni.showToast({ title: '请定位或手填地址', icon: 'none' })
    return
  }
  acting.value = true
  try {
    const address = checkinForm.denied && checkinForm.address.trim()
      ? `[未定位] ${checkinForm.address.trim()}`
      : checkinForm.address.trim() || undefined
    await checkinCrmTicket(ticket.value.id, {
      lat: checkinForm.lat ?? undefined,
      lng: checkinForm.lng ?? undefined,
      address,
    })
    uni.showToast({ title: '签到成功', icon: 'success' })
    checkinVisible.value = false
    await load()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '签到失败', icon: 'none' })
  }
  finally {
    acting.value = false
  }
}

function openNote() {
  noteForm.service_note = ticket.value?.service_note || ''
  noteForm.fault_phenomenon = ticket.value?.fault_phenomenon || ''
  noteForm.treatment_measures = ticket.value?.treatment_measures || ''
  noteForm.parts_replaced = ticket.value?.parts_replaced || ''
  noteVisible.value = true
}

async function submitNote() {
  if (!ticket.value)
    return
  acting.value = true
  try {
    await saveCrmTicketServiceNote(ticket.value.id, { ...noteForm })
    uni.showToast({ title: '纪要已保存', icon: 'success' })
    noteVisible.value = false
    await load()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '保存失败', icon: 'none' })
  }
  finally {
    acting.value = false
  }
}

async function doComplete() {
  if (!ticket.value)
    return
  if (!ticket.value.service_note && !noteForm.service_note) {
    openNote()
    uni.showToast({ title: '请先填写服务纪要', icon: 'none' })
    return
  }
  uni.showModal({
    title: '完成上门',
    content: '确认完成本次上门并结案？',
    success: async (res) => {
      if (!res.confirm)
        return
      acting.value = true
      try {
        await completeCrmTicketVisit(ticket.value!.id, {
          service_note: ticket.value!.service_note || noteForm.service_note,
          fault_phenomenon: ticket.value!.fault_phenomenon || noteForm.fault_phenomenon,
          treatment_measures: ticket.value!.treatment_measures || noteForm.treatment_measures,
          parts_replaced: ticket.value!.parts_replaced || noteForm.parts_replaced,
          close_directly: true,
        })
        uni.showToast({ title: '已完成', icon: 'success' })
        await load()
      }
      catch (e: any) {
        uni.showToast({ title: e?.message || '操作失败', icon: 'none' })
      }
      finally {
        acting.value = false
      }
    },
  })
}

function openException() {
  exceptionForm.exception_code = 'customer_absent'
  exceptionForm.exception_note = ''
  exceptionForm.reschedule_at = ''
  exceptionVisible.value = true
}

async function submitException() {
  if (!ticket.value)
    return
  if (!exceptionForm.exception_code) {
    uni.showToast({ title: '请选择异常类型', icon: 'none' })
    return
  }
  acting.value = true
  try {
    let reschedule: string | undefined
    if (exceptionForm.exception_code === 'reschedule' && exceptionForm.reschedule_at) {
      const raw = exceptionForm.reschedule_at
      if (typeof raw === 'number') {
        reschedule = new Date(raw).toISOString()
      }
      else {
        reschedule = raw.includes('T') ? raw : `${raw}T09:00:00`
      }
    }
    await reportCrmTicketException(ticket.value.id, {
      exception_code: exceptionForm.exception_code,
      exception_note: exceptionForm.exception_note.trim() || undefined,
      reschedule_at: reschedule,
    })
    uni.showToast({ title: '异常已登记', icon: 'success' })
    exceptionVisible.value = false
    await load()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '登记失败', icon: 'none' })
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
    <view v-if="loading && !ticket" class="state-box">
      <wd-loading />
    </view>
    <template v-else-if="ticket">
      <wd-cell-group border>
        <wd-cell title="单号" :value="ticket.ticket_no" />
        <wd-cell title="主题" :value="ticket.subject" />
        <wd-cell title="状态" :value="statusLabel[ticket.status] || ticket.status" />
        <wd-cell title="客户" :value="ticket.client_name || '-'" />
        <wd-cell title="联系人" :value="[ticket.contact_name, ticket.contact_phone].filter(Boolean).join(' / ') || '-'" />
        <wd-cell title="预约" :value="formatTime(ticket.appointment_at)" />
        <wd-cell title="地址" :value="ticket.address || '-'" />
        <wd-cell title="工程师" :value="ticket.assignee_name || '-'" />
        <wd-cell title="接单时间" :value="formatTime(ticket.accepted_at)" />
        <wd-cell title="签到" :value="formatTime(ticket.checkin_at)" />
        <wd-cell title="签到地址" :value="ticket.checkin_address || '-'" />
        <wd-cell title="描述" :value="ticket.description || '-'" />
        <wd-cell title="服务纪要" :value="ticket.service_note || '-'" />
        <wd-cell
          v-if="ticket.exception_code"
          title="异常"
          :value="[exceptionLabel[ticket.exception_code] || ticket.exception_code, ticket.exception_note].filter(Boolean).join(' · ')"
        />
      </wd-cell-group>

      <view class="actions">
        <wd-button
          v-if="canAccept"
          block
          type="primary"
          :loading="acting"
          @click="doAccept"
        >
          接单
        </wd-button>
        <wd-button
          v-if="canCheckin"
          block
          plain
          type="warning"
          class="mt"
          :loading="acting"
          @click="openCheckin"
        >
          上门签到
        </wd-button>
        <wd-button
          block
          plain
          class="mt"
          @click="openNote"
        >
          服务纪要
        </wd-button>
        <wd-button
          v-if="canComplete"
          block
          type="success"
          class="mt"
          :loading="acting"
          @click="doComplete"
        >
          完成上门
        </wd-button>
        <wd-button
          v-if="canException"
          block
          plain
          type="error"
          class="mt"
          @click="openException"
        >
          异常回写
        </wd-button>
      </view>
    </template>
    <view v-else class="state-box">
      <wd-empty tip="工单不存在或无权访问" />
    </view>

    <wd-popup v-model="checkinVisible" position="bottom" closable safe-area-inset-bottom>
      <view class="sheet">
        <view class="sheet-title">上门签到</view>
        <wd-notice-bar
          :text="checkinForm.located ? '已获取定位' : checkinForm.denied ? '未定位，请手填地址' : '获取定位中…'"
        />
        <wd-textarea
          v-model="checkinForm.address"
          label="地址"
          label-width="80px"
          placeholder="门牌地址"
        />
        <wd-button block plain class="mt" @click="requestLocation">
          重新定位
        </wd-button>
        <wd-button block type="primary" class="mt" :loading="acting" @click="submitCheckin">
          确认签到
        </wd-button>
      </view>
    </wd-popup>

    <wd-popup v-model="noteVisible" position="bottom" closable safe-area-inset-bottom>
      <view class="sheet">
        <view class="sheet-title">服务纪要</view>
        <wd-textarea v-model="noteForm.service_note" label="纪要" label-width="90px" placeholder="必填后才能结案" />
        <wd-textarea v-model="noteForm.fault_phenomenon" label="故障现象" label-width="90px" />
        <wd-textarea v-model="noteForm.treatment_measures" label="处理措施" label-width="90px" />
        <wd-textarea v-model="noteForm.parts_replaced" label="更换备件" label-width="90px" />
        <wd-button block type="primary" class="mt" :loading="acting" @click="submitNote">
          保存
        </wd-button>
      </view>
    </wd-popup>

    <wd-popup v-model="exceptionVisible" position="bottom" closable safe-area-inset-bottom>
      <view class="sheet">
        <view class="sheet-title">异常回写</view>
        <wd-cell title="类型" title-width="80px" center>
          <wd-radio-group v-model="exceptionForm.exception_code" shape="button">
            <wd-radio
              v-for="opt in exceptionOptions"
              :key="opt.value"
              :value="opt.value"
            >
              {{ opt.label }}
            </wd-radio>
          </wd-radio-group>
        </wd-cell>
        <wd-datetime-picker
          v-if="exceptionForm.exception_code === 'reschedule'"
          v-model="exceptionForm.reschedule_at"
          type="datetime"
          label="改约时间"
          label-width="90px"
        />
        <wd-textarea
          v-model="exceptionForm.exception_note"
          label="说明"
          label-width="80px"
          placeholder="选填"
          :maxlength="256"
        />
        <wd-button block type="error" class="mt" :loading="acting" @click="submitException">
          提交异常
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

.actions {
  margin-top: 32rpx;
}

.mt {
  margin-top: 20rpx;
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
</style>

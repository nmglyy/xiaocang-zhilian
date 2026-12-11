<script setup lang="ts">
import {
  checkinCrmActivity,
  createCrmActivity,
  doneCrmActivity,
} from '@/api/crm'
import { onLoad } from '@dcloudio/uni-app'
import { computed, reactive, ref } from 'vue'

definePage({
  name: 'crm-visit-checkin',
  style: {
    navigationBarTitleText: '拜访签到',
  },
})

/** 已有拜访活动签到，或新建拜访再签到 */
const activityId = ref('')
const relatedType = ref<'lead' | 'client'>('client')
const relatedId = ref('')
const defaultTitle = ref('')

const locating = ref(false)
const submitting = ref(false)
const located = ref(false)
const locateDenied = ref(false)

const form = reactive({
  title: '',
  content: '',
  address: '',
  lat: null as number | null,
  lng: null as number | null,
})

const canSubmit = computed(() => {
  if (!form.title.trim())
    return false
  // GPS 或手填地址至少其一（拒权场景用手填）
  if (located.value)
    return true
  return !!form.address.trim()
})

const locateStatusText = computed(() => {
  if (locating.value)
    return '正在获取定位…'
  if (located.value && form.lat != null)
    return `已定位 ${form.lat.toFixed(5)}, ${form.lng?.toFixed(5)}`
  if (locateDenied.value)
    return '未获取到定位，请手填地址（将标记为未自动定位）'
  return '尚未定位'
})

function requestLocation() {
  locating.value = true
  locateDenied.value = false
  uni.getLocation({
    type: 'gcj02',
    isHighAccuracy: true,
    success: (res) => {
      form.lat = res.latitude
      form.lng = res.longitude
      located.value = true
      locateDenied.value = false
      if (!form.address)
        form.address = `定位点 ${res.latitude.toFixed(5)},${res.longitude.toFixed(5)}`
    },
    fail: (err) => {
      console.warn('getLocation fail', err)
      located.value = false
      locateDenied.value = true
      form.lat = null
      form.lng = null
      uni.showToast({ title: '定位失败，请手填地址', icon: 'none' })
    },
    complete: () => {
      locating.value = false
    },
  })
}

async function submit() {
  if (!canSubmit.value) {
    uni.showToast({ title: '请填写标题，并完成定位或手填地址', icon: 'none' })
    return
  }
  submitting.value = true
  try {
    let id = activityId.value
    if (!id) {
      if (!relatedId.value) {
        uni.showToast({ title: '缺少关联对象', icon: 'none' })
        return
      }
      const created = await createCrmActivity({
        activity_type: 'visit',
        related_type: relatedType.value,
        related_id: relatedId.value,
        title: form.title.trim(),
        content: form.content.trim() || undefined,
        status: 'open',
        channel: 'visit',
      })
      id = created.id
    }

    const addressNote = locateDenied.value && form.address.trim()
      ? `[未定位] ${form.address.trim()}`
      : form.address.trim() || undefined

    await checkinCrmActivity(id, {
      lat: form.lat ?? undefined,
      lng: form.lng ?? undefined,
      address: addressNote,
    })

    // 签到后完成本次拜访
    await doneCrmActivity(id, form.content.trim() || undefined)

    uni.showToast({ title: '签到成功', icon: 'success' })
    setTimeout(() => {
      uni.navigateBack({ fail: () => uni.switchTab({ url: '/pages/work/index' }) })
    }, 400)
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '签到失败', icon: 'none' })
  }
  finally {
    submitting.value = false
  }
}

onLoad((q) => {
  activityId.value = (q?.activity_id as string) || ''
  relatedType.value = ((q?.related_type as string) || 'client') as 'lead' | 'client'
  relatedId.value = (q?.related_id as string) || ''
  defaultTitle.value = q?.title ? decodeURIComponent(q.title as string) : ''
  form.title = defaultTitle.value || '上门拜访'
  requestLocation()
})
</script>

<template>
  <view class="page">
    <wd-notice-bar
      :text="locateStatusText"
      :prefix="located ? 'check-outline' : 'warn-bold'"
    />

    <wd-cell-group border custom-class="mt">
      <wd-input v-model="form.title" label="标题" label-width="90px" clearable />
      <wd-textarea
        v-model="form.content"
        label="纪要"
        label-width="90px"
        placeholder="拜访说明（选填）"
        :maxlength="500"
        show-word-limit
      />
      <wd-textarea
        v-model="form.address"
        label="地址"
        label-width="90px"
        :placeholder="locateDenied ? '定位失败，请手填地址（必填）' : '可补充门牌地址'"
        :maxlength="256"
        show-word-limit
      />
      <wd-cell title="坐标" :value="located && form.lat != null ? `${form.lat.toFixed(5)}, ${form.lng?.toFixed(5)}` : '无'" />
    </wd-cell-group>

    <view class="actions">
      <wd-button block plain :loading="locating" @click="requestLocation">
        重新定位
      </wd-button>
      <wd-button
        block
        type="primary"
        class="mt"
        :loading="submitting"
        :disabled="!canSubmit"
        @click="submit"
      >
        确认签到
      </wd-button>
    </view>

    <view class="hint">
      优先使用 GPS；若拒绝授权或定位失败，请手填地址，系统会标记「未定位」。
    </view>
  </view>
</template>

<style lang="scss" scoped>
.page {
  padding: 24rpx;
}

.actions {
  margin-top: 40rpx;
}

.mt {
  margin-top: 20rpx;
}

.hint {
  margin-top: 24rpx;
  font-size: 24rpx;
  color: #999;
  line-height: 1.5;
}
</style>

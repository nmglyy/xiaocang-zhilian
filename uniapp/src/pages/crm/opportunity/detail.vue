<script setup lang="ts">
import type { CrmOpportunity, CrmStage } from '@/api/crm'
import {
  getCrmLostReasons,
  getCrmOpportunityDetail,
  getCrmStageList,
  loseCrmOpportunity,
  moveCrmOpportunity,
  winCrmOpportunity,
} from '@/api/crm'
import { onLoad } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'

definePage({
  name: 'crm-opportunity-detail',
  style: {
    navigationBarTitleText: '商机详情',
  },
})

const id = ref('')
const loading = ref(false)
const acting = ref(false)
const opp = ref<CrmOpportunity | null>(null)
const stages = ref<CrmStage[]>([])
const moveVisible = ref(false)
const loseVisible = ref(false)
const loseReason = ref('')
const lostReasons = ref<Array<{ id: string; code: string; name: string }>>([])

const statusLabel: Record<string, string> = {
  open: '进行中',
  won: '赢单',
  lost: '输单',
}

const canAct = computed(() => opp.value?.status === 'open')
const openStages = computed(() =>
  stages.value.filter(s => s.is_active && !s.is_won && !s.is_lost),
)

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
  if (!id.value)
    return
  loading.value = true
  try {
    const [detail, stageList] = await Promise.all([
      getCrmOpportunityDetail(id.value),
      getCrmStageList().catch(() => [] as CrmStage[]),
    ])
    opp.value = detail
    stages.value = Array.isArray(stageList) ? stageList : []
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  finally {
    loading.value = false
  }
}

function openMove() {
  moveVisible.value = true
}

async function doMove(stage: CrmStage) {
  if (!opp.value)
    return
  acting.value = true
  try {
    await moveCrmOpportunity(opp.value.id, stage.id)
    uni.showToast({ title: `已推进到「${stage.name}」`, icon: 'success' })
    moveVisible.value = false
    await load()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '推进失败', icon: 'none' })
  }
  finally {
    acting.value = false
  }
}

async function doWin() {
  if (!opp.value)
    return
  uni.showModal({
    title: '确认赢单',
    content: '确认将该商机标记为赢单？',
    success: async (res) => {
      if (!res.confirm)
        return
      acting.value = true
      try {
        await winCrmOpportunity(opp.value!.id)
        uni.showToast({ title: '已赢单', icon: 'success' })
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

async function openLose() {
  loseReason.value = ''
  try {
    const list = await getCrmLostReasons()
    lostReasons.value = Array.isArray(list) ? list : []
  }
  catch {
    lostReasons.value = []
  }
  loseVisible.value = true
}

async function doLose(code?: string, name?: string) {
  if (!opp.value)
    return
  const reason = name || loseReason.value.trim()
  if (!reason && !code) {
    uni.showToast({ title: '请选择或填写输单原因', icon: 'none' })
    return
  }
  acting.value = true
  try {
    await loseCrmOpportunity(opp.value.id, {
      lost_reason: reason || undefined,
      lost_reason_code: code || undefined,
    })
    uni.showToast({ title: '已输单', icon: 'success' })
    loseVisible.value = false
    await load()
  }
  catch (e: any) {
    uni.showToast({ title: e?.message || '操作失败', icon: 'none' })
  }
  finally {
    acting.value = false
  }
}

function goClient() {
  if (opp.value?.client_id) {
    uni.navigateTo({ url: `/pages/crm/account/360?client_id=${opp.value.client_id}` })
  }
}

onLoad((q) => {
  id.value = (q?.id as string) || ''
  load()
})
</script>

<template>
  <view class="page">
    <view v-if="loading && !opp" class="state-box">
      <wd-loading />
    </view>
    <template v-else-if="opp">
      <wd-cell-group border>
        <wd-cell title="商机" :value="opp.name" />
        <wd-cell title="客户" :value="opp.client_name || '-'" is-link @click="goClient" />
        <wd-cell title="阶段" :value="opp.stage_name || '-'" />
        <wd-cell title="状态" :value="statusLabel[opp.status] || opp.status" />
        <wd-cell title="金额" :value="money(opp.amount)" />
        <wd-cell title="赢率" :value="opp.win_rate != null ? `${opp.win_rate}%` : '-'" />
        <wd-cell title="负责人" :value="opp.owner_name || '-'" />
        <wd-cell title="预计成交" :value="formatTime(opp.expected_close_date)" />
        <wd-cell title="下次跟进" :value="formatTime(opp.next_follow_at)" />
        <wd-cell title="备注" :value="opp.remark || '-'" />
        <wd-cell
          v-if="opp.status === 'lost'"
          title="输单原因"
          :value="opp.lost_reason || '-'"
        />
      </wd-cell-group>

      <view v-if="canAct" class="actions">
        <wd-button block type="primary" :loading="acting" @click="openMove">
          推进阶段
        </wd-button>
        <wd-button block plain type="success" class="mt" :loading="acting" @click="doWin">
          赢单
        </wd-button>
        <wd-button block plain type="error" class="mt" :loading="acting" @click="openLose">
          输单
        </wd-button>
      </view>
      <view v-else class="tip">
        商机已关闭，不可再推进
      </view>
    </template>
    <view v-else class="state-box">
      <wd-empty tip="商机不存在或无权访问" />
    </view>

    <wd-action-sheet v-model="moveVisible" title="选择阶段">
      <view class="sheet-list">
        <wd-cell
          v-for="s in openStages"
          :key="s.id"
          :title="s.name"
          :label="`赢率 ${s.win_rate}%`"
          is-link
          @click="doMove(s)"
        />
        <view v-if="!openStages.length" class="empty">
          暂无可用阶段
        </view>
      </view>
    </wd-action-sheet>

    <wd-popup v-model="loseVisible" position="bottom" closable safe-area-inset-bottom>
      <view class="sheet">
        <view class="sheet-title">输单原因</view>
        <wd-cell
          v-for="r in lostReasons"
          :key="r.id"
          :title="r.name"
          is-link
          @click="doLose(r.code, r.name)"
        />
        <wd-textarea
          v-model="loseReason"
          label="其他"
          label-width="80px"
          placeholder="或手填原因"
          :maxlength="200"
        />
        <wd-button block type="error" class="mt" :loading="acting" @click="doLose()">
          确认输单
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

.tip {
  margin-top: 32rpx;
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

.sheet-list {
  max-height: 60vh;
  overflow-y: auto;
  padding-bottom: 24rpx;
}

.empty {
  padding: 40rpx;
  text-align: center;
  color: #999;
}
</style>

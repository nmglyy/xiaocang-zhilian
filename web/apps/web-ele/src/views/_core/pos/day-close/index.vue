<script lang="ts" setup>
import type { DayClosePreview, DayCloseRecord } from '#/api/pos';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElDatePicker,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElStatistic,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  closeDayCloseApi,
  getDayClosePreviewApi,
  getDayCloseRecordsApi,
  openDayCloseApi,
} from '#/api/pos';

defineOptions({ name: 'PosDayClose' });

const loading = ref(false);
const bizDate = ref<Date>(new Date());
const openingCash = ref(0);
const closingCash = ref(0);
const preview = ref<DayClosePreview | null>(null);
const records = ref<DayCloseRecord[]>([]);

function formatDate(d: Date) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function money(v: any) {
  return Number(v || 0).toFixed(2);
}

async function loadPreview() {
  loading.value = true;
  try {
    preview.value = await getDayClosePreviewApi({
      biz_date: formatDate(bizDate.value),
    });
    if (preview.value && !preview.value.shift_id) {
      // keep openingCash editable
    } else if (preview.value) {
      openingCash.value = Number(preview.value.opening_cash || 0);
      closingCash.value = Number(preview.value.expected_cash || 0);
    }
  } catch (error) {
    console.error(error);
    ElMessage.error('加载日结预览失败');
  } finally {
    loading.value = false;
  }
}

async function loadRecords() {
  try {
    records.value = await getDayCloseRecordsApi(30);
  } catch (error) {
    console.error(error);
  }
}

async function handleOpen() {
  try {
    await openDayCloseApi({
      opening_cash: Number(openingCash.value || 0),
    });
    ElMessage.success('开班成功');
    await Promise.all([loadPreview(), loadRecords()]);
  } catch (error) {
    console.error(error);
  }
}

async function handleClose() {
  try {
    await ElMessageBox.confirm(
      `确认日结？账面应有现金 ${money(preview.value?.expected_cash)}，实点 ${money(closingCash.value)}`,
      '日结确认',
      { type: 'warning' },
    );
    const result: any = await closeDayCloseApi({
      closing_cash: Number(closingCash.value || 0),
      biz_date: formatDate(bizDate.value),
    });
    const diff = Number(result?.cash_diff || 0);
    ElMessage.success(
      diff === 0
        ? '日结完成，现金账实相符'
        : `日结完成，长短款 ${diff > 0 ? '+' : ''}${money(diff)}`,
    );
    await Promise.all([loadPreview(), loadRecords()]);
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

onMounted(async () => {
  await Promise.all([loadPreview(), loadRecords()]);
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <ElDatePicker v-model="bizDate" type="date" placeholder="业务日期" />
        <ElButton type="primary" @click="loadPreview">
          <Refresh class="mr-1 size-4" />
          刷新预览
        </ElButton>
        <ElTag v-if="preview?.shift_id" type="success">班次进行中</ElTag>
        <ElTag v-else type="info">未开班</ElTag>
      </div>

      <div class="grid grid-cols-2 gap-3 md:grid-cols-4">
        <ElCard shadow="never">
          <ElStatistic title="订单数" :value="preview?.total_orders || 0" />
        </ElCard>
        <ElCard shadow="never">
          <ElStatistic
            title="营业额"
            :value="Number(preview?.total_revenue || 0)"
            :precision="2"
          />
        </ElCard>
        <ElCard shadow="never">
          <ElStatistic
            title="现金收入"
            :value="Number(preview?.cash_revenue || 0)"
            :precision="2"
          />
        </ElCard>
        <ElCard shadow="never">
          <ElStatistic
            title="非现金收入"
            :value="Number(preview?.non_cash_revenue || 0)"
            :precision="2"
          />
        </ElCard>
      </div>

      <ElCard shadow="never" v-loading="loading">
        <div class="grid grid-cols-1 gap-3 md:grid-cols-3">
          <div>
            <div class="mb-1 text-sm text-gray-500">开班备用金</div>
            <ElInputNumber v-model="openingCash" :min="0" :precision="2" class="w-full" />
          </div>
          <div>
            <div class="mb-1 text-sm text-gray-500">应有现金</div>
            <div class="text-xl font-semibold">{{ money(preview?.expected_cash) }}</div>
          </div>
          <div>
            <div class="mb-1 text-sm text-gray-500">实点现金</div>
            <ElInputNumber v-model="closingCash" :min="0" :precision="2" class="w-full" />
          </div>
        </div>
        <div class="mt-4 flex gap-2">
          <ElButton :disabled="!!preview?.shift_id" type="primary" @click="handleOpen">
            开班
          </ElButton>
          <ElButton
            :disabled="!preview?.shift_id"
            type="danger"
            @click="handleClose"
          >
            日结关班
          </ElButton>
        </div>
        <div class="mt-3 text-sm text-gray-500">
          退款 {{ preview?.refund_count || 0 }} 笔，金额
          {{ money(preview?.refund_amount) }}
        </div>
      </ElCard>

      <ElCard shadow="never" header="支付方式汇总">
        <ElTable :data="preview?.by_method || []" border size="small">
          <ElTableColumn prop="payment_method" label="方式" />
          <ElTableColumn label="笔数" width="100" align="right">
            <template #default="{ row }">{{ row.count }}</template>
          </ElTableColumn>
          <ElTableColumn label="金额" width="140" align="right">
            <template #default="{ row }">{{ money(row.amount) }}</template>
          </ElTableColumn>
        </ElTable>
      </ElCard>

      <ElCard shadow="never" header="近期日结记录">
        <ElTable :data="records" border stripe>
          <ElTableColumn prop="cashier_name" label="收银员" width="120" />
          <ElTableColumn prop="start_time" label="开班" min-width="160" />
          <ElTableColumn prop="end_time" label="关班" min-width="160" />
          <ElTableColumn label="应有/实点" width="160" align="right">
            <template #default="{ row }">
              {{ money(row.expected_cash) }} / {{ money(row.closing_cash) }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="长短款" width="110" align="right">
            <template #default="{ row }">
              <span v-if="row.cash_diff == null">-</span>
              <ElTag
                v-else
                :type="row.cash_diff === 0 ? 'success' : 'danger'"
                size="small"
              >
                {{ money(row.cash_diff) }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn label="状态" width="90" align="center">
            <template #default="{ row }">
              <ElTag :type="row.status === 'closed' ? 'info' : 'success'" size="small">
                {{ row.status === 'closed' ? '已结' : '进行中' }}
              </ElTag>
            </template>
          </ElTableColumn>
        </ElTable>
      </ElCard>
    </div>
  </Page>
</template>

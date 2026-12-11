<script lang="ts" setup>
import type { FinanceStatistics } from '#/api/core/report';

import { ref, computed, onMounted } from 'vue';

import { Page } from '@vben/common-ui';

import { ElCard, ElStatistic, ElDatePicker, ElTabs, ElTabPane, ElButton } from 'element-plus';
import { Refresh } from '@vben/icons';

import {
  getFinanceStatisticsApi,
} from '#/api/core/report';

import ReceiptRecords from './modules/receipt-records.vue';
import PaymentRecords from './modules/payment-records.vue';

defineOptions({ name: 'FinanceStatistics' });

const statistics = ref<FinanceStatistics>({
  sales_amount: 0,
  purchase_amount: 0,
  received_amount: 0,
  paid_amount: 0,
});

const dateRange = ref<[Date, Date]>([
  new Date(Date.now() - 30 * 24 * 60 * 60 * 1000),
  new Date(),
]);
const activeTab = ref('receipt');

const receiptRef = ref<InstanceType<typeof ReceiptRecords>>();
const paymentRef = ref<InstanceType<typeof PaymentRecords>>();

const startDate = computed(() => {
  return dateRange.value[0] ? formatDate(dateRange.value[0]) : '';
});

const endDate = computed(() => {
  return dateRange.value[1] ? formatDate(dateRange.value[1]) : '';
});

function formatDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

async function loadStatistics() {
  try {
    const res = await getFinanceStatisticsApi({
      start_date: startDate.value,
      end_date: endDate.value,
    });
    statistics.value = res;
  } catch (error) {
    console.error('获取财务统计失败', error);
  }
}

function handleQuery() {
  loadStatistics();
  if (activeTab.value === 'receipt') {
    receiptRef.value?.reload();
  } else {
    paymentRef.value?.reload();
  }
}

function setQuickDate(days: number) {
  const end = new Date();
  const start = new Date(Date.now() - days * 24 * 60 * 60 * 1000);
  dateRange.value = [start, end];
  handleQuery();
}

onMounted(() => {
  loadStatistics();
});
</script>

<template>
  <Page auto-content-height>
    <div class="p-4">
      <!-- 筛选条件 -->
      <ElCard class="mb-4">
        <div class="flex items-center gap-4 flex-wrap">
          <div class="flex items-center gap-2">
            <span class="text-sm text-gray-600">日期范围：</span>
            <ElDatePicker
              v-model="dateRange"
              type="daterange"
              range-separator="至"
              start-placeholder="开始日期"
              end-placeholder="结束日期"
              value-format="YYYY-MM-DD"
              @change="handleQuery"
            />
          </div>
          <div class="flex items-center gap-2">
            <ElButton size="small" @click="setQuickDate(0)">今日</ElButton>
            <ElButton size="small" @click="setQuickDate(7)">近7天</ElButton>
            <ElButton size="small" @click="setQuickDate(30)">近30天</ElButton>
          </div>
          <ElButton type="primary" :icon="Refresh" @click="handleQuery">查询</ElButton>
        </div>
      </ElCard>

      <!-- 统计概览 -->
      <div class="grid grid-cols-4 gap-4 mb-4">
        <ElCard>
          <ElStatistic title="销售总金额" :value="statistics.sales_amount" :precision="2" />
        </ElCard>
        <ElCard>
          <ElStatistic title="采购总金额" :value="statistics.purchase_amount" :precision="2" />
        </ElCard>
        <ElCard>
          <ElStatistic title="现收金额" :value="statistics.received_amount" :precision="2" />
        </ElCard>
        <ElCard>
          <ElStatistic title="现付金额" :value="statistics.paid_amount" :precision="2" />
        </ElCard>
      </div>

      <!-- 收支明细 -->
      <ElCard>
        <ElTabs v-model="activeTab">
          <ElTabPane label="收款明细" name="receipt">
            <ReceiptRecords
              v-if="activeTab === 'receipt'"
              ref="receiptRef"
              :start-date="startDate"
              :end-date="endDate"
            />
          </ElTabPane>
          <ElTabPane label="付款明细" name="payment">
            <PaymentRecords
              v-if="activeTab === 'payment'"
              ref="paymentRef"
              :start-date="startDate"
              :end-date="endDate"
            />
          </ElTabPane>
        </ElTabs>
      </ElCard>
    </div>
  </Page>
</template>

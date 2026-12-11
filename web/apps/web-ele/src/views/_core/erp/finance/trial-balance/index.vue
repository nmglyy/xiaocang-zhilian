<script lang="ts" setup>
import type { TrialBalanceResult } from '#/api/core/erp-ledger';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElDatePicker,
  ElMessage,
  ElStatistic,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getTrialBalanceApi } from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpTrialBalance' });

const loading = ref(false);
const asOfDate = ref<Date>(new Date());
const result = ref<TrialBalanceResult>({
  as_of_date: '',
  rows: [],
  total_debit: 0,
  total_credit: 0,
  balanced: true,
});

function formatDate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function money(v: number | string | undefined) {
  return Number(v || 0).toFixed(2);
}

async function loadData() {
  loading.value = true;
  try {
    result.value = await getTrialBalanceApi(formatDate(asOfDate.value));
  } catch (error) {
    console.error(error);
    ElMessage.error('加载试算平衡失败');
  } finally {
    loading.value = false;
  }
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <ElDatePicker v-model="asOfDate" type="date" placeholder="截止日期" />
        <ElButton type="primary" @click="loadData">
          <Refresh class="mr-1 size-4" />
          查询
        </ElButton>
        <ElTag :type="result.balanced ? 'success' : 'danger'" size="large">
          {{ result.balanced ? '借贷平衡' : '借贷不平衡' }}
        </ElTag>
      </div>

      <div class="grid grid-cols-1 gap-3 md:grid-cols-3">
        <ElCard shadow="never">
          <ElStatistic title="借方合计" :value="Number(result.total_debit || 0)" :precision="2" />
        </ElCard>
        <ElCard shadow="never">
          <ElStatistic title="贷方合计" :value="Number(result.total_credit || 0)" :precision="2" />
        </ElCard>
        <ElCard shadow="never">
          <ElStatistic
            title="差额（借-贷）"
            :value="Number(result.total_debit || 0) - Number(result.total_credit || 0)"
            :precision="2"
          />
        </ElCard>
      </div>

      <ElTable v-loading="loading" :data="result.rows" border stripe>
        <ElTableColumn prop="subject_code" label="科目编码" width="120" />
        <ElTableColumn prop="subject_name" label="科目名称" min-width="160" />
        <ElTableColumn prop="subject_type" label="类型" width="100" />
        <ElTableColumn label="借方发生额" width="140" align="right">
          <template #default="{ row }">{{ money(row.debit_amount) }}</template>
        </ElTableColumn>
        <ElTableColumn label="贷方发生额" width="140" align="right">
          <template #default="{ row }">{{ money(row.credit_amount) }}</template>
        </ElTableColumn>
        <ElTableColumn label="余额(借-贷)" width="140" align="right">
          <template #default="{ row }">{{ money(row.balance) }}</template>
        </ElTableColumn>
      </ElTable>
    </div>
  </Page>
</template>

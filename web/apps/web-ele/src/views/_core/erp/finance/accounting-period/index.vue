<script lang="ts" setup>
import type { AccountingPeriod } from '#/api/core/erp-ledger';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElButton,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  checkPeriodCloseApi,
  closeAccountingPeriodApi,
  getAccountingPeriodsApi,
  plClosePeriodApi,
  reopenAccountingPeriodApi,
} from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpAccountingPeriod' });

const loading = ref(false);
const year = ref(new Date().getFullYear());
const rows = ref<AccountingPeriod[]>([]);

function money(v: number | string | undefined) {
  return Number(v || 0).toFixed(2);
}

async function loadData() {
  loading.value = true;
  try {
    rows.value = await getAccountingPeriodsApi(year.value);
  } catch (error) {
    console.error(error);
    ElMessage.error('加载会计期间失败');
  } finally {
    loading.value = false;
  }
}

async function plClose(row: AccountingPeriod) {
  try {
    await ElMessageBox.confirm(
      `确认结转 ${row.period_key || `${row.year}-${row.month}`} 损益？` +
        (row.month === 12 ? '（12 月将同时结转本年利润至未分配利润）' : ''),
      '损益结转',
      { type: 'warning' },
    );
    await plClosePeriodApi({ year: row.year, month: row.month });
    ElMessage.success('损益结转完成');
    await loadData();
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

async function closePeriod(row: AccountingPeriod) {
  try {
    const check = await checkPeriodCloseApi(row.year, row.month);
    const detail = (check.checks || [])
      .map((c) => `${c.level === 'error' ? '✗' : '✓'} ${c.message}`)
      .join('\n');
    if (check.blocking) {
      await ElMessageBox.alert(`结账检查未通过：\n${detail}`, '结账检查', {
        type: 'error',
      });
      return;
    }
    await ElMessageBox.confirm(
      `结账检查通过：\n${detail}\n\n确认结账 ${row.period_key || `${row.year}-${row.month}`}？`,
      '结账确认',
      { type: 'warning' },
    );
    await closeAccountingPeriodApi({ year: row.year, month: row.month });
    ElMessage.success('已结账');
    await loadData();
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

async function reopenPeriod(row: AccountingPeriod) {
  try {
    await ElMessageBox.confirm(
      `确认反结账 ${row.period_key || `${row.year}-${row.month}`}？`,
      '反结账确认',
      { type: 'warning' },
    );
    await reopenAccountingPeriodApi({ year: row.year, month: row.month });
    ElMessage.success('已反结账');
    await loadData();
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <span class="text-sm text-gray-600">会计年度</span>
        <ElInputNumber v-model="year" :min="2000" :max="2100" controls-position="right" />
        <ElButton type="primary" @click="loadData">
          <Refresh class="mr-1 size-4" />
          查询
        </ElButton>
      </div>

      <ElTable v-loading="loading" :data="rows" border stripe>
        <ElTableColumn label="期间" width="120">
          <template #default="{ row }">
            {{ row.period_key || `${row.year}-${String(row.month).padStart(2, '0')}` }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="110" align="center">
          <template #default="{ row }">
            <ElTag :type="row.status === 'closed' ? 'danger' : 'success'" size="small">
              {{ row.status_display || (row.status === 'closed' ? '已结账' : '未结账') }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="损益结转" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="row.pl_closed ? 'success' : 'info'" size="small">
              {{ row.pl_closed ? '已结转' : '未结转' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="凭证数" width="100" align="right">
          <template #default="{ row }">{{ row.voucher_count || 0 }}</template>
        </ElTableColumn>
        <ElTableColumn label="本月借方" width="130" align="right">
          <template #default="{ row }">{{ money(row.month_debit) }}</template>
        </ElTableColumn>
        <ElTableColumn label="本月贷方" width="130" align="right">
          <template #default="{ row }">{{ money(row.month_credit) }}</template>
        </ElTableColumn>
        <ElTableColumn prop="closed_by" label="结账人" width="120" />
        <ElTableColumn prop="closed_at" label="结账时间" min-width="170" />
        <ElTableColumn label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <ElButton
              v-if="row.status !== 'closed' && !row.pl_closed"
              link
              type="warning"
              @click="plClose(row)"
            >
              结转损益
            </ElButton>
            <ElButton
              v-if="row.status !== 'closed'"
              link
              type="primary"
              @click="closePeriod(row)"
            >
              结账
            </ElButton>
            <ElButton
              v-else
              link
              type="warning"
              @click="reopenPeriod(row)"
            >
              反结账
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </div>
  </Page>
</template>

<script lang="ts" setup>
import type { PaymentRecord } from '#/api/core/report';

import { ref } from 'vue';

import { ElButton, ElMessage, ElPagination, ElTable, ElTableColumn } from 'element-plus';

import { getPaymentRecordsApi } from '#/api/core/report';
import { exportRowsToCsv } from '#/utils/export-csv';

interface Props {
  startDate?: string;
  endDate?: string;
}

const props = defineProps<Props>();

const loading = ref(false);
const exporting = ref(false);
const rows = ref<PaymentRecord[]>([]);
const currentPage = ref(1);
const pageSize = ref(20);
const total = ref(0);

async function loadData() {
  loading.value = true;
  try {
    const res = await getPaymentRecordsApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      start_date: props.startDate,
      end_date: props.endDate,
    });
    rows.value = res?.items ?? [];
    total.value = res?.total ?? 0;
  } finally {
    loading.value = false;
  }
}

function formatDateTimeSuffix() {
  const now = new Date();
  const yyyy = now.getFullYear();
  const mm = String(now.getMonth() + 1).padStart(2, '0');
  const dd = String(now.getDate()).padStart(2, '0');
  const hh = String(now.getHours()).padStart(2, '0');
  const mi = String(now.getMinutes()).padStart(2, '0');
  const ss = String(now.getSeconds()).padStart(2, '0');
  return `${yyyy}${mm}${dd}_${hh}${mi}${ss}`;
}

async function fetchAllRowsForExport() {
  const exportPageSize = 500;
  const first = await getPaymentRecordsApi({
    page: 1,
    pageSize: exportPageSize,
    start_date: props.startDate,
    end_date: props.endDate,
  });
  const allRows = [...(first?.items ?? [])];
  const totalCount = Number(first?.total || 0);
  const totalPages = Math.ceil(totalCount / exportPageSize);
  for (let page = 2; page <= totalPages; page += 1) {
    const res = await getPaymentRecordsApi({
      page,
      pageSize: exportPageSize,
      start_date: props.startDate,
      end_date: props.endDate,
    });
    allRows.push(...(res?.items ?? []));
  }
  return allRows;
}

async function handleExport() {
  exporting.value = true;
  try {
    const exportRows = await fetchAllRowsForExport();
    if (!exportRows.length) {
      ElMessage.warning('当前条件下没有可导出的付款数据');
      return;
    }
    exportRowsToCsv<PaymentRecord>(
      `财务付款明细_${formatDateTimeSuffix()}`,
      [
        { title: '付款编号', value: (row) => row.number },
        { title: '供应商', value: (row) => row.supplier_name || '' },
        { title: '经手人', value: (row) => row.handler_name || '' },
        { title: '付款日期', value: (row) => row.payment_date },
        { title: '付款金额', value: (row) => row.amount },
        { title: '备注', value: (row) => row.remark || '' },
      ],
      exportRows,
    );
    ElMessage.success(`导出成功，共 ${exportRows.length} 条`);
  } catch (error) {
    console.error('导出付款明细失败', error);
    ElMessage.error('导出失败，请稍后重试');
  } finally {
    exporting.value = false;
  }
}

function reload() {
  currentPage.value = 1;
  void loadData();
}

function handlePageChange(page: number) {
  currentPage.value = page;
  void loadData();
}

function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  void loadData();
}

void loadData();

defineExpose({ reload });
</script>

<template>
  <div>
    <div class="mb-3 flex justify-end">
      <ElButton :loading="exporting" @click="handleExport">导出CSV</ElButton>
    </div>
    <ElTable
      v-loading="loading"
      :data="rows"
      border
      stripe
      style="width: 100%"
      max-height="460"
    >
      <ElTableColumn prop="number" label="付款编号" min-width="140" />
      <ElTableColumn prop="supplier_name" label="供应商" min-width="150" />
      <ElTableColumn prop="handler_name" label="经手人" min-width="100" />
      <ElTableColumn prop="payment_date" label="付款日期" min-width="120" />
      <ElTableColumn prop="amount" label="付款金额" min-width="120" align="right" />
      <ElTableColumn prop="remark" label="备注" min-width="150" />
    </ElTable>

    <div class="mt-4 flex justify-end">
      <ElPagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next, jumper"
        background
        @current-change="handlePageChange"
        @size-change="handleSizeChange"
      />
    </div>
  </div>
</template>

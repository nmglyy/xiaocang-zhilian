<script lang="ts" setup>
import type { ReceiptRecord } from '#/api/core/report';

import { ref } from 'vue';

import { ElButton, ElMessage, ElPagination, ElTable, ElTableColumn } from 'element-plus';

import { getReceiptRecordsApi } from '#/api/core/report';
import { exportRowsToCsv } from '#/utils/export-csv';

interface Props {
  startDate?: string;
  endDate?: string;
}

const props = defineProps<Props>();

const loading = ref(false);
const exporting = ref(false);
const rows = ref<ReceiptRecord[]>([]);
const currentPage = ref(1);
const pageSize = ref(20);
const total = ref(0);

async function loadData() {
  loading.value = true;
  try {
    const res = await getReceiptRecordsApi({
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
  const first = await getReceiptRecordsApi({
    page: 1,
    pageSize: exportPageSize,
    start_date: props.startDate,
    end_date: props.endDate,
  });
  const allRows = [...(first?.items ?? [])];
  const totalCount = Number(first?.total || 0);
  const totalPages = Math.ceil(totalCount / exportPageSize);
  for (let page = 2; page <= totalPages; page += 1) {
    const res = await getReceiptRecordsApi({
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
      ElMessage.warning('当前条件下没有可导出的收款数据');
      return;
    }
    exportRowsToCsv<ReceiptRecord>(
      `财务收款明细_${formatDateTimeSuffix()}`,
      [
        { title: '收款编号', value: (row) => row.number },
        { title: '客户', value: (row) => row.client_name || '' },
        { title: '经手人', value: (row) => row.handler_name || '' },
        { title: '收款日期', value: (row) => row.receipt_date },
        { title: '收款金额', value: (row) => row.amount },
        { title: '备注', value: (row) => row.remark || '' },
      ],
      exportRows,
    );
    ElMessage.success(`导出成功，共 ${exportRows.length} 条`);
  } catch (error) {
    console.error('导出收款明细失败', error);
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
      <ElTableColumn prop="number" label="收款编号" min-width="140" />
      <ElTableColumn prop="client_name" label="客户" min-width="150" />
      <ElTableColumn prop="handler_name" label="经手人" min-width="100" />
      <ElTableColumn prop="receipt_date" label="收款日期" min-width="120" />
      <ElTableColumn prop="amount" label="收款金额" min-width="120" align="right" />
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

<script lang="ts" setup>
import type { GrossMarginDetail } from '#/api/core/report';

import { ref } from 'vue';

import { ElPagination, ElTable, ElTableColumn } from 'element-plus';

import { getGrossMarginDetailsApi } from '#/api/core/report';

interface Props {
  startDate?: string;
  endDate?: string;
  categoryId?: string;
}

const props = defineProps<Props>();

const loading = ref(false);
const rows = ref<GrossMarginDetail[]>([]);
const currentPage = ref(1);
const pageSize = ref(20);
const total = ref(0);

function formatMoney(value: number | string | null | undefined) {
  const num = Number(value ?? 0);
  return Number.isFinite(num) ? num.toFixed(2) : '0.00';
}

async function loadData() {
  loading.value = true;
  try {
    const res = await getGrossMarginDetailsApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      start_date: props.startDate,
      end_date: props.endDate,
      category_id: props.categoryId || undefined,
    });
    rows.value = res?.items ?? [];
    total.value = res?.total ?? 0;
  } finally {
    loading.value = false;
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
    <ElTable
      v-loading="loading"
      :data="rows"
      border
      stripe
      style="width: 100%"
      max-height="460"
    >
      <ElTableColumn prop="order_number" label="出库单号" min-width="140" />
      <ElTableColumn prop="out_date" label="出库日期" min-width="120" />
      <ElTableColumn prop="goods_number" label="商品编号" min-width="120" />
      <ElTableColumn prop="goods_name" label="商品名称" min-width="150" />
      <ElTableColumn prop="client_name" label="客户" min-width="120" />
      <ElTableColumn prop="warehouse_name" label="仓库" min-width="100" />
      <ElTableColumn prop="quantity" label="数量" min-width="90" align="right" />
      <ElTableColumn label="售价" min-width="100" align="right">
        <template #default="{ row }">
          {{ formatMoney(row.sell_price) }}
        </template>
      </ElTableColumn>
      <ElTableColumn label="成本单价" min-width="100" align="right">
        <template #default="{ row }">
          {{ formatMoney(row.cost_price) }}
        </template>
      </ElTableColumn>
      <ElTableColumn label="销售收入" min-width="110" align="right">
        <template #default="{ row }">
          {{ formatMoney(row.sales_amount) }}
        </template>
      </ElTableColumn>
      <ElTableColumn label="销售成本" min-width="110" align="right">
        <template #default="{ row }">
          {{ formatMoney(row.cost_amount) }}
        </template>
      </ElTableColumn>
      <ElTableColumn label="毛利" min-width="110" align="right">
        <template #default="{ row }">
          {{ formatMoney(row.gross_profit) }}
        </template>
      </ElTableColumn>
      <ElTableColumn label="毛利率(%)" min-width="100" align="right">
        <template #default="{ row }">
          {{ formatMoney(row.gross_margin_rate) }}
        </template>
      </ElTableColumn>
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

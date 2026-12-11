<script lang="ts" setup>
import type { PurchaseReportGoodsSummary } from '#/api/core/report';

import { ref } from 'vue';

import { ElPagination, ElTable, ElTableColumn } from 'element-plus';

import { getPurchaseReportByGoodsApi } from '#/api/core/report';

interface Props {
  startDate?: string;
  endDate?: string;
  categoryId?: string;
}

const props = defineProps<Props>();

const loading = ref(false);
const rows = ref<PurchaseReportGoodsSummary[]>([]);
const currentPage = ref(1);
const pageSize = ref(20);
const total = ref(0);

function formatTo2(value: number | string | null | undefined) {
  const num = Number(value ?? 0);
  return Number.isFinite(num) ? num.toFixed(2) : '0.00';
}

async function loadData() {
  loading.value = true;
  try {
    const res = await getPurchaseReportByGoodsApi({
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
      <ElTableColumn prop="goods_number" label="商品编号" min-width="120" />
      <ElTableColumn prop="goods_name" label="商品名称" min-width="150" />
      <ElTableColumn prop="goods_spec" label="规格" min-width="100" />
      <ElTableColumn prop="category_name" label="分类" min-width="100" />
      <ElTableColumn prop="unit_name" label="单位" min-width="80" />
      <ElTableColumn prop="total_quantity" label="采购总数量" min-width="120" align="right" />
      <ElTableColumn prop="total_amount" label="采购总金额" min-width="120" align="right" />
      <ElTableColumn prop="min_price" label="最低单价" min-width="100" align="right" />
      <ElTableColumn prop="avg_price" label="平均单价" min-width="100" align="right">
        <template #default="{ row }">
          {{ formatTo2(row.avg_price) }}
        </template>
      </ElTableColumn>
      <ElTableColumn prop="max_price" label="最高单价" min-width="100" align="right" />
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

<script lang="ts" setup>
import type { PurchaseReportDetail } from '#/api/core/report';

import { ref } from 'vue';

import { ElPagination, ElTable, ElTableColumn } from 'element-plus';

import { getPurchaseReportDetailsApi } from '#/api/core/report';

interface Props {
  startDate?: string;
  endDate?: string;
  categoryId?: string;
}

const props = defineProps<Props>();

const loading = ref(false);
const rows = ref<PurchaseReportDetail[]>([]);
const currentPage = ref(1);
const pageSize = ref(20);
const total = ref(0);

async function loadData() {
  loading.value = true;
  try {
    const res = await getPurchaseReportDetailsApi({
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
      <ElTableColumn prop="order_number" label="订单编号" min-width="140" />
      <ElTableColumn prop="order_date" label="订单日期" min-width="120" />
      <ElTableColumn prop="goods_number" label="商品编号" min-width="120" />
      <ElTableColumn prop="goods_name" label="商品名称" min-width="150" />
      <ElTableColumn prop="goods_spec" label="规格" min-width="100" />
      <ElTableColumn prop="category_name" label="分类" min-width="100" />
      <ElTableColumn prop="unit_name" label="单位" min-width="80" />
      <ElTableColumn prop="quantity" label="数量" min-width="100" align="right" />
      <ElTableColumn prop="price" label="单价" min-width="100" align="right" />
      <ElTableColumn prop="amount" label="金额" min-width="120" align="right" />
      <ElTableColumn prop="supplier_name" label="供应商" min-width="120" />
      <ElTableColumn prop="warehouse_name" label="仓库" min-width="100" />
      <ElTableColumn prop="creator_name" label="创建人" min-width="100" />
      <ElTableColumn prop="create_time" label="创建时间" min-width="160" />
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

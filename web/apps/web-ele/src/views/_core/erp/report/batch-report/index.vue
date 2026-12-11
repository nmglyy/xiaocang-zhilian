<script lang="ts" setup>
import type { BatchReport } from '#/api/core/report';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElMessage,
  ElOption,
  ElPagination,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getAllGoodsApi, getAllWarehouseApi } from '#/api/core/erp-base';
import { getBatchReportApi } from '#/api/core/report';
import { exportRowsToCsv } from '#/utils/export-csv';

defineOptions({ name: 'BatchReport' });

const loading = ref(false);
const exporting = ref(false);
const rows = ref<BatchReport[]>([]);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);

const warehouseOptions = ref<Array<{ label: string; value: string }>>([]);
const goodsOptions = ref<Array<{ label: string; value: string }>>([]);

const filterWarehouseId = ref('');
const filterGoodsId = ref('');
const filterHasStock = ref('');
const filterStatus = ref('');

const hasStockOptions = [
  { label: '全部库存', value: '' },
  { label: '有库存', value: 'true' },
  { label: '无库存', value: 'false' },
];

const statusOptions = [
  { label: '全部状态', value: '' },
  { label: '正常', value: 'active' },
  { label: '冻结', value: 'frozen' },
  { label: '过期', value: 'expired' },
];

const statusTextMap: Record<string, string> = {
  active: '正常',
  frozen: '冻结',
  expired: '过期',
};

const statusTagMap: Record<string, 'success' | 'warning' | 'danger' | 'info'> = {
  active: 'success',
  frozen: 'warning',
  expired: 'danger',
};

async function loadOptions() {
  const [warehouses, goods] = await Promise.all([getAllWarehouseApi(), getAllGoodsApi()]);
  warehouseOptions.value = warehouses.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  goodsOptions.value = goods.map((item: any) => ({
    label: `${item.number} - ${item.name}`,
    value: item.id,
  }));
}

async function loadData() {
  loading.value = true;
  try {
    const res = await getBatchReportApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      warehouse_id: filterWarehouseId.value || undefined,
      goods_id: filterGoodsId.value || undefined,
      has_stock: filterHasStock.value === '' ? undefined : filterHasStock.value === 'true',
      status: filterStatus.value || undefined,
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
  const first = await getBatchReportApi({
    page: 1,
    pageSize: exportPageSize,
    warehouse_id: filterWarehouseId.value || undefined,
    goods_id: filterGoodsId.value || undefined,
    has_stock: filterHasStock.value === '' ? undefined : filterHasStock.value === 'true',
    status: filterStatus.value || undefined,
  });
  const allRows = [...(first?.items ?? [])];
  const total = Number(first?.total || 0);
  const totalPages = Math.ceil(total / exportPageSize);
  for (let page = 2; page <= totalPages; page += 1) {
    const res = await getBatchReportApi({
      page,
      pageSize: exportPageSize,
      warehouse_id: filterWarehouseId.value || undefined,
      goods_id: filterGoodsId.value || undefined,
      has_stock: filterHasStock.value === '' ? undefined : filterHasStock.value === 'true',
      status: filterStatus.value || undefined,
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
      ElMessage.warning('当前筛选条件下没有可导出的数据');
      return;
    }
    exportRowsToCsv<BatchReport>(
      `批次报表_${formatDateTimeSuffix()}`,
      [
        { title: '批次编号', value: (row) => row.number },
        { title: '商品编号', value: (row) => row.goods_number },
        { title: '商品名称', value: (row) => row.goods_name },
        { title: '仓库', value: (row) => row.warehouse_name },
        { title: '生产日期', value: (row) => row.production_date || '' },
        { title: '到期日期', value: (row) => row.expiry_date || '' },
        { title: '初始数量', value: (row) => row.initial_quantity },
        { title: '剩余数量', value: (row) => row.remain_quantity },
        { title: '库存状态', value: (row) => (row.has_stock ? '有库存' : '无库存') },
        { title: '状态', value: (row) => statusTextMap[row.status] || row.status || '' },
      ],
      exportRows,
    );
    ElMessage.success(`导出成功，共 ${exportRows.length} 条`);
  } catch (error) {
    console.error('导出批次报表失败', error);
    ElMessage.error('导出失败，请稍后重试');
  } finally {
    exporting.value = false;
  }
}

function handleQuery() {
  currentPage.value = 1;
  void loadData();
}

function handleReset() {
  filterWarehouseId.value = '';
  filterGoodsId.value = '';
  filterHasStock.value = '';
  filterStatus.value = '';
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

onMounted(async () => {
  await loadOptions();
  await loadData();
});
</script>

<template>
  <Page auto-content-height>
    <div class="p-4">
      <ElCard class="mb-4">
        <div class="flex flex-wrap items-center gap-3">
          <ElSelect v-model="filterWarehouseId" clearable placeholder="请选择仓库" style="width: 220px">
            <ElOption v-for="item in warehouseOptions" :key="item.value" :label="item.label" :value="item.value" />
          </ElSelect>
          <ElSelect v-model="filterGoodsId" clearable filterable placeholder="请选择商品" style="width: 260px">
            <ElOption v-for="item in goodsOptions" :key="item.value" :label="item.label" :value="item.value" />
          </ElSelect>
          <ElSelect v-model="filterHasStock" placeholder="库存状态" style="width: 140px">
            <ElOption v-for="item in hasStockOptions" :key="item.value" :label="item.label" :value="item.value" />
          </ElSelect>
          <ElSelect v-model="filterStatus" placeholder="批次状态" style="width: 140px">
            <ElOption v-for="item in statusOptions" :key="item.value" :label="item.label" :value="item.value" />
          </ElSelect>
          <ElButton type="primary" @click="handleQuery">查询</ElButton>
          <ElButton @click="handleReset">重置</ElButton>
          <ElButton :loading="exporting" @click="handleExport">导出CSV</ElButton>
        </div>
      </ElCard>

      <ElCard>
        <ElTable
          v-loading="loading"
          :data="rows"
          border
          stripe
          style="width: 100%"
          max-height="520"
        >
          <ElTableColumn prop="number" label="批次编号" min-width="140" />
          <ElTableColumn prop="goods_number" label="商品编号" min-width="120" />
          <ElTableColumn prop="goods_name" label="商品名称" min-width="150" />
          <ElTableColumn prop="warehouse_name" label="仓库" min-width="120" />
          <ElTableColumn prop="production_date" label="生产日期" min-width="120" />
          <ElTableColumn prop="expiry_date" label="到期日期" min-width="120" />
          <ElTableColumn prop="initial_quantity" label="初始数量" min-width="100" align="right" />
          <ElTableColumn prop="remain_quantity" label="剩余数量" min-width="100" align="right" />
          <ElTableColumn prop="has_stock" label="库存状态" min-width="100" align="center">
            <template #default="{ row }">
              <ElTag :type="row.has_stock ? 'success' : 'info'" size="small">
                {{ row.has_stock ? '有库存' : '无库存' }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="status" label="状态" min-width="100" align="center">
            <template #default="{ row }">
              <ElTag :type="statusTagMap[row.status] || 'info'" size="small">
                {{ statusTextMap[row.status] || row.status || '-' }}
              </ElTag>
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
      </ElCard>
    </div>
  </Page>
</template>

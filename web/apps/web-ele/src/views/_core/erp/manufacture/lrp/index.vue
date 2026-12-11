<script lang="ts" setup>
import type { MrpRun } from '#/api/core/erp-mrp';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElDialog,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  getMrpRunDetailApi,
  getMrpRunListApi,
  releaseMrpSuggestionsApi,
  runMrpApi,
} from '#/api/core/erp-mrp';
import { getAllWarehouseApi } from '#/api/core/erp-base';
import { useZqTable } from '#/components/zq-table';
import { requestClient } from '#/api/request';

defineOptions({ name: 'ErpLrp' });

type SalesOrderOpt = { id: string; number: string; label: string };

const running = ref(false);
const salesOrders = ref<SalesOrderOpt[]>([]);
const warehouses = ref<{ label: string; value: string }[]>([]);
const current = ref<MrpRun | null>(null);
const detailVisible = ref(false);
const selectedSugIds = ref<string[]>([]);
const form = reactive({
  sales_order_id: '',
  warehouse_id: '',
});

async function loadSalesOrders() {
  try {
    const data: any = await requestClient.get('/api/core/sales-order', {
      params: { page: 1, size: 100, status: 'approved' },
    });
    const list = Array.isArray(data)
      ? data
      : data?.items || data?.results || [];
    salesOrders.value = (list || []).map((o: any) => ({
      id: o.id,
      number: o.number,
      label: `${o.number} / ${o.client_name || ''}`,
    }));
  } catch {
    salesOrders.value = [];
  }
}

async function fetchList(params: any) {
  const all = (await getMrpRunListApi()) || [];
  const list = all.filter((r) => r.run_type === 'lrp');
  const number = (params.form?.number || '').trim().toLowerCase();
  const rows = number
    ? list.filter((r) => String(r.number || '').toLowerCase().includes(number))
    : list;
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '运行号', width: 120 },
      { key: 'sales_order_number', title: '销售订单', width: 130 },
      { key: 'suggestion_count', title: '建议', width: 80, align: 'right' },
      { key: 'exception_count', title: '例外', width: 80, align: 'right' },
      {
        key: 'actions',
        title: '操作',
        width: 100,
        fixed: true,
        align: 'center',
        slots: { default: 'cell-actions' },
      },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    proxyConfig: {
      autoLoad: true,
      ajax: { query: fetchList },
    },
    pagerConfig: { enabled: true, pageSize: 20 },
    toolbarConfig: {
      search: true,
      refresh: true,
      zoom: true,
      custom: true,
    },
  },
  formOptions: {
    schema: [
      {
        fieldName: 'number',
        label: '运行号',
        component: 'Input',
        componentProps: { placeholder: '运行号', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

async function openRun(id: string) {
  current.value = await getMrpRunDetailApi(id);
  selectedSugIds.value = [];
  detailVisible.value = true;
}

async function doRun() {
  if (!form.sales_order_id) {
    ElMessage.warning('请选择销售订单');
    return;
  }
  running.value = true;
  try {
    current.value = await runMrpApi({
      run_type: 'lrp',
      sales_order_id: form.sales_order_id,
      sync_so: false,
    });
    ElMessage.success(`LRP 完成：建议 ${current.value.suggestion_count}`);
    gridApi.reload();
    selectedSugIds.value = [];
    detailVisible.value = true;
  } catch (error: any) {
    ElMessage.error(error?.message || '运算失败');
  } finally {
    running.value = false;
  }
}

async function doRelease() {
  if (!selectedSugIds.value.length) {
    ElMessage.warning('请勾选建议');
    return;
  }
  const res: any = await releaseMrpSuggestionsApi({
    suggestion_ids: selectedSugIds.value,
    warehouse_id: form.warehouse_id || undefined,
  });
  ElMessage.success(
    `工单 ${res.released_work_orders?.length || 0} / 采购 ${res.released_purchase_orders?.length || 0}`,
  );
  if (current.value) await openRun(current.value.id);
}

onMounted(async () => {
  const wh = await getAllWarehouseApi().catch(() => []);
  warehouses.value = (wh || []).map((w: any) => ({
    label: w.name,
    value: w.id,
  }));
  if (warehouses.value[0]) form.warehouse_id = warehouses.value[0].value;
  await loadSalesOrders();
});
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElSelect
          v-model="form.sales_order_id"
          filterable
          clearable
          placeholder="销售订单"
          class="w-72"
        >
          <ElOption
            v-for="o in salesOrders"
            :key="o.id"
            :label="o.label"
            :value="o.id"
          />
        </ElSelect>
        <ElSelect
          v-model="form.warehouse_id"
          placeholder="发放仓库"
          class="w-40"
        >
          <ElOption
            v-for="w in warehouses"
            :key="w.value"
            :label="w.label"
            :value="w.value"
          />
        </ElSelect>
        <ElButton type="primary" :loading="running" @click="doRun"
          >运行 LRP</ElButton
        >
      </template>
      <template #cell-actions="{ row }">
        <ElButton link type="primary" @click="openRun(row.id)">详情</ElButton>
      </template>
    </Grid>

    <ElDialog
      v-model="detailVisible"
      :title="current ? `LRP ${current.number}` : 'LRP 详情'"
      width="900px"
      destroy-on-close
    >
      <div class="mb-2">
        <ElButton :disabled="!selectedSugIds.length" @click="doRelease"
          >发放勾选</ElButton
        >
      </div>
      <ElTable
        :data="current?.suggestions || []"
        border
        stripe
        empty-text="无建议"
        max-height="420"
        @selection-change="
          (rows) =>
            (selectedSugIds = rows
              .filter((r) => r.status === 'open')
              .map((r) => r.id))
        "
      >
        <ElTableColumn
          type="selection"
          width="48"
          :selectable="(row) => row.status === 'open'"
        />
        <ElTableColumn prop="level" label="阶" width="50" />
        <ElTableColumn label="类型" width="100">
          <template #default="{ row }">{{
            row.suggest_type_display || row.suggest_type
          }}</template>
        </ElTableColumn>
        <ElTableColumn label="物料" min-width="150">
          <template #default="{ row }"
            >{{ row.product_number }} {{ row.product_name }}</template
          >
        </ElTableColumn>
        <ElTableColumn prop="net_qty" label="净需求" width="90" align="right" />
        <ElTableColumn
          prop="source_sales_order_number"
          label="订单"
          width="120"
        />
        <ElTableColumn label="状态" width="100">
          <template #default="{ row }">
            <ElTag size="small">{{ row.status_display || row.status }}</ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn
          prop="released_doc_number"
          label="发放单号"
          width="120"
        />
      </ElTable>
    </ElDialog>
  </Page>
</template>

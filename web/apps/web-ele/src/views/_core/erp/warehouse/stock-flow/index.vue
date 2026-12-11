<script lang="ts" setup>
import type { StockFlow } from '#/api/core/warehouse';

import { onMounted, ref, h } from 'vue';

import { Page } from '@vben/common-ui';

import { ElDialog, ElForm, ElFormItem, ElMessage, ElButton } from 'element-plus';

import {
  getStockFlowListApi,
  getStockFlowDetailApi,
} from '#/api/core/warehouse';
import { useZqTable } from '#/components/zq-table';
import { getAllWarehouseApi, getAllGoodsApi } from '#/api/core/erp-base';

defineOptions({ name: 'StockFlowList' });

const detailVisible = ref(false);
const detailData = ref<StockFlow>();

const businessTypeOptions = [
  { label: '其他入库', value: 'other_in' },
  { label: '其他出库', value: 'other_out' },
  { label: '采购入库', value: 'purchase_in' },
  { label: '销售出库', value: 'sales_out' },
  { label: '调拨入库', value: 'transfer_in' },
  { label: '调拨出库', value: 'transfer_out' },
  { label: '盘盈', value: 'check_profit' },
  { label: '盘亏', value: 'check_loss' },
  { label: '销售退货', value: 'sales_return' },
  { label: '采购退货', value: 'purchase_return' },
];

const warehouseOptions = ref<Array<{ label: string; value: string }>>([]);
const goodsOptions = ref<Array<{ label: string; value: string }>>([]);

const searchFormSchema = [
  {
    component: 'Select',
    fieldName: 'warehouse_id',
    label: '仓库',
    componentProps: {
      options: warehouseOptions.value,
      placeholder: '请选择仓库',
    },
  },
  {
    component: 'Select',
    fieldName: 'goods_id',
    label: '商品',
    componentProps: {
      options: goodsOptions.value,
      placeholder: '请选择商品',
    },
  },
  {
    component: 'Select',
    fieldName: 'business_type',
    label: '业务类型',
    componentProps: {
      options: businessTypeOptions,
      placeholder: '请选择类型',
    },
  },
];

const [Table, tableApi] = useZqTable({
  gridOptions: {
    columns: [
    {
      key: 'flow_date',
      prop: 'flow_date',
      title: '流水日期',
      width: 120,
    },
    {
      key: 'warehouse_name',
      prop: 'warehouse_name',
      title: '仓库',
      width: 120,
    },
    {
      key: 'goods_number',
      prop: 'goods_number',
      title: '商品编号',
      width: 140,
    },
    {
      key: 'goods_name',
      prop: 'goods_name',
      title: '商品名称',
      width: 150,
    },
    {
      key: 'business_type',
      prop: 'business_type',
      title: '业务类型',
      width: 120,
      cellRenderer: ({ row, rowData }: { row?: StockFlow; rowData?: StockFlow }) => {
        const currentRow = row || rowData;
        if (!currentRow) {
          return '-';
        }

        const option = businessTypeOptions.find(
          (item) => item.value === currentRow.business_type,
        );
        return option?.label || currentRow.business_type || '-';
      },
    },
    {
      key: 'order_number',
      prop: 'order_number',
      title: '单据编号',
      width: 140,
    },
    {
      key: 'before_quantity',
      prop: 'before_quantity',
      title: '变动前数量',
      width: 120,
      align: 'right',
    },
    {
      key: 'change_quantity',
      prop: 'change_quantity',
      title: '变动数量',
      width: 120,
      align: 'right',
      cellRenderer: ({ row, rowData }: { row?: StockFlow; rowData?: StockFlow }) => {
        const currentRow = row || rowData;
        if (!currentRow) {
          return '-';
        }

        const isIncrease = currentRow.change_quantity > 0;
        return h('span', {
          class: isIncrease ? 'text-green-600' : 'text-red-600',
        }, `${isIncrease ? '+' : ''}${currentRow.change_quantity}`);
      },
    },
    {
      key: 'after_quantity',
      prop: 'after_quantity',
      title: '变动后数量',
      width: 120,
      align: 'right',
    },
    {
      key: 'remark',
      prop: 'remark',
      title: '备注',
      minWidth: 150,
    },
    {
      key: 'actions',
      label: '操作',
      width: 100,
      fixed: true,
      align: 'center',
      cellRenderer: ({ row, rowData }: { row?: StockFlow; rowData?: StockFlow }) => {
        const currentRow = row || rowData;
        if (!currentRow) {
          return '-';
        }

        return h('div', { class: 'flex items-center gap-2' }, [
          h(ElButton, {
            link: true,
            type: 'primary',
            onClick: () => handleDetail(currentRow),
          }, () => '详情'),
        ]);
      },
    },
    ],
    border: true,
    stripe: true,
    pagerConfig: { pageSize: 20 },
    proxyConfig: {
      ajax: {
        query: async (params: any) => {
          const res = await getStockFlowListApi({
            page: params.page.currentPage,
            pageSize: params.page.pageSize,
            warehouse_id: params.form?.warehouse_id,
            goods_id: params.form?.goods_id,
            business_type: params.form?.business_type,
          });
          return { items: res?.items ?? [], total: res?.total ?? 0 };
        },
      },
    },
    toolbarConfig: {
      search: true,
      refresh: true,
      zoom: true,
      custom: true,
    },
  },
  formOptions: {
    schema: searchFormSchema,
    showCollapseButton: false,
    submitOnChange: false,
  },
});

async function handleDetail(row: StockFlow) {
  try {
    const detail = await getStockFlowDetailApi(row.id);
    detailData.value = detail;
    detailVisible.value = true;
  } catch {
    ElMessage.error('获取详情失败');
  }
}

async function loadOptions() {
  const [warehouses, goods] = await Promise.all([
    getAllWarehouseApi(),
    getAllGoodsApi(),
  ]);
  warehouseOptions.value = warehouses.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  goodsOptions.value = goods.map((item: any) => ({
    label: `${item.number} - ${item.name}`,
    value: item.id,
  }));
  tableApi.formApi?.updateSchema?.([
    {
      fieldName: 'warehouse_id',
      componentProps: {
        options: warehouseOptions.value,
      },
    },
    {
      fieldName: 'goods_id',
      componentProps: {
        options: goodsOptions.value,
      },
    },
  ]);
}

onMounted(() => {
  loadOptions();
});
</script>

<template>
  <Page auto-content-height>
    <Table @toolbar-refresh="loadOptions" />

    <ElDialog v-model="detailVisible" title="库存流水详情" width="600px">
      <div v-if="detailData">
        <ElForm label-width="120px">
          <ElFormItem label="流水日期">{{ detailData.flow_date }}</ElFormItem>
          <ElFormItem label="仓库">{{ detailData.warehouse_name }}</ElFormItem>
          <ElFormItem label="商品编号">{{ detailData.goods_number }}</ElFormItem>
          <ElFormItem label="商品名称">{{ detailData.goods_name }}</ElFormItem>
          <ElFormItem label="业务类型">{{ businessTypeOptions.find(t => t.value === detailData?.business_type)?.label }}</ElFormItem>
          <ElFormItem label="单据类型">{{ detailData.order_type }}</ElFormItem>
          <ElFormItem label="单据编号">{{ detailData.order_number }}</ElFormItem>
          <ElFormItem label="变动前数量">{{ detailData.before_quantity }}</ElFormItem>
          <ElFormItem label="变动数量">
            <span :class="detailData.change_quantity > 0 ? 'text-green-600' : 'text-red-600'">
              {{ detailData.change_quantity > 0 ? '+' : '' }}{{ detailData.change_quantity }}
            </span>
          </ElFormItem>
          <ElFormItem label="变动后数量">{{ detailData.after_quantity }}</ElFormItem>
          <ElFormItem label="单价">{{ detailData.price || '-' }}</ElFormItem>
          <ElFormItem label="金额">{{ detailData.amount || '-' }}</ElFormItem>
          <ElFormItem label="备注">{{ detailData.remark || '-' }}</ElFormItem>
        </ElForm>
      </div>
    </ElDialog>
  </Page>
</template>

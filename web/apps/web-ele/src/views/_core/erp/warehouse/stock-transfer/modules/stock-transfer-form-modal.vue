<script lang="ts" setup>
import type { VbenFormSchema } from '#/adapter/form';
import type { StockTransfer, StockTransferItem } from '#/api/core/warehouse';
import type { BatchListItem } from '#/api/core/goods';

import { computed, ref } from 'vue';

import ErpGoodsQuickPicker from '#/components/erp-goods-quick-picker/index.vue';
import { ZqDialog } from '#/components/zq-dialog';

import { ElButton, ElSelect, ElOption, ElInput, ElMessage } from 'element-plus';

import { useVbenForm, z } from '#/adapter/form';

import {
  createStockTransferApi,
  updateStockTransferApi,
  getStockTransferNumberApi,
  getStockTransferDetailApi,
} from '#/api/core/warehouse';
import { getAllWarehouseApi, getAllGoodsApi } from '#/api/core/erp-base';
import { getBatchListApi } from '#/api/core/goods';
import { listAllLocationsApi } from '#/api/core/erp-wms';

const emit = defineEmits(['success']);

const formData = ref<StockTransfer>();
const visible = ref(false);
const confirmLoading = ref(false);

const warehouseOptions = ref<any[]>([]);
const goodsOptions = ref<any[]>([]);
const locationOptions = ref<any[]>([]);
const tableData = ref<StockTransferItem[]>([]);
const batchOptionsMap = ref<Record<string, BatchListItem[]>>({});

function getFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'number',
      label: '调拨单号',
      rules: z.string().min(1, '请输入调拨单号'),
    },
    {
      component: 'Select',
      componentProps: {
        options: warehouseOptions.value,
      },
      fieldName: 'out_warehouse_id',
      label: '调出仓库',
      rules: z.string().min(1, '请选择调出仓库'),
    },
    {
      component: 'Select',
      componentProps: {
        options: warehouseOptions.value,
      },
      fieldName: 'in_warehouse_id',
      label: '调入仓库',
      rules: z.string().min(1, '请选择调入仓库'),
    },
    {
      component: 'DatePicker',
      componentProps: {
        type: 'date',
        valueFormat: 'YYYY-MM-DD',
        class: 'w-full',
      },
      fieldName: 'transfer_date',
      label: '调拨日期',
      defaultValue: new Date().toISOString().split('T')[0],
      rules: z.string().min(1, '请选择调拨日期'),
    },
    {
      component: 'Textarea',
      componentProps: {
        rows: 2,
      },
      fieldName: 'remark',
      label: '备注',
    },
  ];
}

const [Form, formApi] = useVbenForm({
  layout: 'vertical',
  schema: getFormSchema(),
  showDefaultActions: false,
  wrapperClass: 'grid-cols-1 gap-x-4 md:grid-cols-2',
});

const getTitle = computed(() => {
  return formData.value?.id ? '编辑调拨单' : '新建调拨单';
});

async function loadOptions() {
  const [warehouses, goods, locations] = await Promise.all([
    getAllWarehouseApi(),
    getAllGoodsApi(),
    listAllLocationsApi().catch(() => []),
  ]);
  const warehouseOpts = warehouses.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  warehouseOptions.value = warehouseOpts;
  goodsOptions.value = goods.map((item: any) => ({
    label: `${item.number} - ${item.name}`,
    value: item.id,
    ...item,
  }));
  locationOptions.value = (locations || []).map((item: any) => ({
    label: `${warehouseNameOf(item.warehouse_id)} / ${item.code}`,
    value: item.id,
    warehouse_id: item.warehouse_id,
  }));

  formApi.updateSchema([
    {
      fieldName: 'out_warehouse_id',
      componentProps: {
        options: warehouseOpts,
      },
    },
    {
      fieldName: 'in_warehouse_id',
      componentProps: {
        options: warehouseOpts,
      },
    },
  ]);
}

function warehouseNameOf(warehouseId?: string) {
  return warehouseOptions.value.find((w) => w.value === warehouseId)?.label || '仓库';
}

function resetForm() {
  formApi.resetForm();
  tableData.value = [];
}

async function onSubmit() {
  const { valid } = await formApi.validate();
  if (!valid) return;

  if (tableData.value.length === 0) {
    ElMessage.error('请添加商品');
    return;
  }

  const values = await formApi.getValues();

  // 验证调出和调入仓库不能相同
  if (values.out_warehouse_id === values.in_warehouse_id) {
    ElMessage.error('调出仓库和调入仓库不能相同');
    return;
  }

  confirmLoading.value = true;

  try {
    const submitData = {
      ...values,
      items: tableData.value.map((item) => ({
        ...item,
        from_location_id: item.from_location_id || undefined,
        to_location_id: item.to_location_id || undefined,
      })),
    };

    await (formData.value?.id
      ? updateStockTransferApi(formData.value.id, submitData as any)
      : createStockTransferApi(submitData as any));

    visible.value = false;
    emit('success');
  } finally {
    confirmLoading.value = false;
  }
}

async function open(data?: StockTransfer) {
  visible.value = true;
  await loadOptions();
  batchOptionsMap.value = {};

  if (data) {
    try {
      const detail = await getStockTransferDetailApi(data.id);
      formData.value = detail;
      formApi.setValues(detail);
      
      if (detail.items) {
        tableData.value = detail.items.map((item) => ({
          ...item,
          goods_id: item.goods_id,
          goods_name: item.goods_name,
          goods_number: item.goods_number,
          goods_spec: item.goods_spec,
          batch_id: item.batch_id,
          batch_number: item.batch_number,
          unit_name: item.unit_name,
          unit_id: item.unit_id,
          from_location_id: item.from_location_id || '',
          to_location_id: item.to_location_id || '',
          quantity: item.quantity,
          remark: item.remark
        }));
        await preloadBatchOptions();
      } else {
        tableData.value = [];
      }
    } catch {
      ElMessage.error('获取详情失败');
    }
  } else {
    formData.value = undefined;
    resetForm();
    generateNumber();
  }
}

async function generateNumber() {
  try {
    const res = await getStockTransferNumberApi();
    formApi.setFieldValue('number', res.number);
  } catch {
    console.error('生成调拨单号失败');
  }
}

function isBatchManaged(goodsId?: string) {
  if (!goodsId) return false;
  const goods = goodsOptions.value.find((g) => g.value === goodsId);
  return !!goods?.enable_batch_control;
}

function getBatchOptions(goodsId?: string) {
  if (!goodsId) return [];
  const batches = batchOptionsMap.value[goodsId] || [];
  return batches.map((item) => ({
    label: `${item.number}${item.remain_quantity != null ? ` (余量:${item.remain_quantity})` : ''}`,
    value: item.id,
  }));
}

function handleBatchChange(item: StockTransferItem) {
  if (!item.goods_id || !item.batch_id) return;
  const batch = (batchOptionsMap.value[item.goods_id] || []).find((entry) => entry.id === item.batch_id);
  item.batch_number = batch?.number;
}

async function loadBatchOptions(goodsId: string) {
  const values = await formApi.getValues();
  const warehouseId = values.out_warehouse_id;
  if (!warehouseId || !goodsId) return;

  const res = await getBatchListApi({
    warehouse_id: warehouseId,
    goods_id: goodsId,
    page: 1,
    pageSize: 200,
  });
  batchOptionsMap.value = {
    ...batchOptionsMap.value,
    [goodsId]: (res.items || []).filter((item) => Number(item.remain_quantity || 0) > 0),
  };
}

async function preloadBatchOptions() {
  const goodsIds = Array.from(new Set(tableData.value.map((item) => item.goods_id).filter(Boolean)));
  for (const goodsId of goodsIds) {
    if (isBatchManaged(goodsId)) {
      await loadBatchOptions(goodsId);
    }
  }
}

async function addGoods(goods: any) {
  const values = await formApi.getValues();
  if (!values.out_warehouse_id) {
    ElMessage.warning('请先选择调出仓库');
    return;
  }

  const exists = tableData.value.some((item) => item.goods_id === goods.id);
  if (exists) return;

  tableData.value.push({
    goods_id: goods.id,
    goods_name: goods.name,
    goods_number: goods.number,
    goods_spec: goods.spec || goods.specification,
    batch_number: '',
    unit_name: goods.unit_name,
    unit_id: goods.unit_id,
    from_location_id: '',
    to_location_id: '',
    quantity: 1,
  });

  if (goods.enable_batch_control) {
    await loadBatchOptions(goods.id);
  }

}

function removeGoods(index: number) {
  tableData.value.splice(index, 1);
}

const totalQuantity = computed(() => {
  return tableData.value.reduce((sum, item) => sum + (item.quantity || 0), 0);
});

defineExpose({ open });
</script>

<template>
  <ZqDialog
    v-model="visible"
    :title="getTitle"
    :confirm-loading="confirmLoading"
    width="900px"
    @confirm="onSubmit"
  >
    <Form class="mx-4" />
    <template #footer-left>
      <ElButton type="primary" @click="resetForm">重置</ElButton>
    </template>

    <div class="mx-4 mb-4">
      <div class="mb-2 flex items-center justify-between">
        <h4 class="font-medium">商品明细</h4>
      </div>

      <table class="w-full border-collapse border">
        <thead>
          <tr class="bg-gray-100">
            <th class="border p-2 w-10">序号</th>
            <th class="border p-2">商品编号</th>
            <th class="border p-2">商品名称</th>
            <th class="border p-2">规格</th>
            <th class="border p-2 w-20">单位</th>
            <th class="border p-2 w-56">批次</th>
            <th class="border p-2 w-36">调出库位</th>
            <th class="border p-2 w-36">调入库位</th>
            <th class="border p-2 w-24">数量</th>
            <th class="border p-2">备注</th>
            <th class="border p-2 w-16">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in tableData" :key="index">
            <td class="border p-2 text-center">{{ index + 1 }}</td>
            <td class="border p-2">{{ item.goods_number }}</td>
            <td class="border p-2">{{ item.goods_name }}</td>
            <td class="border p-2">{{ item.goods_spec || '-' }}</td>
            <td class="border p-2">{{ item.unit_name }}</td>
            <td class="border p-2">
              <ElSelect
                v-if="isBatchManaged(item.goods_id)"
                v-model="item.batch_id"
                placeholder="留空自动 FIFO"
                filterable
                clearable
                style="width: 100%;"
                @change="handleBatchChange(item)"
              >
                <ElOption
                  v-for="batch in getBatchOptions(item.goods_id)"
                  :key="batch.value"
                  :label="batch.label"
                  :value="batch.value"
                />
              </ElSelect>
              <span v-else class="text-gray-400">无需批次</span>
            </td>
            <td class="border p-2">
              <ElSelect
                v-model="item.from_location_id"
                placeholder="选填"
                clearable
                filterable
                size="small"
                style="width: 100%;"
              >
                <ElOption
                  v-for="loc in locationOptions"
                  :key="loc.value"
                  :label="loc.label"
                  :value="loc.value"
                />
              </ElSelect>
            </td>
            <td class="border p-2">
              <ElSelect
                v-model="item.to_location_id"
                placeholder="选填"
                clearable
                filterable
                size="small"
                style="width: 100%;"
              >
                <ElOption
                  v-for="loc in locationOptions"
                  :key="loc.value"
                  :label="loc.label"
                  :value="loc.value"
                />
              </ElSelect>
            </td>
            <td class="border p-2">
              <ElInput v-model.number="item.quantity" type="number" placeholder="数量" />
            </td>
            <td class="border p-2">
              <ElInput v-model="item.remark" placeholder="备注" />
            </td>
            <td class="border p-2">
              <ElButton type="danger" link size="small" @click="removeGoods(index)">移除</ElButton>
            </td>
          </tr>
          <tr v-if="tableData.length === 0">
            <td colspan="11" class="border p-4 text-center text-gray-400">暂无数据</td>
          </tr>
        </tbody>
      </table>

      <div class="mt-4 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div class="rounded-lg border border-[var(--el-border-color-lighter)] bg-[var(--el-fill-color-lighter)] px-4 py-3">
          <div class="text-xs text-[var(--el-text-color-secondary)]">调拨总数量</div>
          <div class="mt-1 text-[22px] font-semibold text-[var(--el-color-warning)]">{{ totalQuantity }}</div>
          <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">已录入 {{ tableData.length }} 条商品明细</div>
        </div>
        <div class="w-full max-w-[420px] rounded-lg border border-[var(--el-border-color-lighter)] bg-white px-4 py-3 shadow-sm">
          <div class="mb-2 flex items-center justify-between">
            <div class="text-sm font-medium text-[var(--el-text-color-primary)]">快捷添加商品</div>
            <div class="text-xs text-[var(--el-text-color-secondary)]">上下键选择，回车确认</div>
          </div>
          <ErpGoodsQuickPicker
            placeholder="输入商品编号或名称"
            tip="自动模糊搜索，支持上下键选择，回车直接添加"
            @select="addGoods"
          />
        </div>
      </div>
    </div>
  </ZqDialog>
</template>

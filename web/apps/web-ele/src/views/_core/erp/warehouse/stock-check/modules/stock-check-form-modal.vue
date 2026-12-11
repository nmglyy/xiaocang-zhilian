<script lang="ts" setup>
import type { VbenFormSchema } from '#/adapter/form';
import type { StockCheck, StockCheckItem } from '#/api/core/warehouse';
import type { BatchListItem } from '#/api/core/goods';

import { computed, ref } from 'vue';

import ErpGoodsQuickPicker from '#/components/erp-goods-quick-picker/index.vue';
import { ZqDialog } from '#/components/zq-dialog';

import { ElButton, ElSelect, ElOption, ElInput, ElMessage } from 'element-plus';

import { useVbenForm, z } from '#/adapter/form';

import {
  createStockCheckApi,
  getStockCheckNumberApi,
  getStockCheckDetailApi,
  updateStockCheckApi,
} from '#/api/core/warehouse';
import { getAllWarehouseApi, getAllGoodsApi } from '#/api/core/erp-base';
import { getBatchListApi } from '#/api/core/goods';
import { listAllLocationsApi, listLocationStockApi } from '#/api/core/erp-wms';

const emit = defineEmits(['success']);

const formData = ref<StockCheck>();
const visible = ref(false);
const confirmLoading = ref(false);

const warehouseOptions = ref<any[]>([]);
const goodsOptions = ref<any[]>([]);
const locationOptions = ref<any[]>([]);
const tableData = ref<StockCheckItem[]>([]);
const batchOptionsMap = ref<Record<string, BatchListItem[]>>({});

function getFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'number',
      label: '盘点单号',
      rules: z.string().min(1, '请输入盘点单号'),
    },
    {
      component: 'Select',
      componentProps: {
        options: warehouseOptions.value,
      },
      fieldName: 'warehouse_id',
      label: '仓库',
      rules: z.string().min(1, '请选择仓库'),
    },
    {
      component: 'DatePicker',
      componentProps: {
        type: 'date',
        valueFormat: 'YYYY-MM-DD',
        class: 'w-full',
      },
      fieldName: 'check_date',
      label: '盘点日期',
      defaultValue: new Date().toISOString().split('T')[0],
      rules: z.string().min(1, '请选择盘点日期'),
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
  return formData.value?.id ? '编辑盘点单' : '新建盘点单';
});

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
    ...item,
  }));
  formApi.updateSchema([
    {
      fieldName: 'warehouse_id',
      componentProps: {
        options: warehouseOptions.value,
      },
    },
  ]);
}

function resetForm() {
  formApi.resetForm();
  tableData.value = [];
  batchOptionsMap.value = {};
}

async function onSubmit() {
  const { valid } = await formApi.validate();
  if (!valid) return;

  if (tableData.value.length === 0) {
    ElMessage.error('请添加商品');
    return;
  }

  confirmLoading.value = true;
  const data = await formApi.getValues();

  try {
    for (const item of tableData.value) {
      if (isBatchManaged(item.goods_id) && !item.batch_id) {
        ElMessage.error(`商品 ${item.goods_name || item.goods_number || ''} 启用了批次管理，请选择批次`);
        confirmLoading.value = false;
        return;
      }
    }

    const submitData = {
      ...data,
      items: tableData.value.map((item) => ({
        goods_id: item.goods_id,
        batch_id: item.batch_id,
        book_quantity: Number(item.book_quantity || 0),
        check_quantity: Number(item.actual_quantity || 0),
        unit_id: item.unit_id,
        price: Number(item.price || 0),
        location_id: item.location_id || undefined,
        remark: item.remark,
      })),
    };

    await (formData.value?.id
      ? updateStockCheckApi(formData.value.id, submitData as any)
      : createStockCheckApi(submitData as any));

    visible.value = false;
    emit('success');
  } finally {
    confirmLoading.value = false;
  }
}

async function open(data?: StockCheck) {
  visible.value = true;
  await loadOptions();
  batchOptionsMap.value = {};

  if (data) {
    try {
      const detail = await getStockCheckDetailApi(data.id);
      formData.value = detail;
      formApi.setValues(detail);
      tableData.value = (detail.items || []).map((item) => ({
        ...item,
        goods_id: item.goods_id,
        goods_name: item.goods_name,
        goods_number: item.goods_number,
        goods_spec: item.goods_spec,
        batch_id: item.batch_id,
        batch_number: item.batch_number,
        unit_id: item.unit_id,
        unit_name: item.unit_name,
        location_id: (item as any).location_id || '',
        book_quantity: Number(item.book_quantity || 0),
        check_quantity: Number(item.check_quantity ?? item.actual_quantity ?? 0),
        actual_quantity: Number(item.actual_quantity ?? item.check_quantity ?? 0),
        difference_quantity: Number(
          item.difference_quantity
          ?? (Number(item.actual_quantity ?? item.check_quantity ?? 0) - Number(item.book_quantity || 0)),
        ),
        price: Number(item.price || 0),
        remark: item.remark,
      }));
      await preloadBatchOptions();
    } catch {
      ElMessage.error('获取详情失败');
    }
  } else {
    formData.value = undefined;
    resetForm();
    await generateNumber();
  }
}

async function generateNumber() {
  try {
    const res = await getStockCheckNumberApi();
    formApi.setFieldValue('number', res.number);
  } catch {
    console.error('生成盘点单号失败');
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

function syncDifference(item: StockCheckItem) {
  item.check_quantity = Number(item.actual_quantity || 0);
  item.difference_quantity = Number(item.actual_quantity || 0) - Number(item.book_quantity || 0);
}

/**
 * S35：切换库位时按库位口径回填账面数量（清空库位则回到仓级库存）。
 * 批次管理商品以批次余量为准，不覆盖。
 */
async function handleLocationChange(item: StockCheckItem) {
  if (item.batch_id) return;

  if (!item.location_id) {
    const goods = goodsOptions.value.find((g) => g.value === item.goods_id);
    item.book_quantity = Number(goods?.stock_quantity || 0);
    syncDifference(item);
    return;
  }

  try {
    const values = await formApi.getValues();
    const res = await listLocationStockApi({
      warehouse_id: values.warehouse_id,
      goods_id: item.goods_id,
      location_id: item.location_id,
    });
    const row = (res.items || []).find(
      (it) => it.location_id === item.location_id && it.goods_id === item.goods_id,
    );
    item.book_quantity = Number(row?.quantity || 0);
  } catch {
    item.book_quantity = 0;
  }
  syncDifference(item);
}

function handleBatchChange(item: StockCheckItem) {
  if (!item.goods_id || !item.batch_id) {
    if (isBatchManaged(item.goods_id)) {
      item.batch_number = '';
      item.book_quantity = 0;
      syncDifference(item);
    }
    return;
  }

  const batch = (batchOptionsMap.value[item.goods_id] || []).find((entry) => entry.id === item.batch_id);
  item.batch_number = batch?.number;
  item.book_quantity = Number(batch?.remain_quantity || 0);
  syncDifference(item);
}

async function loadBatchOptions(goodsId: string) {
  const values = await formApi.getValues();
  const warehouseId = values.warehouse_id;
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
  if (!values.warehouse_id) {
    ElMessage.warning('请先选择仓库');
    return;
  }

  const exists = !goods.enable_batch_control
    && tableData.value.some((item) => item.goods_id === goods.id);
  if (exists) return;

  tableData.value.push({
    goods_id: goods.id,
    goods_name: goods.name,
    goods_number: goods.number,
    goods_spec: goods.spec || goods.specification,
    batch_number: '',
    batch_id: undefined,
    unit_id: goods.unit_id,
    unit_name: goods.unit_name,
    book_quantity: goods.enable_batch_control ? 0 : Number(goods.stock_quantity || 0),
    price: Number(goods.purchase_price ?? goods.retail_price ?? 0),
    check_quantity: 0,
    actual_quantity: 0,
    difference_quantity: 0,
    location_id: '',
  });

  const newItem = tableData.value[tableData.value.length - 1];
  if (newItem) {
    syncDifference(newItem);
  }

  if (goods.enable_batch_control) {
    await loadBatchOptions(goods.id);
  }

}

function removeGoods(index: number) {
  tableData.value.splice(index, 1);
}

function calculateDifference(item: StockCheckItem) {
  syncDifference(item);
  return item.difference_quantity;
}

const totalDifference = computed(() => {
  return tableData.value.reduce((sum, item) => sum + (item.difference_quantity || 0), 0);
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
            <th class="border p-2 w-40">商品编号</th>
            <th class="border p-2 min-w-[180px]">商品名称</th>
            <th class="border p-2">规格</th>
            <th class="border p-2 w-20">单位</th>
            <th class="border p-2 w-56">批次</th>
            <th class="border p-2 w-40">库位</th>
            <th class="border p-2 w-24">账面数量</th>
            <th class="border p-2 w-24">实际数量</th>
            <th class="border p-2 w-24">差异数量</th>
            <th class="border p-2">备注</th>
            <th class="border p-2 w-16">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in tableData" :key="index">
            <td class="border p-2 text-center">{{ index + 1 }}</td>
            <td class="border p-2 w-40">{{ item.goods_number }}</td>
            <td class="border p-2 min-w-[180px]">{{ item.goods_name }}</td>
            <td class="border p-2">{{ item.goods_spec || '-' }}</td>
            <td class="border p-2">{{ item.unit_name }}</td>
            <td class="border p-2">
              <ElSelect
                v-if="isBatchManaged(item.goods_id)"
                v-model="item.batch_id"
                placeholder="选择批次"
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
                v-model="item.location_id"
                placeholder="选填"
                clearable
                filterable
                size="small"
                style="width: 100%;"
                @change="handleLocationChange(item)"
              >
                <ElOption
                  v-for="loc in locationOptions"
                  :key="loc.value"
                  :label="loc.label"
                  :value="loc.value"
                />
              </ElSelect>
            </td>
            <td class="border p-2">{{ item.book_quantity }}</td>
            <td class="border p-2">
              <ElInput v-model.number="item.actual_quantity" type="number" placeholder="实际数量" @change="calculateDifference(item)" />
            </td>
            <td class="border p-2" :class="calculateDifference(item) < 0 ? 'text-red-600' : calculateDifference(item) > 0 ? 'text-green-600' : ''">
              {{ calculateDifference(item) }}
            </td>
            <td class="border p-2">
              <ElInput v-model="item.remark" placeholder="备注" />
            </td>
            <td class="border p-2">
              <ElButton type="danger" link size="small" @click="removeGoods(index)">移除</ElButton>
            </td>
          </tr>
          <tr v-if="tableData.length === 0">
            <td colspan="12" class="border p-4 text-center text-gray-400">暂无数据</td>
          </tr>
        </tbody>
      </table>

      <div class="mt-4 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div class="rounded-lg border border-[var(--el-border-color-lighter)] bg-[var(--el-fill-color-lighter)] px-4 py-3">
          <div class="text-xs text-[var(--el-text-color-secondary)]">盘点差异合计</div>
          <div
            class="mt-1 text-[22px] font-semibold"
            :class="totalDifference < 0 ? 'text-red-600' : totalDifference > 0 ? 'text-green-600' : 'text-[var(--el-color-warning)]'"
          >
            {{ totalDifference }}
          </div>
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

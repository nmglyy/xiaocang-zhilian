<script lang="ts" setup>
import type { VbenFormSchema } from '#/adapter/form';
import type { StockIn, StockInItem } from '#/api/core/warehouse';

import { computed, ref } from 'vue';

import ErpGoodsQuickPicker from '#/components/erp-goods-quick-picker/index.vue';
import { ZqDialog } from '#/components/zq-dialog';

import {
  ElButton,
  ElDatePicker,
  ElInput,
  ElMessage,
  ElOption,
  ElPopover,
  ElSelect,
  ElTag,
} from 'element-plus';

import { useVbenForm, z } from '#/adapter/form';

import {
  createStockInApi,
  getStockInDetailApi,
  updateStockInApi,
  getStockInNumberApi,
} from '#/api/core/warehouse';
import { getAllWarehouseApi, getAllGoodsApi } from '#/api/core/erp-base';
import { listAllLocationsApi } from '#/api/core/erp-wms';

const emit = defineEmits(['success']);

const formData = ref<StockIn>();
const visible = ref(false);
const confirmLoading = ref(false);

const warehouseOptions = ref<any[]>([]);
const goodsOptions = ref<any[]>([]);
const locationOptions = ref<any[]>([]);
const tableData = ref<StockInItem[]>([]);

function getFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'number',
      label: '入库单号',
      rules: z.string().min(1, '请输入入库单号'),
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
      component: 'Select',
      componentProps: {
        options: [
          { label: '退货入库', value: 'return' },
          { label: '盘盈入库', value: 'overage' },
          { label: '调拨入库', value: 'transfer_in' },
          { label: '生产入库', value: 'production' },
          { label: '其他入库', value: 'other' },
        ],
      },
      fieldName: 'type',
      label: '入库类型',
      rules: z.string().min(1, '请选择入库类型'),
    },
    {
      component: 'Input',
      fieldName: 'source_order_id',
      label: '来源单据ID',
    },
    {
      component: 'DatePicker',
      componentProps: {
        type: 'date',
        valueFormat: 'YYYY-MM-DD',
        class: 'w-full',
      },
      fieldName: 'in_date',
      label: '入库日期',
      defaultValue: new Date().toISOString().split('T')[0],
      rules: z.string().min(1, '请选择入库日期'),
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
  return formData.value?.id ? '编辑入库单' : '新建入库单';
});

async function loadOptions() {
  const [warehouses, goods, locations] = await Promise.all([
    getAllWarehouseApi(),
    getAllGoodsApi(),
    listAllLocationsApi().catch(() => []),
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
  // S34：库位选项（全量启用库位，label 带仓库名避免跨仓混淆）
  locationOptions.value = (locations || []).map((item: any) => ({
    label: `${warehouseNameOf(item.warehouse_id)} / ${item.code}`,
    value: item.id,
    warehouse_id: item.warehouse_id,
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

function warehouseNameOf(warehouseId?: string) {
  return warehouseOptions.value.find((w) => w.value === warehouseId)?.label || '仓库';
}

function resetForm() {
  formApi.resetForm();
  tableData.value = [];
}

function isBatchInfoCompleted(item: StockInItem) {
  return !!(item.batch_number && String(item.batch_number).trim());
}

function getBatchInfoSummary(item: StockInItem) {
  if (!isBatchManaged(item.goods_id)) return '未启用';
  if (!isBatchInfoCompleted(item)) return '未填写';

  const parts = [item.batch_number];
  if (item.production_date) parts.push(`生产:${item.production_date}`);
  if (item.expiration_date) parts.push(`到期:${item.expiration_date}`);
  return parts.join(' / ');
}

function clearBatchInfo(item: StockInItem) {
  item.batch_id = undefined;
  item.batch_number = '';
  item.supplier_batch_no = '';
  item.production_date = '';
  item.expiration_date = '';
}

async function onSubmit() {
  const { valid } = await formApi.validate();
  if (!valid) return;

  if (tableData.value.length === 0) {
    ElMessage.error('请添加商品');
    return;
  }

  if (tableData.value.some((item) => isBatchManaged(item.goods_id) && !item.batch_id && !item.batch_number)) {
    ElMessage.error('启用批次管理的商品请填写批次号');
    return;
  }

  confirmLoading.value = true;
  const data = await formApi.getValues();

  try {
    const submitData = {
      number: data.number,
      warehouse_id: data.warehouse_id,
      type: data.type,
      in_date: data.in_date,
      remark: data.remark,
      items: tableData.value.map((item) => ({
        goods_id: item.goods_id,
        batch_id: item.batch_id,
        batch_number: item.batch_number,
        supplier_batch_no: item.supplier_batch_no,
        unit_id: item.unit_id,
        quantity: item.quantity,
        price: item.price,
        location_id: item.location_id || undefined,
        remark: item.remark,
        production_date: item.production_date || undefined,
        expiration_date: item.expiration_date || undefined,
      })),
    };

    await (formData.value?.id
      ? updateStockInApi(formData.value.id, submitData as any)
      : createStockInApi(submitData as any));

    visible.value = false;
    emit('success');
  } finally {
    confirmLoading.value = false;
  }
}

async function open(data?: StockIn) {
  visible.value = true;
  await loadOptions();

  if (data) {
    const detail = await getStockInDetailApi(data.id);
    formData.value = detail;
    formApi.setValues(detail);
    tableData.value = (detail.items || []).map((item) => ({
      ...item,
      location_id: (item as any).location_id || '',
    }));
  } else {
    formData.value = undefined;
    resetForm();
    await generateNumber();
  }
}

async function generateNumber() {
  try {
    const res = await getStockInNumberApi();
    formApi.setFieldValue('number', res.number);
  } catch {
    console.error('生成入库单号失败');
  }
}

function isBatchManaged(goodsId?: string) {
  if (!goodsId) return false;
  const goods = goodsOptions.value.find((g) => g.value === goodsId);
  return !!goods?.enable_batch_control;
}

function addGoods(goods: any) {

  const exists = !goods.enable_batch_control && tableData.value.some((item) => item.goods_id === goods.id);
  if (exists) return;

  tableData.value.push({
    goods_id: goods.id,
    goods_name: goods.name,
    goods_number: goods.number,
    goods_spec: goods.spec,
    unit_id: goods.unit_id,
    unit_name: goods.unit_name,
    batch_number: '',
    supplier_batch_no: '',
    production_date: '',
    expiration_date: '',
    location_id: '',
    quantity: 1,
    price: goods.purchase_price || 0,
  });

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
            <th class="border p-2 w-48">批次信息</th>
            <th class="border p-2 w-40">库位</th>
            <th class="border p-2 w-20">单位</th>
            <th class="border p-2 w-24">数量</th>
            <th class="border p-2 w-24">单价</th>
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
            <td class="border p-2">
              <template v-if="isBatchManaged(item.goods_id)">
                <ElPopover
                  placement="bottom-start"
                  trigger="click"
                  :width="360"
                >
                  <template #reference>
                    <div class="batch-entry">
                      <ElButton
                        :type="isBatchInfoCompleted(item) ? 'success' : 'warning'"
                        link
                      >
                        {{ isBatchInfoCompleted(item) ? '批次已填写' : '填写批次信息' }}
                      </ElButton>
                      <div
                        class="batch-entry__summary"
                        :class="{ 'is-empty': !isBatchInfoCompleted(item) }"
                      >
                        {{ getBatchInfoSummary(item) }}
                      </div>
                    </div>
                  </template>
                  <div class="batch-popover">
                    <div class="batch-popover__title">批次信息</div>
                    <div class="batch-popover__field">
                      <div class="batch-popover__label">批次号</div>
                      <ElInput v-model="item.batch_number" placeholder="请输入批次号" />
                    </div>
                    <div class="batch-popover__field">
                      <div class="batch-popover__label">供应商批次号</div>
                      <ElInput v-model="item.supplier_batch_no" placeholder="请输入供应商批次号" />
                    </div>
                    <div class="batch-popover__field">
                      <div class="batch-popover__label">生产日期</div>
                      <ElDatePicker
                        v-model="item.production_date"
                        type="date"
                        value-format="YYYY-MM-DD"
                        class="w-full"
                        placeholder="请选择生产日期"
                      />
                    </div>
                    <div class="batch-popover__field">
                      <div class="batch-popover__label">到期日期</div>
                      <ElDatePicker
                        v-model="item.expiration_date"
                        type="date"
                        value-format="YYYY-MM-DD"
                        class="w-full"
                        placeholder="请选择到期日期"
                      />
                    </div>
                    <div class="batch-popover__actions">
                      <ElButton link type="danger" @click="clearBatchInfo(item)">清空</ElButton>
                    </div>
                  </div>
                </ElPopover>
              </template>
              <template v-else>
                <ElTag type="info" size="small">未启用</ElTag>
              </template>
            </td>
            <td class="border p-2">
              <ElSelect
                v-model="item.location_id"
                placeholder="选填"
                clearable
                filterable
                size="small"
              >
                <ElOption
                  v-for="loc in locationOptions"
                  :key="loc.value"
                  :label="loc.label"
                  :value="loc.value"
                />
              </ElSelect>
            </td>
            <td class="border p-2">{{ item.unit_name }}</td>
            <td class="border p-2">
              <ElInput v-model.number="item.quantity" type="number" placeholder="数量" />
            </td>
            <td class="border p-2">
              <ElInput v-model.number="item.price" type="number" placeholder="单价" />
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
          <div class="text-xs text-[var(--el-text-color-secondary)]">入库总数量</div>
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

<style scoped>
.batch-entry {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.batch-entry__summary {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  line-height: 1.4;
  word-break: break-all;
}

.batch-entry__summary.is-empty {
  color: var(--el-color-warning);
}

.batch-popover {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.batch-popover__title {
  color: var(--el-text-color-primary);
  font-size: 14px;
  font-weight: 600;
}

.batch-popover__field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.batch-popover__label {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.batch-popover__actions {
  display: flex;
  justify-content: flex-end;
}
</style>

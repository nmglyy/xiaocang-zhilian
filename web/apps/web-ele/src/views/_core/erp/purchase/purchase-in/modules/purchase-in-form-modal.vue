<script lang="ts" setup>
import type { VbenFormSchema } from '#/adapter/form';
import type { PurchaseIn, PurchaseInItem } from '#/api/core/erp-purchase';

import { computed, ref } from 'vue';

import ErpGoodsQuickPicker from '#/components/erp-goods-quick-picker/index.vue';
import ErpTaxRateSelect from '#/components/erp-tax-rate-select/index.vue';
import { ZqDialog } from '#/components/zq-dialog';

import { ElButton, ElDatePicker, ElInput, ElMessage, ElPopover, ElTag } from 'element-plus';

import { useVbenForm, z } from '#/adapter/form';

import {
  createPurchaseInApi,
  getPurchaseInDetailApi,
  getPurchaseInNumberApi,
  getPurchaseOrderFulfillmentApi,
  getPurchaseOrderListApi,
  updatePurchaseInApi,
} from '#/api/core/erp-purchase';
import { applyTaxProfile, presentUnitPrice, submitUnitPrice, taxedLineAmount } from '#/utils/goods-tax';
import {
  getAllGoodsApi,
  getSupplierOptionsApi,
  getWarehouseOptionsApi,
} from '#/api/core/erp-base';
import {
  getBusinessProjectsAllApi,
  mapBusinessProjectsToSelectOptions,
} from '#/api/core/erp-project';

defineOptions({ name: 'PurchaseInFormModal' });

type PurchaseInFormItem = PurchaseInItem & {
  source_quantity?: number;
  remaining_quantity?: number;
};

const emit = defineEmits(['success']);

const formData = ref<PurchaseIn>();
const visible = ref(false);
const confirmLoading = ref(false);

const supplierOptions = ref<any[]>([]);
const warehouseOptions = ref<any[]>([]);
const purchaseOrderOptions = ref<any[]>([]);
const projectOptions = ref<any[]>([]);
const projectNameById = ref<Record<string, string>>({});
const goodsOptions = ref<any[]>([]);
const tableData = ref<PurchaseInFormItem[]>([]);

function onProjectChange(val: string) {
  formApi.setValues({
    project_id: val || '',
    project_name: val ? projectNameById.value[val] || '' : '',
  });
}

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
        options: supplierOptions.value,
      },
      fieldName: 'supplier_id',
      label: '供应商',
      rules: z.string().min(1, '请选择供应商'),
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
        options: purchaseOrderOptions.value,
        clearable: true,
        onChange: handlePurchaseOrderChange,
      },
      fieldName: 'purchase_order_id',
      label: '来源采购单',
    },
    {
      component: 'Select',
      componentProps: {
        options: projectOptions.value,
        clearable: true,
        filterable: true,
        onChange: onProjectChange,
      },
      fieldName: 'project_id',
      label: '项目',
    },
    {
      component: 'Input',
      fieldName: 'project_name',
      label: '项目名称',
      dependencies: {
        show: () => false,
        triggerFields: ['project_id'],
      },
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

const getTitle = computed(() => (formData.value?.id ? '编辑采购入库单' : '新建采购入库单'));

const purchaseOrderMeta = ref<
  Record<string, { project_id?: string; project_name?: string; supplier_id?: string; warehouse_id?: string }>
>({});

async function loadOptions() {
  const [suppliers, warehouses, goods, purchaseOrders, projects] = await Promise.all([
    getSupplierOptionsApi(),
    getWarehouseOptionsApi(),
    getAllGoodsApi(),
    getPurchaseOrderListApi({ page: 1, pageSize: 200 }),
    getBusinessProjectsAllApi().catch(() => []),
  ]);

  const supplierOpts = suppliers.map((item) => ({ label: item.name, value: item.id }));
  const warehouseOpts = warehouses.map((item) => ({ label: item.name, value: item.id }));
  const meta: Record<string, any> = {};
  const purchaseOrderOpts = (purchaseOrders.items || [])
    .filter((item) => ['approved', 'processing'].includes(item.status) || item.id === formData.value?.purchase_order_id)
    .map((item) => {
      meta[item.id] = {
        project_id: item.project_id,
        project_name: item.project_name,
        supplier_id: item.supplier_id,
        warehouse_id: item.warehouse_id,
      };
      return {
        label: `${item.number} / ${item.supplier_name || '-'}`,
        value: item.id,
      };
    });
  purchaseOrderMeta.value = meta;

  const mapped = mapBusinessProjectsToSelectOptions(projects || []);
  projectOptions.value = mapped.options;
  projectNameById.value = mapped.nameById;

  supplierOptions.value = supplierOpts;
  warehouseOptions.value = warehouseOpts;
  purchaseOrderOptions.value = purchaseOrderOpts;
  goodsOptions.value = goods.map((item: any) => ({
    label: `${item.number} - ${item.name}`,
    value: item.id,
    ...item,
  }));

  formApi.updateSchema([
    { fieldName: 'supplier_id', componentProps: { options: supplierOpts } },
    { fieldName: 'warehouse_id', componentProps: { options: warehouseOpts } },
    {
      fieldName: 'purchase_order_id',
      componentProps: { options: purchaseOrderOpts, clearable: true, onChange: handlePurchaseOrderChange },
    },
    {
      fieldName: 'project_id',
      componentProps: {
        options: projectOptions.value,
        clearable: true,
        filterable: true,
        onChange: onProjectChange,
      },
    },
  ]);
}

function resetForm() {
  formApi.resetForm();
  tableData.value = [];
}

function isBatchInfoCompleted(item: PurchaseInFormItem) {
  return !!(item.batch_number && String(item.batch_number).trim());
}

function getBatchInfoSummary(item: PurchaseInFormItem) {
  if (!isBatchManaged(item.goods_id)) return '未启用';
  if (!isBatchInfoCompleted(item)) return '未填写';

  const parts = [item.batch_number];
  if (item.production_date) parts.push(`生产:${item.production_date}`);
  if (item.expiration_date) parts.push(`到期:${item.expiration_date}`);
  return parts.join(' / ');
}

function clearBatchInfo(item: PurchaseInFormItem) {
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
    formApi.setFieldValue('goods_error', '请添加商品');
    return;
  }

  if (tableData.value.some((item) => !item.quantity || item.quantity <= 0 || item.price < 0 || !item.unit_id)) {
    formApi.setFieldValue('goods_error', '请填写完整的商品数量、单价和单位');
    return;
  }

  if (tableData.value.some((item) => item.remaining_quantity !== undefined && Number(item.quantity || 0) > Number(item.remaining_quantity || 0))) {
    formApi.setFieldValue('goods_error', '存在入库数量超过剩余可入数量的商品');
    return;
  }

  if (tableData.value.some((item) => isBatchManaged(item.goods_id) && !item.batch_id && !item.batch_number)) {
    formApi.setFieldValue('goods_error', '启用批次管理的商品请填写批次号');
    return;
  }

  confirmLoading.value = true;
  const data = await formApi.getValues();

  try {
    const submitData = {
      ...data,
      items: tableData.value.map((item) => ({
        purchase_order_item_id: item.purchase_order_item_id,
        goods_id: item.goods_id,
        batch_id: item.batch_id,
        batch_number: item.batch_number,
        supplier_batch_no: item.supplier_batch_no,
        production_date: item.production_date || undefined,
        expiration_date: item.expiration_date || undefined,
        unit_id: item.unit_id!,
        quantity: item.quantity,
        price: submitUnitPrice(item.price, item as any),
        discount_rate: item.discount_rate ?? 0,
        tax_rate: item.tax_rate ?? 0,
        tax_profile_id: (item as any).tax_profile_id || null,
        remark: item.remark,
      })),
    };

    await (formData.value?.id
      ? updatePurchaseInApi(formData.value.id, submitData as any)
      : createPurchaseInApi(submitData as any));

    visible.value = false;
    emit('success');
  } finally {
    confirmLoading.value = false;
  }
}

async function open(data?: PurchaseIn) {
  visible.value = true;

  if (data) {
    const detail = await getPurchaseInDetailApi(data.id);
    formData.value = detail;
    tableData.value = (detail.items || []).map((item) => ({
      ...item,
      price: presentUnitPrice(item.price, item as any),
      tax_profile_id: (item as any).tax_profile_id || '',
      price_includes_tax: !!(item as any).price_includes_tax,
    })) as PurchaseInFormItem[];
    await loadOptions();
    formApi.setValues(detail);
    if (detail.purchase_order_id) {
      await decoratePurchaseOrderItems(detail.purchase_order_id, tableData.value);
    }
  } else {
    formData.value = undefined;
    resetForm();
    await loadOptions();
    generateNumber();
  }
}

async function generateNumber() {
  try {
    const res = await getPurchaseInNumberApi();
    formApi.setFieldValue('number', res.number);
  } catch {
    console.error('生成采购入库单号失败');
  }
}

async function handlePurchaseOrderChange(orderId?: string) {
  if (!orderId) return;
  try {
    const fulfillment = await getPurchaseOrderFulfillmentApi(orderId, {
      exclude_purchase_in_id: formData.value?.id,
    });
    const meta = purchaseOrderMeta.value[orderId] || {};
    await formApi.setValues({
      supplier_id: fulfillment.supplier_id || meta.supplier_id,
      warehouse_id: fulfillment.warehouse_id || meta.warehouse_id,
      project_id: meta.project_id || '',
      project_name: meta.project_name || '',
    });
    tableData.value = (fulfillment.items || [])
      .filter((item) => Number(item.remaining_quantity || 0) > 0)
      .map((item) => ({
        purchase_order_item_id: item.purchase_order_item_id,
        goods_id: item.goods_id,
        goods_name: item.goods_name,
        goods_number: item.goods_number,
        goods_spec: item.goods_specification,
        goods_specification: item.goods_specification,
        unit_id: item.unit_id,
        unit_name: item.unit_name,
        quantity: Number(item.remaining_quantity || 0),
        price: presentUnitPrice(item.price || 0, item as any),
        discount_rate: item.discount_rate ?? 0,
        tax_rate: item.tax_rate ?? 0,
        tax_profile_id: (item as any).tax_profile_id || '',
        price_includes_tax: !!(item as any).price_includes_tax,
        remark: item.remark,
        source_quantity: Number(item.ordered_quantity || 0),
        remaining_quantity: Number(item.remaining_quantity || 0),
      })) as PurchaseInFormItem[];
    if (tableData.value.length === 0) {
      ElMessage.warning('该采购单已无剩余可入数量');
    }
  } catch (error) {
    console.error('带入采购订单明细失败', error);
    ElMessage.error('带入采购订单明细失败');
  }
}

async function decoratePurchaseOrderItems(orderId: string, items: PurchaseInFormItem[]) {
  try {
    const fulfillment = await getPurchaseOrderFulfillmentApi(orderId, {
      exclude_purchase_in_id: formData.value?.id,
    });
    const remainMap = new Map(
      (fulfillment.items || []).map((item) => [
        item.purchase_order_item_id,
        {
          ordered: Number(item.ordered_quantity || 0),
          remaining: Number(item.remaining_quantity || 0),
        },
      ]),
    );
    const goodsRemainMap = new Map<string, { ordered: number; remaining: number }>();
    (fulfillment.items || []).forEach((item) => {
      const prev = goodsRemainMap.get(item.goods_id) || { ordered: 0, remaining: 0 };
      goodsRemainMap.set(item.goods_id, {
        ordered: prev.ordered + Number(item.ordered_quantity || 0),
        remaining: prev.remaining + Number(item.remaining_quantity || 0),
      });
    });

    tableData.value = items.map((item) => {
      const byLine = item.purchase_order_item_id
        ? remainMap.get(item.purchase_order_item_id)
        : undefined;
      const byGoods = goodsRemainMap.get(item.goods_id);
      const sourceQuantity = byLine?.ordered ?? byGoods?.ordered ?? Number(item.quantity || 0);
      const remainingQuantity = byLine?.remaining ?? byGoods?.remaining ?? Number(item.quantity || 0);
      return {
        ...item,
        source_quantity: sourceQuantity,
        remaining_quantity: remainingQuantity,
      };
    });
  } catch (error) {
    console.error('计算剩余可入数量失败', error);
  }
}

function isBatchManaged(goodsId?: string) {
  if (!goodsId) return false;
  const goods = goodsOptions.value.find((item) => item.value === goodsId);
  return !!goods?.enable_batch_control;
}

function addGoods(goods: any) {
  const exists = !goods.enable_batch_control && tableData.value.some((item) => item.goods_id === goods.id);
  if (exists) return;

  tableData.value.push({
    goods_id: goods.id,
    goods_name: goods.name,
    goods_number: goods.number,
    goods_spec: goods.specification || goods.spec,
    goods_specification: goods.specification || goods.spec,
    batch_number: '',
    supplier_batch_no: '',
    production_date: '',
    expiration_date: '',
    unit_id: goods.unit_id,
    unit_name: goods.unit_name,
    quantity: 1,
    price: goods.purchase_price || 0,
    discount_rate: 0,
    tax_profile_id: goods.input_tax_id || '',
    tax_rate: Number(goods.input_tax_rate) || 0,
    price_includes_tax: !!goods.input_price_includes_tax,
  } as any);
}

function removeGoods(index: number) {
  tableData.value.splice(index, 1);
}

function calculateTotal(item: PurchaseInItem) {
  const amount = taxedLineAmount(item.quantity, item.price, item as any);
  item.total_amount = Number(amount.toFixed(2));
  return item.total_amount;
}

const totalAmount = computed(() => {
  return tableData.value.reduce((sum, item) => sum + (item.total_amount || 0), 0);
});

defineExpose({ open });
</script>

<template>
  <ZqDialog
    v-model="visible"
    :title="getTitle"
    :confirm-loading="confirmLoading"
    width="960px"
    @confirm="onSubmit"
  >
    <Form class="mx-4" />
    <template #footer-left>
      <ElButton type="primary" @click="resetForm">重置</ElButton>
    </template>

    <div class="mx-4 mb-4">
      <div class="mb-2 flex items-center justify-between">
        <h4 class="font-medium">入库明细</h4>
      </div>

      <table class="w-full border-collapse border">
        <thead>
          <tr class="bg-gray-100">
            <th class="border p-2 w-10">序号</th>
            <th class="border p-2">商品编号</th>
            <th class="border p-2">商品名称</th>
            <th class="border p-2">规格</th>
            <th class="border p-2 w-48">批次信息</th>
            <th class="border p-2 w-20">单位</th>
            <th class="border p-2 w-24">源单数量</th>
            <th class="border p-2 w-24">可入数量</th>
            <th class="border p-2 w-24">本次数量</th>
            <th class="border p-2 w-24">单价</th>
            <th class="border p-2 w-20">税率%</th>
            <th class="border p-2 w-24">金额</th>
            <th class="border p-2 w-16">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in tableData" :key="index">
            <td class="border p-2 text-center">{{ index + 1 }}</td>
            <td class="border p-2">{{ item.goods_number }}</td>
            <td class="border p-2">{{ item.goods_name }}</td>
            <td class="border p-2">{{ item.goods_specification || item.goods_spec || '-' }}</td>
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
            <td class="border p-2">{{ item.unit_name }}</td>
            <td class="border p-2 text-right">{{ item.source_quantity ?? '-' }}</td>
            <td class="border p-2 text-right">{{ item.remaining_quantity ?? '-' }}</td>
            <td class="border p-2">
              <input
                v-model.number="item.quantity"
                type="number"
                class="w-full rounded border px-2 py-1"
                @change="calculateTotal(item)"
              />
            </td>
            <td class="border p-2">
              <input
                v-model.number="item.price"
                type="number"
                class="w-full rounded border px-2 py-1"
                @change="calculateTotal(item)"
              />
            </td>
            <td class="border p-2">
              <ErpTaxRateSelect
                v-model="item.tax_profile_id"
                @change="(tax) => { applyTaxProfile(item, tax, 'price'); calculateTotal(item); }"
              />
            </td>
            <td class="border p-2 text-right">{{ calculateTotal(item) }}</td>
            <td class="border p-2">
              <ElButton type="danger" link size="small" @click="removeGoods(index)">移除</ElButton>
            </td>
          </tr>
          <tr v-if="tableData.length === 0">
            <td colspan="13" class="border p-4 text-center text-gray-400">暂无数据</td>
          </tr>
        </tbody>
      </table>

      <div class="mt-4 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div class="rounded-lg border border-[var(--el-border-color-lighter)] bg-[var(--el-fill-color-lighter)] px-4 py-3">
          <div class="text-xs text-[var(--el-text-color-secondary)]">采购入库总金额</div>
          <div class="mt-1 text-[22px] font-semibold text-[var(--el-color-warning)]">
            {{ totalAmount.toFixed(2) }}
          </div>
          <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">
            已录入 {{ tableData.length }} 条商品明细
          </div>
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

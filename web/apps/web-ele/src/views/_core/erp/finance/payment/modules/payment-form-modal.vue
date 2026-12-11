<script lang="ts" setup>
import type { VbenFormSchema } from '#/adapter/form';
import type { Payment, PaymentItem } from '#/api/core/finance';

import { computed, ref } from 'vue';

import { ZqDialog } from '#/components/zq-dialog';

import { ElButton, ElInput, ElMessage, ElOption, ElSelect, ElTag } from 'element-plus';

import { useVbenForm, z } from '#/adapter/form';

import {
  createPaymentApi,
  getPaymentDetailApi,
  getPaymentNumberApi,
  updatePaymentApi,
} from '#/api/core/finance';
import { getPurchaseInDetailApi, getPurchaseInListApi } from '#/api/core/erp-purchase';
import {
  getAllAccountApi,
  getAllChargeItemApi,
  getAllSupplierApi,
} from '#/api/core/erp-base';
import {
  getBusinessProjectsAllApi,
  mapBusinessProjectsToSelectOptions,
} from '#/api/core/erp-project';
import type { PaymentWriteOffPrefill } from '#/utils/erp-writeoff';

defineOptions({ name: 'PaymentFormModal' });

/** 贸易一体：入库核销 / 期初 / 预付（无来源） */
type PaymentSourceMode = 'purchase_in' | 'opening' | 'advance';

type PaymentItemRow = PaymentItem & {
  source_mode?: PaymentSourceMode;
};

interface DocumentOption {
  label: string;
  remainingAmount: number;
  supplierId?: string;
  value: string;
  number: string;
}

const SOURCE_MODE_OPTIONS: Array<{ label: string; value: PaymentSourceMode }> = [
  { label: '采购入库单', value: 'purchase_in' },
  { label: '期初往来', value: 'opening' },
  { label: '预付款', value: 'advance' },
];

const emit = defineEmits(['success']);

const formData = ref<Payment>();
const visible = ref(false);
const confirmLoading = ref(false);
const currentSupplierId = ref('');
const suppressSupplierReset = ref(false);

const supplierOptions = ref<any[]>([]);
const accountOptions = ref<any[]>([]);
const chargeItemOptions = ref<any[]>([]);
const projectOptions = ref<any[]>([]);
const projectNameById = ref<Record<string, string>>({});
const purchaseInOptions = ref<DocumentOption[]>([]);
const tableData = ref<PaymentItemRow[]>([]);

function onProjectChange(id?: string) {
  formApi.setFieldValue('project_name', id ? projectNameById.value[id] || '' : '');
}

const filteredPurchaseInOptions = computed(() =>
  purchaseInOptions.value.filter(
    (item) => !currentSupplierId.value || item.supplierId === currentSupplierId.value,
  ),
);

function formatMoney(value?: number) {
  return Number(value || 0).toFixed(2);
}

function buildOrderOptionLabel(number: string, remainingAmount: number) {
  return `${number} / 待付 ${formatMoney(remainingAmount)}`;
}

function getFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'number',
      label: '付款单号',
      rules: z.string().min(1, '请输入付款单号'),
    },
    {
      component: 'Select',
      componentProps: {
        options: supplierOptions.value,
        onChange: handleSupplierChange,
      },
      fieldName: 'supplier_id',
      label: '供应商',
      rules: z.string().min(1, '请选择供应商'),
    },
    {
      component: 'Select',
      componentProps: {
        options: accountOptions.value,
      },
      fieldName: 'account_id',
      label: '付款账户',
      rules: z.string().min(1, '请选择付款账户'),
    },
    {
      component: 'Select',
      componentProps: {
        options: chargeItemOptions.value,
        clearable: true,
      },
      fieldName: 'charge_item_id',
      label: '付款项目',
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
      fieldName: 'payment_date',
      label: '付款日期',
      defaultValue: new Date().toISOString().split('T')[0],
      rules: z.string().min(1, '请选择付款日期'),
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

const getTitle = computed(() => (formData.value?.id ? '编辑付款单' : '新建付款单'));

function mapDocumentOptions<
  T extends {
    supplier_id?: string;
    id: string;
    number: string;
    total_amount?: number;
    paid_amount?: number;
    open_amount?: number;
    return_credit_amount?: number;
  },
>(items: T[]) {
  return items.map((item) => {
    const remainingAmount =
      item.open_amount != null
        ? Math.max(Number(item.open_amount || 0), 0)
        : Math.max(
            Number(item.total_amount || 0) -
              Number(item.paid_amount || 0) -
              Number(item.return_credit_amount || 0),
            0,
          );
    return {
      label: buildOrderOptionLabel(item.number, remainingAmount),
      remainingAmount,
      supplierId: item.supplier_id,
      value: item.id,
      number: item.number,
    };
  });
}

async function loadOptions() {
  const [suppliers, accounts, chargeItems, purchaseIns, projects] = await Promise.all([
    getAllSupplierApi(),
    getAllAccountApi(),
    getAllChargeItemApi(),
    getPurchaseInListApi({ page: 1, pageSize: 200 }),
    getBusinessProjectsAllApi().catch(() => []),
  ]);

  const supplierOpts = suppliers.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  const accountOpts = accounts.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  const chargeItemOpts = chargeItems.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  const mapped = mapBusinessProjectsToSelectOptions(
    Array.isArray(projects) ? projects : [],
  );
  projectOptions.value = mapped.options;
  projectNameById.value = mapped.nameById;

  supplierOptions.value = supplierOpts;
  accountOptions.value = accountOpts;
  chargeItemOptions.value = chargeItemOpts;
  purchaseInOptions.value = mapDocumentOptions(
    (purchaseIns.items || []).filter((item) => item.status !== 'cancelled'),
  ).filter(
    (item) =>
      item.remainingAmount > 0 ||
      tableData.value.some((row) => row.purchase_in_id === item.value),
  );

  formApi.updateSchema([
    {
      fieldName: 'supplier_id',
      componentProps: {
        options: supplierOpts,
        onChange: handleSupplierChange,
      },
    },
    { fieldName: 'account_id', componentProps: { options: accountOpts } },
    {
      fieldName: 'charge_item_id',
      componentProps: { options: chargeItemOpts, clearable: true },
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

function resetRowSource(row: PaymentItemRow) {
  row.purchase_order_id = undefined;
  row.purchase_order_number = '';
  row.purchase_in_id = undefined;
  row.purchase_in_number = '';
  row.amount = 0;
}

function resolveSourceMode(item: PaymentItemRow): PaymentSourceMode {
  if (item.source_mode) return item.source_mode;
  if (
    item.settle_type === 'opening' ||
    item.settle_type === 'advance' ||
    item.settle_type === 'purchase_in'
  ) {
    return item.settle_type;
  }
  if (item.purchase_in_id) return 'purchase_in';
  return 'advance';
}

function createEmptyRow(mode: PaymentSourceMode = 'purchase_in'): PaymentItemRow {
  return {
    source_mode: mode,
    settle_type: mode,
    amount: 0,
    purchase_in_number: '',
    remark: mode === 'opening' ? '期初往来' : mode === 'advance' ? '预付款' : '',
  };
}

function resetForm() {
  formApi.resetForm();
  currentSupplierId.value = '';
  tableData.value = [];
}

async function onSubmit() {
  const { valid } = await formApi.validate();
  if (!valid) return;

  if (tableData.value.length === 0) {
    ElMessage.warning('请至少添加一条付款明细');
    return;
  }

  if (tableData.value.some((item) => Number(item.amount || 0) <= 0)) {
    ElMessage.warning('请填写正确的付款金额');
    return;
  }

  const missingSource = tableData.value.find((item) => {
    const mode = resolveSourceMode(item);
    if (mode === 'opening' || mode === 'advance') return false;
    return !item.purchase_in_id;
  });
  if (missingSource) {
    ElMessage.warning('请选择采购入库单，或改为期初/预付');
    return;
  }

  const exceeded = tableData.value.find((item) => {
    if (resolveSourceMode(item) !== 'purchase_in' || !item.purchase_in_id) return false;
    const option = purchaseInOptions.value.find((row) => row.value === item.purchase_in_id);
    if (!option) return false;
    return Number(item.amount || 0) > Number(option.remainingAmount || 0) + 0.0001;
  });
  if (exceeded) {
    ElMessage.warning('付款金额不能超过入库单待付余额');
    return;
  }

  confirmLoading.value = true;
  const data = await formApi.getValues();

  try {
    const submitData = {
      ...data,
      items: tableData.value.map((item) => {
        const mode = resolveSourceMode(item);
        return {
          purchase_in_id: mode === 'purchase_in' ? item.purchase_in_id : undefined,
          purchase_in_number: mode === 'purchase_in' ? item.purchase_in_number : undefined,
          settle_type: mode,
          amount: item.amount,
          remark: item.remark,
        };
      }),
    };

    await (formData.value?.id
      ? updatePaymentApi(formData.value.id, submitData as any)
      : createPaymentApi(submitData as any));

    visible.value = false;
    emit('success');
  } finally {
    confirmLoading.value = false;
  }
}

async function ensurePurchaseInOption(purchaseInId: string) {
  if (purchaseInOptions.value.some((item) => item.value === purchaseInId)) {
    return;
  }
  const detail = await getPurchaseInDetailApi(purchaseInId);
  const remainingAmount =
    (detail as any).open_amount != null
      ? Math.max(Number((detail as any).open_amount || 0), 0)
      : Math.max(
          Number(detail.total_amount || 0) -
            Number(detail.paid_amount || 0) -
            Number((detail as any).return_credit_amount || 0),
          0,
        );
  purchaseInOptions.value.push({
    label: buildOrderOptionLabel(detail.number, remainingAmount),
    remainingAmount,
    supplierId: detail.supplier_id,
    value: detail.id,
    number: detail.number,
  });
}

async function open(data?: Payment) {
  visible.value = true;

  if (data?.id) {
    const detail = await getPaymentDetailApi(data.id);
    formData.value = detail;
    suppressSupplierReset.value = true;
    currentSupplierId.value = detail.supplier_id;
    tableData.value = (detail.items || []).map((item) => ({
      ...item,
      source_mode: resolveSourceMode(item),
    }));
    await loadOptions();
    formApi.setValues(detail);
    suppressSupplierReset.value = false;
  } else {
    formData.value = undefined;
    resetForm();
    await loadOptions();
    await generateNumber();
  }
}

async function openForWriteOff(prefill: PaymentWriteOffPrefill) {
  visible.value = true;
  formData.value = undefined;
  resetForm();
  suppressSupplierReset.value = true;
  currentSupplierId.value = prefill.supplierId;

  await loadOptions();
  await generateNumber();
  formApi.setFieldValue('supplier_id', prefill.supplierId);
  if (prefill.remark) {
    formApi.setFieldValue('remark', prefill.remark);
  }

  if (prefill.purchaseInId) {
    await ensurePurchaseInOption(prefill.purchaseInId);
    const option = purchaseInOptions.value.find((item) => item.value === prefill.purchaseInId);
    tableData.value.push({
      source_mode: 'purchase_in',
      settle_type: 'purchase_in',
      purchase_in_id: prefill.purchaseInId,
      purchase_in_number: prefill.purchaseInNumber || option?.number || '',
      amount: Number(prefill.amount ?? option?.remainingAmount ?? 0),
      remark: prefill.remark,
    });
  } else if (prefill.settleType === 'opening' && Number(prefill.amount || 0) > 0) {
    tableData.value.push({
      source_mode: 'opening',
      settle_type: 'opening',
      amount: Number(prefill.amount),
      remark: prefill.remark || '期初往来',
    });
  } else if (prefill.settleType === 'advance' && Number(prefill.amount || 0) > 0) {
    tableData.value.push({
      source_mode: 'advance',
      settle_type: 'advance',
      amount: Number(prefill.amount),
      remark: prefill.remark || '预付款',
    });
  }

  suppressSupplierReset.value = false;
}

async function generateNumber() {
  try {
    const res = await getPaymentNumberApi();
    formApi.setFieldValue('number', res.number);
  } catch {
    console.error('生成付款单号失败');
  }
}

function addItem(mode: PaymentSourceMode = 'purchase_in') {
  tableData.value.push(createEmptyRow(mode));
}

function removeItem(index: number) {
  tableData.value.splice(index, 1);
}

function handleSupplierChange(value?: string) {
  currentSupplierId.value = value || '';
  if (suppressSupplierReset.value || tableData.value.length === 0) return;

  tableData.value.forEach((item) => {
    if (resolveSourceMode(item) === 'purchase_in') {
      resetRowSource(item);
    }
  });
}

function handleSourceModeChange(index: number, mode?: PaymentSourceMode) {
  const row = tableData.value[index];
  if (!row) return;
  const nextMode = mode || 'purchase_in';
  row.source_mode = nextMode;
  row.settle_type = nextMode;
  resetRowSource(row);
  if (nextMode === 'opening') {
    row.remark = row.remark || '期初往来';
  } else if (nextMode === 'advance') {
    row.remark = row.remark || '预付款';
  } else if (row.remark === '期初往来' || row.remark === '预付款' || row.remark === '期初欠款') {
    row.remark = '';
  }
}

function hasDuplicateSource(index: number, value: string) {
  return tableData.value.some(
    (item, itemIndex) => itemIndex !== index && item.purchase_in_id === value,
  );
}

function handlePurchaseInChange(index: number, value?: string) {
  const row = tableData.value[index];
  if (!row) return;

  if (!value) {
    row.purchase_in_id = undefined;
    row.purchase_in_number = '';
    return;
  }

  if (hasDuplicateSource(index, value)) {
    ElMessage.warning('该采购入库单已添加');
    row.purchase_in_id = undefined;
    row.purchase_in_number = '';
    return;
  }

  const option = purchaseInOptions.value.find((item) => item.value === value);
  if (!option) return;

  row.source_mode = 'purchase_in';
  row.settle_type = 'purchase_in';
  row.purchase_in_id = option.value;
  row.purchase_in_number = option.number;
  row.amount = option.remainingAmount;
}

const totalAmount = computed(() =>
  tableData.value.reduce((sum, item) => sum + Number(item.amount || 0), 0),
);

defineExpose({ open, openForWriteOff });
</script>

<template>
  <ZqDialog
    v-model="visible"
    :title="getTitle"
    :confirm-loading="confirmLoading"
    width="1040px"
    @confirm="onSubmit"
  >
    <Form class="mx-4" />
    <template #footer-left>
      <ElButton type="primary" @click="resetForm">重置</ElButton>
    </template>

    <div class="mx-4 mb-4">
      <div class="mb-2 flex items-center justify-between gap-2">
        <div>
          <h4 class="font-medium">付款明细</h4>
          <p class="mt-1 text-xs text-gray-500">
            入库核销应付；无单据选「预付款」入预付池；冲期初选「期初往来」
          </p>
        </div>
        <div class="flex items-center gap-2">
          <ElButton size="small" @click="addItem('opening')">期初</ElButton>
          <ElButton size="small" @click="addItem('advance')">预付</ElButton>
          <ElButton type="primary" size="small" @click="addItem('purchase_in')">
            入库核销
          </ElButton>
        </div>
      </div>

      <table class="w-full border-collapse border">
        <thead>
          <tr class="bg-gray-100">
            <th class="border p-2 w-10">序号</th>
            <th class="border p-2 w-36">结算类型</th>
            <th class="border p-2">来源单据</th>
            <th class="border p-2 w-28">付款金额</th>
            <th class="border p-2">备注</th>
            <th class="border p-2 w-16">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in tableData" :key="index">
            <td class="border p-2 text-center">{{ index + 1 }}</td>
            <td class="border p-2">
              <ElSelect
                :model-value="resolveSourceMode(item)"
                style="width: 100%"
                @change="(value) => handleSourceModeChange(index, value)"
              >
                <ElOption
                  v-for="option in SOURCE_MODE_OPTIONS"
                  :key="option.value"
                  :label="option.label"
                  :value="option.value"
                />
              </ElSelect>
            </td>
            <td class="border p-2">
              <ElTag v-if="resolveSourceMode(item) === 'opening'" type="warning">期初往来</ElTag>
              <ElTag v-else-if="resolveSourceMode(item) === 'advance'" type="success">
                预付（无来源）
              </ElTag>
              <ElSelect
                v-else
                v-model="item.purchase_in_id"
                clearable
                filterable
                placeholder="选择采购入库单"
                style="width: 100%"
                @change="(value) => handlePurchaseInChange(index, value)"
              >
                <ElOption
                  v-for="option in filteredPurchaseInOptions"
                  :key="option.value"
                  :label="option.label"
                  :value="option.value"
                />
              </ElSelect>
            </td>
            <td class="border p-2">
              <ElInput v-model.number="item.amount" type="number" placeholder="金额" />
            </td>
            <td class="border p-2">
              <ElInput v-model="item.remark" placeholder="备注" />
            </td>
            <td class="border p-2">
              <ElButton type="danger" link size="small" @click="removeItem(index)">移除</ElButton>
            </td>
          </tr>
          <tr v-if="tableData.length === 0">
            <td colspan="6" class="border p-4 text-center text-gray-400">暂无数据</td>
          </tr>
        </tbody>
      </table>

      <div class="mt-2 text-right">
        <span class="font-medium">付款总额：</span>
        <span class="ml-2 text-lg text-red-600">{{ totalAmount.toFixed(2) }}</span>
      </div>
    </div>
  </ZqDialog>
</template>

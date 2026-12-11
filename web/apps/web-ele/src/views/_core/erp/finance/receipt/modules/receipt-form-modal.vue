<script lang="ts" setup>
import type { VbenFormSchema } from '#/adapter/form';
import type { Receipt, ReceiptItem } from '#/api/core/finance';

import { computed, ref } from 'vue';

import { ZqDialog } from '#/components/zq-dialog';

import { ElButton, ElInput, ElMessage, ElOption, ElSelect, ElTag } from 'element-plus';

import { useVbenForm, z } from '#/adapter/form';

import {
  createReceiptApi,
  getReceiptDetailApi,
  getReceiptNumberApi,
  updateReceiptApi,
} from '#/api/core/finance';
import {
  getAllAccountApi,
  getAllChargeItemApi,
  getAllClientApi,
} from '#/api/core/erp-base';
import { getSalesOutDetailApi, getSalesOutListApi } from '#/api/core/sales';
import {
  getBusinessProjectsAllApi,
  mapBusinessProjectsToSelectOptions,
} from '#/api/core/erp-project';
import type { ReceiptWriteOffPrefill } from '#/utils/erp-writeoff';

defineOptions({ name: 'ReceiptFormModal' });

/** 贸易一体：出库核销 / 期初 / 预收（无来源） */
type ReceiptSourceMode = 'sales_out' | 'opening' | 'advance';

type ReceiptItemRow = ReceiptItem & {
  source_mode?: ReceiptSourceMode;
};

interface DocumentOption {
  clientId?: string;
  label: string;
  number: string;
  remainingAmount: number;
  value: string;
}

const SOURCE_MODE_OPTIONS: Array<{ label: string; value: ReceiptSourceMode }> = [
  { label: '销售出库单', value: 'sales_out' },
  { label: '期初往来', value: 'opening' },
  { label: '预收款', value: 'advance' },
];

const emit = defineEmits(['success']);

const formData = ref<Receipt>();
const visible = ref(false);
const confirmLoading = ref(false);
const currentClientId = ref('');
const suppressClientReset = ref(false);

const clientOptions = ref<any[]>([]);
const accountOptions = ref<any[]>([]);
const chargeItemOptions = ref<any[]>([]);
const projectOptions = ref<any[]>([]);
const projectNameById = ref<Record<string, string>>({});
const salesOutOptions = ref<DocumentOption[]>([]);
const tableData = ref<ReceiptItemRow[]>([]);

function onProjectChange(id?: string) {
  formApi.setFieldValue('project_name', id ? projectNameById.value[id] || '' : '');
}

const filteredSalesOutOptions = computed(() =>
  salesOutOptions.value.filter(
    (item) => !currentClientId.value || item.clientId === currentClientId.value,
  ),
);

function formatMoney(value?: number) {
  return Number(value || 0).toFixed(2);
}

function buildOrderOptionLabel(number: string, remainingAmount: number) {
  return `${number} / 待收 ${formatMoney(remainingAmount)}`;
}

function getFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'number',
      label: '收款单号',
      rules: z.string().min(1, '请输入收款单号'),
    },
    {
      component: 'Select',
      componentProps: {
        options: clientOptions.value,
        onChange: handleClientChange,
      },
      fieldName: 'client_id',
      label: '客户',
      rules: z.string().min(1, '请选择客户'),
    },
    {
      component: 'Select',
      componentProps: {
        options: accountOptions.value,
      },
      fieldName: 'account_id',
      label: '收款账户',
      rules: z.string().min(1, '请选择收款账户'),
    },
    {
      component: 'Select',
      componentProps: {
        options: chargeItemOptions.value,
        clearable: true,
      },
      fieldName: 'charge_item_id',
      label: '收款项目',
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
      fieldName: 'receipt_date',
      label: '收款日期',
      defaultValue: new Date().toISOString().split('T')[0],
      rules: z.string().min(1, '请选择收款日期'),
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

const getTitle = computed(() => (formData.value?.id ? '编辑收款单' : '新建收款单'));

function mapDocumentOptions<
  T extends {
    client_id?: string;
    id: string;
    number: string;
    total_amount?: number;
    received_amount?: number;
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
              Number(item.received_amount || 0) -
              Number(item.return_credit_amount || 0),
            0,
          );
    return {
      clientId: item.client_id,
      label: buildOrderOptionLabel(item.number, remainingAmount),
      number: item.number,
      remainingAmount,
      value: item.id,
    };
  });
}

async function loadOptions() {
  const [clients, accounts, chargeItems, salesOuts, projects] = await Promise.all([
    getAllClientApi(),
    getAllAccountApi(),
    getAllChargeItemApi(),
    getSalesOutListApi({ page: 1, pageSize: 200 }),
    getBusinessProjectsAllApi().catch(() => []),
  ]);

  const clientOpts = clients.map((item: any) => ({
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

  clientOptions.value = clientOpts;
  accountOptions.value = accountOpts;
  chargeItemOptions.value = chargeItemOpts;
  salesOutOptions.value = mapDocumentOptions(
    (salesOuts.items || []).filter((item) => item.status !== 'cancelled'),
  ).filter(
    (item) =>
      item.remainingAmount > 0 ||
      tableData.value.some((row) => row.sales_out_id === item.value),
  );

  formApi.updateSchema([
    {
      fieldName: 'client_id',
      componentProps: {
        options: clientOpts,
        onChange: handleClientChange,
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

function resetRowSource(row: ReceiptItemRow) {
  row.sales_order_id = undefined;
  row.sales_order_number = '';
  row.sales_out_id = undefined;
  row.sales_out_number = '';
  row.amount = 0;
}

function resolveSourceMode(item: ReceiptItemRow): ReceiptSourceMode {
  if (item.source_mode) return item.source_mode;
  if (item.settle_type === 'opening' || item.settle_type === 'advance' || item.settle_type === 'sales_out') {
    return item.settle_type;
  }
  if (item.sales_out_id) return 'sales_out';
  return 'advance';
}

function createEmptyRow(mode: ReceiptSourceMode = 'sales_out'): ReceiptItemRow {
  return {
    source_mode: mode,
    settle_type: mode,
    amount: 0,
    sales_out_number: '',
    remark: mode === 'opening' ? '期初往来' : mode === 'advance' ? '预收款' : '',
  };
}

function resetForm() {
  formApi.resetForm();
  currentClientId.value = '';
  tableData.value = [];
}

async function onSubmit() {
  const { valid } = await formApi.validate();
  if (!valid) return;

  if (tableData.value.length === 0) {
    ElMessage.warning('请至少添加一条收款明细');
    return;
  }

  if (tableData.value.some((item) => Number(item.amount || 0) <= 0)) {
    ElMessage.warning('请填写正确的收款金额');
    return;
  }

  const missingSource = tableData.value.find((item) => {
    const mode = resolveSourceMode(item);
    if (mode === 'opening' || mode === 'advance') return false;
    return !item.sales_out_id;
  });
  if (missingSource) {
    ElMessage.warning('请选择销售出库单，或改为期初/预收');
    return;
  }

  const exceeded = tableData.value.find((item) => {
    if (resolveSourceMode(item) !== 'sales_out' || !item.sales_out_id) return false;
    const option = salesOutOptions.value.find((row) => row.value === item.sales_out_id);
    if (!option) return false;
    return Number(item.amount || 0) > Number(option.remainingAmount || 0) + 0.0001;
  });
  if (exceeded) {
    ElMessage.warning('收款金额不能超过出库单待收余额');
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
          sales_out_id: mode === 'sales_out' ? item.sales_out_id : undefined,
          sales_out_number: mode === 'sales_out' ? item.sales_out_number : undefined,
          settle_type: mode,
          amount: item.amount,
          remark: item.remark,
        };
      }),
    };

    await (formData.value?.id
      ? updateReceiptApi(formData.value.id, submitData as any)
      : createReceiptApi(submitData as any));

    visible.value = false;
    emit('success');
  } finally {
    confirmLoading.value = false;
  }
}

async function ensureSalesOutOption(salesOutId: string) {
  if (salesOutOptions.value.some((item) => item.value === salesOutId)) {
    return;
  }
  const detail = await getSalesOutDetailApi(salesOutId);
  const remainingAmount =
    (detail as any).open_amount != null
      ? Math.max(Number((detail as any).open_amount || 0), 0)
      : Math.max(
          Number(detail.total_amount || 0) -
            Number(detail.received_amount || 0) -
            Number((detail as any).return_credit_amount || 0),
          0,
        );
  salesOutOptions.value.push({
    clientId: detail.client_id,
    label: buildOrderOptionLabel(detail.number, remainingAmount),
    number: detail.number,
    remainingAmount,
    value: detail.id,
  });
}

async function open(data?: Receipt) {
  visible.value = true;

  if (data?.id) {
    const detail = await getReceiptDetailApi(data.id);
    formData.value = detail;
    suppressClientReset.value = true;
    currentClientId.value = detail.client_id;
    tableData.value = (detail.items || []).map((item) => ({
      ...item,
      source_mode: resolveSourceMode(item),
    }));
    await loadOptions();
    formApi.setValues(detail);
    suppressClientReset.value = false;
  } else {
    formData.value = undefined;
    resetForm();
    await loadOptions();
    await generateNumber();
  }
}

async function openForWriteOff(prefill: ReceiptWriteOffPrefill) {
  visible.value = true;
  formData.value = undefined;
  resetForm();
  suppressClientReset.value = true;
  currentClientId.value = prefill.clientId;

  await loadOptions();
  await generateNumber();
  formApi.setFieldValue('client_id', prefill.clientId);
  if (prefill.remark) {
    formApi.setFieldValue('remark', prefill.remark);
  }

  if (prefill.salesOutId) {
    await ensureSalesOutOption(prefill.salesOutId);
    const option = salesOutOptions.value.find((item) => item.value === prefill.salesOutId);
    tableData.value.push({
      source_mode: 'sales_out',
      settle_type: 'sales_out',
      sales_out_id: prefill.salesOutId,
      sales_out_number: prefill.salesOutNumber || option?.number || '',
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
      remark: prefill.remark || '预收款',
    });
  }

  suppressClientReset.value = false;
}

async function generateNumber() {
  try {
    const res = await getReceiptNumberApi();
    formApi.setFieldValue('number', res.number);
  } catch {
    console.error('生成收款单号失败');
  }
}

function addItem(mode: ReceiptSourceMode = 'sales_out') {
  tableData.value.push(createEmptyRow(mode));
}

function removeItem(index: number) {
  tableData.value.splice(index, 1);
}

function handleClientChange(value?: string) {
  currentClientId.value = value || '';
  if (suppressClientReset.value || tableData.value.length === 0) return;

  tableData.value.forEach((item) => {
    if (resolveSourceMode(item) === 'sales_out') {
      resetRowSource(item);
    }
  });
}

function handleSourceModeChange(index: number, mode?: ReceiptSourceMode) {
  const row = tableData.value[index];
  if (!row) return;
  const nextMode = mode || 'sales_out';
  row.source_mode = nextMode;
  row.settle_type = nextMode;
  resetRowSource(row);
  if (nextMode === 'opening') {
    row.remark = row.remark || '期初往来';
  } else if (nextMode === 'advance') {
    row.remark = row.remark || '预收款';
  } else if (row.remark === '期初往来' || row.remark === '预收款' || row.remark === '期初欠款') {
    row.remark = '';
  }
}

function hasDuplicateSource(index: number, value: string) {
  return tableData.value.some(
    (item, itemIndex) => itemIndex !== index && item.sales_out_id === value,
  );
}

function handleSalesOutChange(index: number, value?: string) {
  const row = tableData.value[index];
  if (!row) return;

  if (!value) {
    row.sales_out_id = undefined;
    row.sales_out_number = '';
    return;
  }

  if (hasDuplicateSource(index, value)) {
    ElMessage.warning('该销售出库单已添加');
    row.sales_out_id = undefined;
    row.sales_out_number = '';
    return;
  }

  const option = salesOutOptions.value.find((item) => item.value === value);
  if (!option) return;

  row.source_mode = 'sales_out';
  row.settle_type = 'sales_out';
  row.sales_out_id = option.value;
  row.sales_out_number = option.number;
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
          <h4 class="font-medium">收款明细</h4>
          <p class="mt-1 text-xs text-gray-500">
            出库核销应收；无单据选「预收款」入预收池；冲期初选「期初往来」
          </p>
        </div>
        <div class="flex items-center gap-2">
          <ElButton size="small" @click="addItem('opening')">期初</ElButton>
          <ElButton size="small" @click="addItem('advance')">预收</ElButton>
          <ElButton type="primary" size="small" @click="addItem('sales_out')">出库核销</ElButton>
        </div>
      </div>

      <table class="w-full border-collapse border">
        <thead>
          <tr class="bg-gray-100">
            <th class="border p-2 w-10">序号</th>
            <th class="border p-2 w-36">结算类型</th>
            <th class="border p-2">来源单据</th>
            <th class="border p-2 w-28">收款金额</th>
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
                预收（无来源）
              </ElTag>
              <ElSelect
                v-else
                v-model="item.sales_out_id"
                clearable
                filterable
                placeholder="选择销售出库单"
                style="width: 100%"
                @change="(value) => handleSalesOutChange(index, value)"
              >
                <ElOption
                  v-for="option in filteredSalesOutOptions"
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
        <span class="font-medium">收款总额：</span>
        <span class="ml-2 text-lg text-red-600">{{ totalAmount.toFixed(2) }}</span>
      </div>
    </div>
  </ZqDialog>
</template>

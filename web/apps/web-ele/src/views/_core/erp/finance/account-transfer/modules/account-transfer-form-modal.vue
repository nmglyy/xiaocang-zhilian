<script lang="ts" setup>
import type { VbenFormSchema } from '#/adapter/form';
import type { AccountTransfer } from '#/api/core/finance';

import { computed, ref } from 'vue';

import { ZqDialog } from '#/components/zq-dialog';

import { ElButton, ElMessage } from 'element-plus';

import { useVbenForm, z } from '#/adapter/form';

import {
  createAccountTransferApi,
  getAccountTransferNumberApi,
} from '#/api/core/finance';
import { getAllAccountApi } from '#/api/core/erp-base';

const emit = defineEmits(['success']);

const formData = ref<AccountTransfer>();
const visible = ref(false);
const confirmLoading = ref(false);

const accountOptions = ref<any[]>([]);

function getFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'number',
      label: '转账单号',
      rules: z.string().min(1, '请输入转账单号'),
    },
    {
      component: 'Select',
      componentProps: {
        options: accountOptions.value,
      },
      fieldName: 'out_account_id',
      label: '转出账户',
      rules: z.string().min(1, '请选择转出账户'),
    },
    {
      component: 'Select',
      componentProps: {
        options: accountOptions.value,
      },
      fieldName: 'in_account_id',
      label: '转入账户',
      rules: z.string().min(1, '请选择转入账户'),
    },
    {
      component: 'DatePicker',
      componentProps: {
        type: 'date',
        valueFormat: 'YYYY-MM-DD',
        class: 'w-full',
      },
      fieldName: 'transfer_date',
      label: '转账日期',
      defaultValue: new Date().toISOString().split('T')[0],
      rules: z.string().min(1, '请选择转账日期'),
    },
    {
      component: 'Input',
      fieldName: 'transfer_amount',
      label: '转账金额',
      componentProps: {
        type: 'number',
        min: 0,
        precision: 2,
      },
      rules: z.number().min(0.01, '请输入转账金额'),
    },
    {
      component: 'Input',
      fieldName: 'service_charge',
      label: '手续费',
      componentProps: {
        type: 'number',
        min: 0,
        precision: 2,
      },
      rules: z.number().min(0, '手续费必须大于等于0'),
      defaultValue: 0,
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
  return formData.value?.id ? '编辑账户转账' : '新建账户转账';
});

async function loadOptions() {
  const accounts = await getAllAccountApi();
  accountOptions.value = accounts.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  formApi.updateSchema([
    {
      fieldName: 'out_account_id',
      componentProps: {
        options: accountOptions.value,
      },
    },
    {
      fieldName: 'in_account_id',
      componentProps: {
        options: accountOptions.value,
      },
    },
  ]);
}

function resetForm() {
  formApi.resetForm();
}

async function onSubmit() {
  const { valid } = await formApi.validate();
  if (!valid) return;

  const values = await formApi.getValues();

  // 验证转出和转入账户不能相同
  if (values.out_account_id === values.in_account_id) {
    ElMessage.error('转出账户和转入账户不能相同');
    return;
  }

  confirmLoading.value = true;

  try {
    await createAccountTransferApi(values as any);

    visible.value = false;
    emit('success');
  } finally {
    confirmLoading.value = false;
  }
}

function open(data?: AccountTransfer) {
  visible.value = true;
  loadOptions();

  if (data) {
    formData.value = data;
    formApi.setValues(data);
  } else {
    formData.value = undefined;
    resetForm();
    generateNumber();
  }
}

async function generateNumber() {
  try {
    const res = await getAccountTransferNumberApi();
    formApi.setFieldValue('number', res.number);
  } catch {
    console.error('生成转账单号失败');
  }
}

defineExpose({ open });
</script>

<template>
  <ZqDialog
    v-model="visible"
    :title="getTitle"
    :confirm-loading="confirmLoading"
    width="600px"
    @confirm="onSubmit"
  >
    <Form class="mx-4" />
    <template #footer-left>
      <ElButton type="primary" @click="resetForm">重置</ElButton>
    </template>
  </ZqDialog>
</template>

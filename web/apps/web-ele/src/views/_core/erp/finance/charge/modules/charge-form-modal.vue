<script lang="ts" setup>
import type { VbenFormSchema } from '#/adapter/form';
import type { Charge } from '#/api/core/finance';

import { computed, ref } from 'vue';

import { ZqDialog } from '#/components/zq-dialog';

import { ElButton } from 'element-plus';

import { useVbenForm, z } from '#/adapter/form';

import {
  createChargeApi,
  updateChargeApi,
  getChargeNumberApi,
} from '#/api/core/finance';
import { getAllAccountApi, getAllChargeItemApi } from '#/api/core/erp-base';
import { getSimpleDeptListApi } from '#/api/core/dept';
import {
  getBusinessProjectsAllApi,
  mapBusinessProjectsToSelectOptions,
} from '#/api/core/erp-project';

const emit = defineEmits(['success']);

const formData = ref<Charge>();
const visible = ref(false);
const confirmLoading = ref(false);

const accountOptions = ref<any[]>([]);
const chargeItemOptions = ref<any[]>([]);
const deptOptions = ref<any[]>([]);
const projectOptions = ref<any[]>([]);
const projectNameById = ref<Record<string, string>>({});

function onProjectChange(id?: string) {
  formApi.setFieldValue('project_name', id ? projectNameById.value[id] || '' : '');
}

function getFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'number',
      label: '单据编号',
      rules: z.string().min(1, '请输入单据编号'),
    },
    {
      component: 'Select',
      componentProps: {
        options: [
          { label: '收入', value: 'income' },
          { label: '支出', value: 'expenditure' },
        ],
      },
      fieldName: 'type',
      label: '类型',
      rules: z.string().min(1, '请选择类型'),
    },
    {
      component: 'Select',
      componentProps: {
        options: accountOptions.value,
      },
      fieldName: 'account_id',
      label: '收支账户',
      rules: z.string().min(1, '请选择收支账户'),
    },
    {
      component: 'Select',
      componentProps: {
        options: chargeItemOptions.value,
      },
      fieldName: 'charge_item_id',
      label: '收支项目',
      rules: z.string().min(1, '请选择收支项目'),
    },
    {
      component: 'Select',
      componentProps: {
        options: deptOptions.value,
        clearable: true,
        filterable: true,
      },
      fieldName: 'dept_id',
      label: '业务部门',
      rules: z.string().min(1, '请选择业务部门'),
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
      rules: z.string().min(1, '请选择项目'),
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
      fieldName: 'charge_date',
      label: '收支日期',
      defaultValue: new Date().toISOString().split('T')[0],
      rules: z.string().min(1, '请选择收支日期'),
    },
    {
      component: 'Input',
      fieldName: 'amount',
      label: '金额',
      componentProps: {
        type: 'number',
        min: 0,
        precision: 2,
      },
      rules: z.number().min(0, '请输入金额'),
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
  return formData.value?.id ? '编辑收支记录' : '新建收支记录';
});

async function loadOptions() {
  const [accounts, chargeItems, depts, projects] = await Promise.all([
    getAllAccountApi(),
    getAllChargeItemApi(),
    getSimpleDeptListApi().catch(() => []),
    getBusinessProjectsAllApi().catch(() => []),
  ]);
  accountOptions.value = accounts.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  chargeItemOptions.value = chargeItems.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  deptOptions.value = (Array.isArray(depts) ? depts : []).map((item: any) => ({
    label: item.name,
    value: String(item.id),
  }));
  const mapped = mapBusinessProjectsToSelectOptions(
    Array.isArray(projects) ? projects : [],
  );
  projectOptions.value = mapped.options;
  projectNameById.value = mapped.nameById;
  formApi.updateSchema([
    {
      fieldName: 'account_id',
      componentProps: {
        options: accountOptions.value,
      },
    },
    {
      fieldName: 'charge_item_id',
      componentProps: {
        options: chargeItemOptions.value,
      },
    },
    {
      fieldName: 'dept_id',
      componentProps: {
        options: deptOptions.value,
        clearable: true,
        filterable: true,
      },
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
}

async function onSubmit() {
  const { valid } = await formApi.validate();
  if (!valid) return;

  confirmLoading.value = true;
  const data = await formApi.getValues();

  try {
    await (formData.value?.id
      ? updateChargeApi(formData.value.id, data as any)
      : createChargeApi(data as any));

    visible.value = false;
    emit('success');
  } finally {
    confirmLoading.value = false;
  }
}

function open(data?: Charge) {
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
    const res = await getChargeNumberApi();
    formApi.setFieldValue('number', res.number);
  } catch {
    console.error('生成单据编号失败');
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

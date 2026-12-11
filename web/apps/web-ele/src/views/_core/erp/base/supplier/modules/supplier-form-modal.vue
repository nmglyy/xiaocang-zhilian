<script lang="ts" setup>
import type { Supplier, SupplierCreateInput, SupplierUpdateInput } from '#/api/core/erp-base';

import { computed, ref } from 'vue';

import { ZqDialog } from '#/components/zq-dialog';

import { ElButton } from 'element-plus';

import { useVbenForm } from '#/adapter/form';
import {
  createSupplierApi,
  getSupplierNumberApi,
  updateSupplierApi,
} from '#/api/core/erp-base';

import { useSupplierFormSchema } from '../data';

const emit = defineEmits(['success']);
const formData = ref<Supplier>();
const visible = ref(false);
const confirmLoading = ref(false);
const getTitle = computed(() => {
  return formData.value?.id ? '编辑供应商' : '新增供应商';
});

const [Form, formApi] = useVbenForm({
  layout: 'vertical',
  schema: useSupplierFormSchema(),
  showDefaultActions: false,
  wrapperClass: 'grid-cols-1 md:grid-cols-2',
});

function resetForm() {
  formApi.resetForm();
  if (formData.value) {
    formApi.setValues(formData.value);
  }
}

async function onSubmit() {
  const { valid } = await formApi.validate();
  if (valid) {
    confirmLoading.value = true;
    const data = await formApi.getValues();
    try {
      await (formData.value?.id
        ? updateSupplierApi(formData.value.id, data as SupplierUpdateInput)
        : createSupplierApi(data as SupplierCreateInput));
      visible.value = false;
      emit('success');
    } finally {
      confirmLoading.value = false;
    }
  }
}

async function open(data?: Supplier) {
  visible.value = true;
  if (data?.id) {
    formData.value = data;
    formApi.setValues(formData.value);
  } else {
    formData.value = undefined;
    formApi.resetForm();
    // 自动获取编号
    try {
      const response = await getSupplierNumberApi();
      formApi.setFieldValue('number', response.number);
      formApi.setFieldValue('is_active', true);
    } catch {
      // 获取编号失败不影响表单打开
    }
  }
}

defineExpose({
  open,
});
</script>

<template>
  <ZqDialog
    v-model="visible"
    :title="getTitle"
    :confirm-loading="confirmLoading"
    @confirm="onSubmit"
  >
    <Form class="mx-4" />
    <template #footer-left>
      <ElButton type="primary" @click="resetForm">重置</ElButton>
    </template>
  </ZqDialog>
</template>

<script lang="ts" setup>
import type { TaxRate, TaxRateCreateInput } from '#/api/core/erp-base';

import { computed, ref } from 'vue';

import { ZqDialog } from '#/components/zq-dialog';

import { ElButton } from 'element-plus';

import { useVbenForm } from '#/adapter/form';
import { createTaxRateApi, updateTaxRateApi } from '#/api/core/erp-base';

import { useTaxRateFormSchema } from '../data';

const emit = defineEmits(['success']);
const formData = ref<TaxRate>();
const visible = ref(false);
const confirmLoading = ref(false);
const getTitle = computed(() => (formData.value?.id ? '编辑税率' : '新增税率'));

const [Form, formApi] = useVbenForm({
  layout: 'vertical',
  schema: useTaxRateFormSchema(),
  showDefaultActions: false,
});

function resetForm() {
  formApi.resetForm();
  if (formData.value) {
    formApi.setValues({
      name: formData.value.name,
      rate: Number(formData.value.rate) || 0,
      price_includes_tax: !!formData.value.price_includes_tax,
      is_active: formData.value.is_active !== false,
      remark: formData.value.remark || '',
    });
  }
}

async function onSubmit() {
  const { valid } = await formApi.validate();
  if (!valid) return;

  confirmLoading.value = true;
  const data = (await formApi.getValues()) as TaxRateCreateInput;
  try {
    const payload = { ...data, name: String(data.name || '').trim() };
    await (formData.value?.id
      ? updateTaxRateApi(formData.value.id, payload)
      : createTaxRateApi(payload));
    visible.value = false;
    emit('success');
  } finally {
    confirmLoading.value = false;
  }
}

function open(data?: TaxRate) {
  visible.value = true;
  if (data?.id) {
    formData.value = data;
    formApi.setValues({
      name: data.name,
      rate: Number(data.rate) || 0,
      price_includes_tax: !!data.price_includes_tax,
      is_active: data.is_active !== false,
      remark: data.remark || '',
    });
  } else {
    formData.value = undefined;
    formApi.resetForm();
  }
}

defineExpose({ open });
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

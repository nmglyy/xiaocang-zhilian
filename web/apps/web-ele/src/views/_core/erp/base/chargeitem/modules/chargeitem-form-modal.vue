<script lang="ts" setup>
import type { ChargeItem, ChargeItemCreateInput, ChargeItemUpdateInput } from '#/api/core/erp-base';

import { computed, ref } from 'vue';

import { ZqDialog } from '#/components/zq-dialog';

import { ElButton } from 'element-plus';

import { useVbenForm } from '#/adapter/form';
import {
  createChargeItemApi,
  updateChargeItemApi,
} from '#/api/core/erp-base';

import { useChargeItemFormSchema } from '../data';

const emit = defineEmits(['success']);
const formData = ref<ChargeItem>();
const visible = ref(false);
const confirmLoading = ref(false);
const getTitle = computed(() => {
  return formData.value?.id ? '编辑收支项目' : '新增收支项目';
});

const [Form, formApi] = useVbenForm({
  layout: 'vertical',
  schema: useChargeItemFormSchema(),
  showDefaultActions: false,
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
        ? updateChargeItemApi(formData.value.id, data as ChargeItemUpdateInput)
        : createChargeItemApi(data as ChargeItemCreateInput));
      visible.value = false;
      emit('success');
    } finally {
      confirmLoading.value = false;
    }
  }
}

function open(data?: ChargeItem) {
  visible.value = true;
  if (data?.id) {
    formData.value = data;
    formApi.setValues(formData.value);
  } else {
    formData.value = undefined;
    formApi.resetForm();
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

<script lang="ts" setup>
import type { Client, ClientCreateInput, ClientUpdateInput } from '#/api/core/erp-base';
import type { PosLevelPointsRule } from '#/api/pos';

import { computed, ref } from 'vue';

import { ElButton } from 'element-plus';

import { useVbenForm } from '#/adapter/form';
import {
  createClientApi,
  getClientNumberApi,
  updateClientApi,
} from '#/api/core/erp-base';
import { getPosSystemConfigApi } from '#/api/pos';
import { ZqDialog } from '#/components/zq-dialog';

import { useClientFormSchema } from '../data';

const emit = defineEmits(['success']);
const formData = ref<Client>();
const visible = ref(false);
const confirmLoading = ref(false);

const defaultLevelOptions = [
  { label: 'Normal Member', value: 'normal' },
  { label: 'Silver Member', value: 'silver' },
  { label: 'Gold Member', value: 'gold' },
  { label: 'Platinum Member', value: 'platinum' },
  { label: 'Diamond Member', value: 'diamond' },
];

const getTitle = computed(() => (formData.value?.id ? 'Edit Client' : 'Create Client'));
const customerPoints = computed(() => formData.value?.available_points ?? 0);
const customerCouponCount = computed(() => formData.value?.coupon_count ?? 0);

const [Form, formApi] = useVbenForm({
  layout: 'vertical',
  schema: useClientFormSchema(defaultLevelOptions),
  showDefaultActions: false,
  wrapperClass: 'grid-cols-1 md:grid-cols-2',
});

function normalizeLevelOptions(rules?: PosLevelPointsRule[]) {
  const list = Array.isArray(rules)
    ? rules
        .map((item) => ({
          label: item.label || item.level,
          value: item.level,
        }))
        .filter((item) => item.value)
    : [];
  return list.length > 0 ? list : defaultLevelOptions;
}

async function syncLevelSchema() {
  try {
    const config = await getPosSystemConfigApi();
    const levelOptions = normalizeLevelOptions(config.level_points_rules);
    formApi.updateSchema([
      {
        fieldName: 'level',
        componentProps: {
          options: levelOptions,
          placeholder: 'Select client level',
        },
      },
    ]);
    if (!formData.value?.id) {
      formApi.setFieldValue('level', levelOptions[0]?.value ?? 'normal');
    }
  } catch {
    formApi.updateSchema([
      {
        fieldName: 'level',
        componentProps: {
          options: defaultLevelOptions,
          placeholder: 'Select client level',
        },
      },
    ]);
  }
}

function normalizeFormValues(data?: Client) {
  if (!data) return data;
  return {
    ...data,
    initial_arrears_amount:
      data.initial_arrears_amount === undefined || data.initial_arrears_amount === null || data.initial_arrears_amount === ''
        ? undefined
        : Number(data.initial_arrears_amount),
    credit_limit:
      data.credit_limit === undefined || data.credit_limit === null || data.credit_limit === ''
        ? undefined
        : Number(data.credit_limit),
    initial_amount:
      data.initial_amount === undefined || data.initial_amount === null || data.initial_amount === ''
        ? undefined
        : Number(data.initial_amount),
  };
}

function resetForm() {
  formApi.resetForm();
  if (formData.value) {
    formApi.setValues(normalizeFormValues(formData.value));
  }
}

async function onSubmit() {
  const { valid } = await formApi.validate();
  if (!valid) return;

  confirmLoading.value = true;
  const data = await formApi.getValues();
  try {
    await (formData.value?.id
      ? updateClientApi(formData.value.id, data as ClientUpdateInput)
      : createClientApi(data as ClientCreateInput));
    visible.value = false;
    emit('success');
  } finally {
    confirmLoading.value = false;
  }
}

async function open(data?: Client) {
  visible.value = true;
  await syncLevelSchema();
  if (data?.id) {
    formData.value = data;
    formApi.setValues(normalizeFormValues(formData.value));
    return;
  }

  formData.value = undefined;
  formApi.resetForm();
  try {
    const response = await getClientNumberApi();
    formApi.setFieldValue('number', response.number);
    formApi.setFieldValue('is_active', true);
  } catch {
    // Ignore number load failure and keep dialog usable.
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
    <div v-if="formData?.id" class="mx-4 mb-4 grid grid-cols-1 gap-3 md:grid-cols-2">
      <div class="client-stat-card">
        <div class="client-stat-label">Client Points</div>
        <div class="client-stat-value">{{ customerPoints }}</div>
      </div>
      <div class="client-stat-card">
        <div class="client-stat-label">Coupon Count</div>
        <div class="client-stat-value">{{ customerCouponCount }}</div>
      </div>
    </div>

    <Form class="mx-4" />

    <template #footer-left>
      <ElButton type="primary" @click="resetForm">Reset</ElButton>
    </template>
  </ZqDialog>
</template>

<style scoped>
.client-stat-card {
  border: 1px solid var(--el-border-color-light);
  border-radius: 12px;
  padding: 14px 16px;
  background: linear-gradient(135deg, rgb(248 250 252) 0%, rgb(255 255 255) 100%);
}

.client-stat-label {
  color: var(--el-text-color-secondary);
  font-size: 13px;
  line-height: 20px;
}

.client-stat-value {
  margin-top: 6px;
  color: var(--el-text-color-primary);
  font-size: 24px;
  font-weight: 600;
  line-height: 1.2;
}
</style>
<script lang="ts" setup>
import type { AtpCtpResult } from '#/api/core/erp-mfg-ext';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElDescriptions,
  ElDescriptionsItem,
  ElForm,
  ElFormItem,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElTag,
} from 'element-plus';

import { queryAtpCtpApi } from '#/api/core/erp-mfg-ext';
import { getAllGoodsApi } from '#/api/core/goods';

defineOptions({ name: 'ErpAtpCtp' });

const loading = ref(false);
const result = ref<AtpCtpResult | null>(null);
const productOptions = ref<{ label: string; value: string }[]>([]);
const form = reactive({
  product_id: '',
  quantity: 1,
});

async function query() {
  if (!form.product_id) {
    ElMessage.warning('请选择产品');
    return;
  }
  loading.value = true;
  try {
    result.value = await queryAtpCtpApi({
      product_id: form.product_id,
      quantity: form.quantity,
    });
  } catch (error) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

onMounted(async () => {
  const goods = await getAllGoodsApi({ can_produce: true }).catch(() => []);
  productOptions.value = (goods || []).map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <ElForm inline class="mb-4">
        <ElFormItem label="产品">
          <ElSelect
            v-model="form.product_id"
            filterable
            clearable
            placeholder="选择产品"
            class="!w-72"
          >
            <ElOption
              v-for="g in productOptions"
              :key="g.value"
              :label="g.label"
              :value="g.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="需求量">
          <ElInputNumber v-model="form.quantity" :min="0.0001" />
        </ElFormItem>
        <ElFormItem>
          <ElButton type="primary" :loading="loading" @click="query"
            >查询承诺</ElButton
          >
        </ElFormItem>
      </ElForm>

      <div v-if="result">
        <ElDescriptions :column="2" border>
          <ElDescriptionsItem label="模式">
            <ElTag :type="result.mode === 'ATP' ? 'success' : 'warning'">{{
              result.mode
            }}</ElTag>
          </ElDescriptionsItem>
          <ElDescriptionsItem label="可承诺日">{{
            result.promised_date
          }}</ElDescriptionsItem>
          <ElDescriptionsItem label="说明" :span="2">{{
            result.message
          }}</ElDescriptionsItem>
          <ElDescriptionsItem label="现存量">{{
            result.basis.on_hand
          }}</ElDescriptionsItem>
          <ElDescriptionsItem label="安全库存">{{
            result.basis.safety_stock
          }}</ElDescriptionsItem>
          <ElDescriptionsItem label="在制供给">{{
            result.basis.wip_supply
          }}</ElDescriptionsItem>
          <ElDescriptionsItem label="可用">{{
            result.basis.available
          }}</ElDescriptionsItem>
          <ElDescriptionsItem label="需求">{{
            result.basis.demand
          }}</ElDescriptionsItem>
          <ElDescriptionsItem label="缺口">{{
            result.basis.shortage
          }}</ElDescriptionsItem>
        </ElDescriptions>
      </div>
    </div>
  </Page>
</template>

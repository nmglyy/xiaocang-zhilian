<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Refresh } from '@vben/icons';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
} from 'element-plus';

import {
  createTaxEstimateApi,
  getTaxEstimatesApi,
  getTaxWorksheetApi,
} from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpTaxEstimate' });

const loading = ref(false);
const rows = ref<any[]>([]);
const createVisible = ref(false);
const worksheet = ref<Record<string, any> | null>(null);
const form = reactive({
  tax_type: 'vat',
  year: new Date().getFullYear(),
  month: new Date().getMonth() + 1,
  input_amount: 0,
  output_amount: 0,
  tax_rate: 13,
});

function normalizeList(data: any): any[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  return [];
}

async function loadData() {
  loading.value = true;
  try {
    rows.value = normalizeList(await getTaxEstimatesApi({ page: 1, size: 100 }));
  } catch (error) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

async function submitCreate() {
  try {
    await createTaxEstimateApi({ ...form });
    ElMessage.success('测算已保存');
    createVisible.value = false;
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function loadWorksheet() {
  try {
    worksheet.value = await getTaxWorksheetApi(form.year, form.month);
    ElMessage.success('增值税底稿已生成');
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex gap-2">
        <ElButton type="primary" @click="loadData">
          <Refresh class="mr-1 size-4" />
          刷新
        </ElButton>
        <ElButton type="success" @click="createVisible = true">
          <Plus class="mr-1 size-4" />
          新建测算
        </ElButton>
        <ElButton type="warning" @click="loadWorksheet">生成增值税底稿</ElButton>
      </div>

      <div v-if="worksheet" class="grid grid-cols-2 gap-2 text-sm md:grid-cols-5">
        <div class="rounded border p-2">销项税 {{ Number(worksheet.output_vat || 0).toFixed(2) }}</div>
        <div class="rounded border p-2">进项税 {{ Number(worksheet.input_vat || 0).toFixed(2) }}</div>
        <div class="rounded border p-2">应交增值税 {{ Number(worksheet.vat_payable || 0).toFixed(2) }}</div>
        <div class="rounded border p-2">附加税 {{ Number(worksheet.surcharge || 0).toFixed(2) }}</div>
        <div class="rounded border p-2">合计 {{ Number(worksheet.total_tax || 0).toFixed(2) }}</div>
      </div>

      <ElTable v-loading="loading" :data="rows" border stripe>
        <ElTableColumn prop="tax_type" label="税种" width="100" />
        <ElTableColumn label="期间" width="110">
          <template #default="{ row }">{{ row.year }}-{{ String(row.month).padStart(2, '0') }}</template>
        </ElTableColumn>
        <ElTableColumn label="进项/成本" width="120" align="right">
          <template #default="{ row }">{{ Number(row.input_amount || 0).toFixed(2) }}</template>
        </ElTableColumn>
        <ElTableColumn label="销项/收入" width="120" align="right">
          <template #default="{ row }">{{ Number(row.output_amount || 0).toFixed(2) }}</template>
        </ElTableColumn>
        <ElTableColumn label="税率%" width="90" align="right">
          <template #default="{ row }">{{ Number(row.tax_rate || 0).toFixed(2) }}</template>
        </ElTableColumn>
        <ElTableColumn label="测算税额" width="120" align="right">
          <template #default="{ row }">{{ Number(row.estimated_tax || 0).toFixed(2) }}</template>
        </ElTableColumn>
      </ElTable>
    </div>

    <ElDialog v-model="createVisible" title="税务测算" width="440px">
      <ElForm label-width="90px">
        <ElFormItem label="税种">
          <ElSelect v-model="form.tax_type" style="width: 100%">
            <ElOption label="增值税" value="vat" />
            <ElOption label="企业所得税" value="cit" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="年/月">
          <div class="flex gap-2">
            <ElInputNumber v-model="form.year" :min="2000" :max="2100" />
            <ElInputNumber v-model="form.month" :min="1" :max="12" />
          </div>
        </ElFormItem>
        <ElFormItem label="进项/成本">
          <ElInputNumber v-model="form.input_amount" :min="0" :precision="2" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="销项/收入">
          <ElInputNumber v-model="form.output_amount" :min="0" :precision="2" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="税率%">
          <ElInputNumber v-model="form.tax_rate" :min="0" :max="100" :precision="2" style="width: 100%" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

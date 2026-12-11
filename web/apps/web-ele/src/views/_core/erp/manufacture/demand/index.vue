<script lang="ts" setup>
import type { DemandSource } from '#/api/core/erp-mrp';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElDatePicker,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElTag,
} from 'element-plus';

import {
  createDemandSourceApi,
  deleteDemandSourceApi,
  getDemandSourceListApi,
  syncSalesDemandApi,
} from '#/api/core/erp-mrp';
import { getAllGoodsApi } from '#/api/core/goods';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpDemandSource' });

const goodsOptions = ref<{ label: string; value: string }[]>([]);
const visible = ref(false);
const form = reactive({
  source_type: 'manual',
  product_id: '',
  quantity: 1,
  due_date: new Date() as Date | null,
  remark: '',
});

function formatDate(d: Date | null) {
  if (!d) return undefined;
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

async function fetchList(params: any) {
  const list = (await getDemandSourceListApi()) || [];
  const number = (params.form?.number || '').trim().toLowerCase();
  const status = params.form?.status || '';
  const rows = list.filter((r) => {
    if (number && !String(r.number || '').toLowerCase().includes(number)) {
      return false;
    }
    if (status && r.status !== status) return false;
    return true;
  });
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '编号', width: 110 },
      {
        key: 'source_type',
        title: '类型',
        width: 100,
        slots: { default: 'cell-source_type' },
      },
      {
        key: 'product',
        title: '产品',
        minWidth: 160,
        slots: { default: 'cell-product' },
      },
      { key: 'quantity', title: '数量', width: 90, align: 'right' },
      { key: 'due_date', title: '交期', width: 110 },
      { key: 'source_number', title: '来源单号', width: 120 },
      {
        key: 'status',
        title: '状态',
        width: 90,
        align: 'center',
        slots: { default: 'cell-status' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 90,
        fixed: true,
        align: 'center',
        slots: { default: 'cell-actions' },
      },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    proxyConfig: {
      autoLoad: true,
      ajax: { query: fetchList },
    },
    pagerConfig: { enabled: true, pageSize: 20 },
    toolbarConfig: {
      search: true,
      refresh: true,
      zoom: true,
      custom: true,
    },
  },
  formOptions: {
    schema: [
      {
        fieldName: 'number',
        label: '编号',
        component: 'Input',
        componentProps: { placeholder: '编号', clearable: true },
      },
      {
        fieldName: 'status',
        label: '状态',
        component: 'Select',
        componentProps: {
          placeholder: '状态',
          clearable: true,
          options: [
            { label: '开放', value: 'open' },
            { label: '已关闭', value: 'closed' },
          ],
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

async function syncSo() {
  try {
    const res = await syncSalesDemandApi();
    ElMessage.success(res?.message || '同步完成');
    gridApi.reload();
  } catch (error: any) {
    ElMessage.error(error?.message || '同步失败');
  }
}

function openCreate() {
  Object.assign(form, {
    source_type: 'manual',
    product_id: '',
    quantity: 1,
    due_date: new Date(),
    remark: '',
  });
  visible.value = true;
}

async function submit() {
  if (!form.product_id || !form.due_date) {
    ElMessage.warning('请填写产品与交期');
    return;
  }
  try {
    await createDemandSourceApi({
      source_type: form.source_type,
      product_id: form.product_id,
      quantity: form.quantity,
      due_date: formatDate(form.due_date),
      remark: form.remark || undefined,
    });
    ElMessage.success('已创建');
    visible.value = false;
    gridApi.reload();
  } catch (error: any) {
    ElMessage.error(error?.message || '创建失败');
  }
}

async function removeRow(row: DemandSource) {
  await deleteDemandSourceApi(row.id);
  ElMessage.success('已关闭');
  gridApi.reload();
}

onMounted(async () => {
  const goods = await getAllGoodsApi({ can_produce: true }).catch(() => []);
  goodsOptions.value = (goods || []).map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
});
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton @click="syncSo">同步销售订单</ElButton>
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建</ElButton>
      </template>
      <template #cell-source_type="{ row }">
        {{ row.source_type_display || row.source_type }}
      </template>
      <template #cell-product="{ row }">
        {{ row.product_number }} {{ row.product_name }}
      </template>
      <template #cell-status="{ row }">
        <ElTag size="small">{{ row.status_display || row.status }}</ElTag>
      </template>
      <template #cell-actions="{ row }">
        <ElButton
          link
          type="danger"
          :disabled="row.status !== 'open'"
          @click="removeRow(row)"
        >
          关闭
        </ElButton>
      </template>
    </Grid>

    <ElDialog v-model="visible" title="新建需求" width="480px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="类型">
          <ElSelect v-model="form.source_type" class="w-full">
            <ElOption label="手工计划" value="manual" />
            <ElOption label="预测" value="forecast" />
            <ElOption label="安全库存" value="safety_stock" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="产品" required>
          <ElSelect v-model="form.product_id" filterable class="w-full">
            <ElOption
              v-for="g in goodsOptions"
              :key="g.value"
              :label="g.label"
              :value="g.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="数量">
          <ElInputNumber
            v-model="form.quantity"
            :min="0.0001"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="交期">
          <ElDatePicker v-model="form.due_date" type="date" class="w-full" />
        </ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="form.remark" /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="visible = false">取消</ElButton>
        <ElButton type="primary" @click="submit">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

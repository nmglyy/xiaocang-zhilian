<script lang="ts" setup>
import type { CostAlloc, CostAllocLine } from '#/api/core/erp-cost-alloc';
import type { WorkOrder } from '#/api/core/erp-manufacture';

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
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  createCostAllocApi,
  getCostAllocListApi,
  previewCostAllocApi,
  voidCostAllocApi,
} from '#/api/core/erp-cost-alloc';
import { getWorkOrderListApi } from '#/api/core/erp-manufacture';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpCostAlloc' });

const workOrders = ref<WorkOrder[]>([]);
const previewLines = ref<CostAllocLine[]>([]);
const createVisible = ref(false);
const submitting = ref(false);

const form = reactive({
  cost_type: 'labor',
  basis: 'hours',
  pool_amount: 0,
  work_order_ids: [] as string[],
  alloc_date: new Date() as Date | null,
  period_start: null as Date | null,
  period_end: null as Date | null,
  remark: '',
});

function formatDate(d: Date | null | undefined) {
  if (!d) return undefined;
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

async function fetchList(params: any) {
  const list = (await getCostAllocListApi()) || [];
  const number = (params.form?.number || '').trim().toLowerCase();
  const costType = params.form?.cost_type || '';
  const rows = list.filter((r) => {
    if (number && !String(r.number || '').toLowerCase().includes(number)) {
      return false;
    }
    if (costType && r.cost_type !== costType) return false;
    return true;
  });
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '单号', width: 120 },
      { key: 'alloc_date', title: '日期', width: 110 },
      {
        key: 'cost_type',
        title: '类型',
        width: 100,
        slots: { default: 'cell-cost_type' },
      },
      {
        key: 'basis',
        title: '基准',
        width: 90,
        slots: { default: 'cell-basis' },
      },
      { key: 'pool_amount', title: '池金额', width: 110, align: 'right' },
      { key: 'total_amount', title: '分摊合计', width: 110, align: 'right' },
      { key: 'voucher_number', title: '凭证', width: 120 },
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
        label: '单号',
        component: 'Input',
        componentProps: { placeholder: '单号', clearable: true },
      },
      {
        fieldName: 'cost_type',
        label: '类型',
        component: 'Select',
        componentProps: {
          placeholder: '类型',
          clearable: true,
          options: [
            { label: '人工', value: 'labor' },
            { label: '制造费用', value: 'overhead' },
          ],
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

function openCreate(costType: 'labor' | 'overhead') {
  form.cost_type = costType;
  form.basis = 'hours';
  form.pool_amount = 0;
  form.work_order_ids = [];
  form.alloc_date = new Date();
  form.period_start = null;
  form.period_end = null;
  form.remark = '';
  previewLines.value = [];
  createVisible.value = true;
}

async function doPreview() {
  if (!form.work_order_ids.length) {
    ElMessage.warning('请选择工单');
    return;
  }
  try {
    previewLines.value =
      (await previewCostAllocApi({
        cost_type: form.cost_type,
        basis: form.basis,
        pool_amount: form.pool_amount,
        work_order_ids: form.work_order_ids,
        period_start: formatDate(form.period_start),
        period_end: formatDate(form.period_end),
      })) || [];
  } catch (error: any) {
    ElMessage.error(error?.message || '预览失败');
  }
}

async function submit() {
  if (!form.work_order_ids.length) {
    ElMessage.warning('请选择工单');
    return;
  }
  submitting.value = true;
  try {
    await createCostAllocApi({
      cost_type: form.cost_type,
      basis: form.basis,
      pool_amount: form.pool_amount,
      work_order_ids: form.work_order_ids,
      alloc_date: formatDate(form.alloc_date),
      period_start: formatDate(form.period_start),
      period_end: formatDate(form.period_end),
      remark: form.remark || undefined,
      auto_post: true,
    });
    ElMessage.success('分摊已过账');
    createVisible.value = false;
    gridApi.reload();
  } catch (error: any) {
    ElMessage.error(error?.message || '分摊失败');
  } finally {
    submitting.value = false;
  }
}

async function voidRow(row: CostAlloc) {
  if (row.status === 'voided') return;
  try {
    await ElMessageBox.confirm(`作废分摊单 ${row.number}？`, '确认', {
      type: 'warning',
    });
    await voidCostAllocApi(row.id);
    ElMessage.success('已作废');
    gridApi.reload();
  } catch (error: any) {
    if (error === 'cancel' || error === 'close') return;
    ElMessage.error(error?.message || '作废失败');
  }
}

onMounted(async () => {
  const wos = await getWorkOrderListApi({ page: 1, size: 200 }).catch(() => []);
  workOrders.value = (wos || []).filter((w) =>
    ['released', 'processing', 'completed', 'closed'].includes(w.status),
  );
});
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="openCreate('labor')"
          >人工归集</ElButton
        >
        <ElButton :icon="Plus" @click="openCreate('overhead')">制费分摊</ElButton>
      </template>
      <template #cell-cost_type="{ row }">
        {{ row.cost_type_display || row.cost_type }}
      </template>
      <template #cell-basis="{ row }">
        {{ row.basis_display || row.basis }}
      </template>
      <template #cell-status="{ row }">
        <ElTag
          :type="
            row.status === 'posted'
              ? 'success'
              : row.status === 'voided'
                ? 'info'
                : 'warning'
          "
          size="small"
        >
          {{ row.status_display || row.status }}
        </ElTag>
      </template>
      <template #cell-actions="{ row }">
        <ElButton
          link
          type="danger"
          :disabled="row.status === 'voided'"
          @click="voidRow(row)"
        >
          作废
        </ElButton>
      </template>
    </Grid>

    <ElDialog
      v-model="createVisible"
      :title="form.cost_type === 'labor' ? '人工归集' : '制费分摊'"
      width="720px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="工单" required>
          <ElSelect
            v-model="form.work_order_ids"
            multiple
            filterable
            class="w-full"
            collapse-tags
          >
            <ElOption
              v-for="wo in workOrders"
              :key="wo.id"
              :label="`${wo.number} / ${wo.product_name || ''}`"
              :value="wo.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="form.cost_type === 'overhead'" label="分摊基准">
          <ElSelect v-model="form.basis" class="w-full">
            <ElOption label="工时" value="hours" />
            <ElOption label="产量" value="qty" />
            <ElOption label="机时" value="machine_hours" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="form.cost_type === 'overhead'" label="池金额">
          <ElInputNumber
            v-model="form.pool_amount"
            :min="0"
            :precision="2"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="分摊日期">
          <ElDatePicker v-model="form.alloc_date" type="date" class="w-full" />
        </ElFormItem>
        <ElFormItem label="报工期间">
          <div class="flex w-full gap-2">
            <ElDatePicker
              v-model="form.period_start"
              type="date"
              placeholder="起"
              class="flex-1"
            />
            <ElDatePicker
              v-model="form.period_end"
              type="date"
              placeholder="止"
              class="flex-1"
            />
          </div>
        </ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="form.remark" /></ElFormItem>
      </ElForm>
      <div class="mb-2 flex flex-wrap items-center gap-2">
        <ElButton @click="doPreview">预览</ElButton>
      </div>
      <ElTable
        :data="previewLines"
        border
        stripe
        empty-text="点击预览查看分摊结果"
      >
        <ElTableColumn prop="work_order_number" label="工单" min-width="120" />
        <ElTableColumn prop="work_center_name" label="工作中心" width="120" />
        <ElTableColumn
          prop="hours"
          label="工时/基数"
          width="100"
          align="right"
        />
        <ElTableColumn prop="rate" label="费率" width="90" align="right" />
        <ElTableColumn prop="amount" label="金额" width="100" align="right" />
      </ElTable>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="submitting" @click="submit"
          >过账</ElButton
        >
      </template>
    </ElDialog>
  </Page>
</template>

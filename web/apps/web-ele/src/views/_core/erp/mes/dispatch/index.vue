<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElOption,
  ElSelect,
  ElTag,
} from 'element-plus';

import { requestClient } from '#/api/request';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'MesDispatch' });

interface DispatchRow {
  id: string;
  number: string;
  product_id: string;
  product_number?: string;
  product_name?: string;
  plan_qty: number;
  completed_qty: number;
  status: string;
  status_display?: string;
  finish_date?: string;
  work_center_names?: string;
  mes_claimed_by?: string;
  is_delayed?: boolean;
}

const router = useRouter();
const ecnVisible = ref(false);
const ecnForm = reactive({
  work_order_id: '',
  product_id: '',
  product_label: '',
  reason: '',
  remark: '',
});

async function fetchList(params: any) {
  const list =
    (await requestClient.get<DispatchRow[]>('/api/core/mes/dispatch', {
      params: {
        status: params.form?.status || undefined,
      },
    })) || [];
  const q = (params.form?.keyword || '').trim().toLowerCase();
  const rows = q
    ? list.filter(
        (r) =>
          String(r.number || '')
            .toLowerCase()
            .includes(q) ||
          String(r.product_number || '')
            .toLowerCase()
            .includes(q),
      )
    : list;
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '制令号', width: 130 },
      { key: 'product_number', title: '产品', width: 110 },
      { key: 'product_name', title: '名称', minWidth: 120 },
      {
        key: 'progress',
        title: '进度',
        width: 110,
        slots: { default: 'cell-progress' },
      },
      { key: 'work_center_names', title: '工作中心', minWidth: 140 },
      { key: 'finish_date', title: '计划完工', width: 110 },
      {
        key: 'status',
        title: '状态',
        width: 100,
        align: 'center',
        slots: { default: 'cell-status' },
      },
      { key: 'mes_claimed_by', title: '认领人', width: 100 },
      {
        key: 'actions',
        title: '操作',
        width: 220,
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
  },
  formOptions: {
    schema: [
      {
        fieldName: 'keyword',
        label: '关键字',
        component: 'Input',
        componentProps: { placeholder: '制令号/产品', clearable: true },
      },
      {
        fieldName: 'status',
        label: '状态',
        component: 'Select',
        componentProps: {
          clearable: true,
          options: [
            { label: '已下达', value: 'released' },
            { label: '生产中', value: 'processing' },
          ],
        },
      },
    ],
  },
});

async function claimRow(row: DispatchRow) {
  await requestClient.post(`/api/core/mes/dispatch/${row.id}/claim`);
  ElMessage.success(`已认领 ${row.number}`);
  gridApi.reload();
}

function openEcn(row: DispatchRow) {
  ecnForm.work_order_id = row.id;
  ecnForm.product_id = row.product_id;
  ecnForm.product_label = `${row.product_number || ''} ${row.product_name || ''}`.trim();
  ecnForm.reason = `现场不良反馈（工单 ${row.number}）`;
  ecnForm.remark = '';
  ecnVisible.value = true;
}

async function submitEcn() {
  if (!ecnForm.reason.trim()) {
    ElMessage.warning('请填写变更原因');
    return;
  }
  const res = await requestClient.post<{ number: string }>(
    '/api/core/mes/defect-to-ecn',
    {
      product_id: ecnForm.product_id,
      work_order_id: ecnForm.work_order_id,
      reason: ecnForm.reason,
      remark: ecnForm.remark || undefined,
    },
  );
  ElMessage.success(`已创建 ECN 草稿 ${res.number}`);
  ecnVisible.value = false;
  ElMessage.success('已创建 ECR 草稿');
  router.push('/plm/ecn');
}

onMounted(() => {});
</script>

<template>
  <Page title="制令接收" description="接收生产管理已下达工单，认领后进入现场执行">
    <Grid>
      <template #cell-progress="{ row }">
        {{ row.completed_qty }} / {{ row.plan_qty }}
        <ElTag v-if="row.is_delayed" type="danger" size="small" class="ml-1">延期</ElTag>
      </template>
      <template #cell-status="{ row }">
        <ElTag :type="row.status === 'processing' ? 'success' : 'warning'" size="small">
          {{ row.status_display || row.status }}
        </ElTag>
      </template>
      <template #cell-actions="{ row }">
        <ElButton link type="primary" @click="claimRow(row)">认领</ElButton>
        <ElButton link @click="router.push(`/mes/report`)">报工</ElButton>
        <ElButton link type="warning" @click="openEcn(row)">提ECN</ElButton>
      </template>
    </Grid>

    <ElDialog v-model="ecnVisible" title="不良提起 ECR 草稿" width="480px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="产品">
          <ElInput :model-value="ecnForm.product_label" disabled />
        </ElFormItem>
        <ElFormItem label="原因" required>
          <ElInput v-model="ecnForm.reason" type="textarea" :rows="3" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="ecnForm.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="ecnVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitEcn">创建草稿</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

<style scoped>
.ml-1 {
  margin-left: 4px;
}
</style>

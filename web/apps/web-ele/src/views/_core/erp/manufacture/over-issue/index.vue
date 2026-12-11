<script lang="ts" setup>
import { computed, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElCard,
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

import { triggerBlobDownload } from '#/api/core/erp-writeoff';
import {
  getWorkOrderDetailApi,
  getWorkOrderListApi,
} from '#/api/core/erp-manufacture';
import { useZqTable } from '#/components/zq-table';
import { requestClient } from '#/api/request';

defineOptions({ name: 'ErpOverIssue' });

interface OverIssue {
  id: string;
  number: string;
  work_order_number?: string;
  status: string;
  status_display?: string;
  reason: string;
  approved_by?: null | string;
  approved_at?: null | string;
  reject_reason?: null | string;
  pending_days?: null | number;
  total_extra_qty?: number | string;
  lines: { material_number?: string; extra_qty: number; used_qty: number }[];
}

interface OverIssuePage {
  items: OverIssue[];
  total: number;
  page: number;
  page_size: number;
  summary: { oldest_days: number; pending: number };
}

const STATUS_OPTIONS = [
  { label: '待审', value: 'pending' },
  { label: '已批准', value: 'approved' },
  { label: '已驳回', value: 'rejected' },
  { label: '已使用', value: 'used' },
  { label: '草稿', value: 'draft' },
  { label: '作废', value: 'void' },
];

const visible = ref(false);
const rejectVisible = ref(false);
const rejecting = ref(false);
const deciding = ref(false);
const exporting = ref(false);
const rejectReason = ref('');
const rejectTargets = ref<OverIssue[]>([]);
const selection = ref<OverIssue[]>([]);

// ---------- S68：超领统计看板 ----------
interface StatsRow {
  extra_qty: number | string;
  name?: null | string;
  number?: null | string;
  product_name?: null | string;
  requests: number;
  used_qty: number | string;
}
interface OverIssueStats {
  by_material: StatsRow[];
  by_work_order: StatsRow[];
  effective_requests: number;
  month: string;
  status_counts: {
    approved: number;
    other: number;
    pending: number;
    rejected: number;
  };
  total_extra_qty: number | string;
  total_used_qty: number | string;
}
const stats = ref<null | OverIssueStats>(null);
const statsMonth = ref<Date>(new Date());

async function loadStats() {
  const d = statsMonth.value;
  const month = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
  stats.value = await requestClient.get<OverIssueStats>(
    '/api/core/over-issue/stats',
    { params: { month } },
  );
}
const summary = ref<OverIssuePage['summary']>({ oldest_days: 0, pending: 0 });

const workOrderOptions = ref<{ label: string; value: string }[]>([]);
const materialOptions = ref<{ label: string; value: string }[]>([]);
const form = reactive({
  work_order_id: '',
  reason: '',
  material_id: '',
  extra_qty: 1,
  remark: '',
});

// 待办中心 S55 让审批人看得见「几张等批」，这里必须接得住：
// 服务端分页（单据按年积累，整表拉回前端过滤撑不住）+ 批量审批
async function fetchList(params: any) {
  const res = await requestClient.get<OverIssuePage>('/api/core/over-issue/page', {
    params: {
      page: params?.page?.currentPage || 1,
      page_size: params?.page?.pageSize || 20,
      status: params?.form?.status || undefined,
      keyword: (params?.form?.keyword || '').trim() || undefined,
    },
  });
  summary.value = res.summary || { oldest_days: 0, pending: 0 };
  return { items: res.items || [], total: res.total || 0 };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '单号', width: 130 },
      { key: 'work_order_number', title: '工单', width: 130 },
      { key: 'reason', title: '原因', minWidth: 140 },
      {
        key: 'total_extra_qty',
        title: '额外量合计',
        width: 100,
        align: 'right',
      },
      {
        key: 'lines',
        title: '明细',
        minWidth: 200,
        slots: { default: 'cell-lines' },
      },
      { key: 'pending_days', title: '滞留', width: 80, align: 'center' },
      {
        key: 'status',
        title: '状态',
        width: 100,
        align: 'center',
        slots: { default: 'cell-status' },
      },
      { key: 'approved_by', title: '审批人', width: 100 },
      {
        key: 'reject_reason',
        title: '驳回原因',
        minWidth: 140,
        slots: { default: 'cell-reject' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 140,
        fixed: true,
        align: 'center',
        slots: { default: 'cell-actions' },
      },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    showSelection: true,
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
        fieldName: 'keyword',
        label: '单号/工单',
        component: 'Input',
        componentProps: { placeholder: '单号或工单号', clearable: true },
      },
      {
        fieldName: 'status',
        label: '状态',
        component: 'Select',
        componentProps: {
          placeholder: '状态',
          clearable: true,
          options: STATUS_OPTIONS,
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

// 只有待审单能进批量审批；已批/已驳的行被勾选也按不处理算
const pendingSelection = computed(() =>
  selection.value.filter((r) => r.status === 'pending'),
);

function warnIfNothingPending() {
  if (!pendingSelection.value.length) {
    ElMessage.warning('请先勾选状态为「待审」的单据');
    return true;
  }
  return false;
}

function reportResult(res: {
  failed: { error: string; number: string }[];
  succeeded: number;
}, label: string) {
  if (res.failed.length) {
    ElMessage.warning(
      `${label} ${res.succeeded} 张；${res.failed.length} 张未处理（如 ${res.failed[0]?.number || ''}：${res.failed[0]?.error}）`,
    );
  } else {
    ElMessage.success(`${label} ${res.succeeded} 张`);
  }
  gridApi.reload();
}

async function batchApprove() {
  if (warnIfNothingPending()) return;
  const ids = pendingSelection.value.map((r) => r.id);
  const ok = await ElMessageBox.confirm(
    `将批准 ${ids.length} 张超领申请。批准后车间即可按「计划+额度」领料。`,
    '批量批准',
    { confirmButtonText: '批准', cancelButtonText: '取消', type: 'warning' },
  ).catch(() => null);
  if (!ok) return;
  deciding.value = true;
  try {
    const res = await requestClient.post<
      { failed: { error: string; number: string }[]; succeeded: number }
    >('/api/core/over-issue/batch-decide', { action: 'approve', ids });
    reportResult(res, '已批准');
  } finally {
    deciding.value = false;
  }
}

function openBatchReject() {
  if (warnIfNothingPending()) return;
  rejectTargets.value = pendingSelection.value;
  rejectReason.value = '';
  rejectVisible.value = true;
}

async function confirmReject() {
  // 驳回是给申请人的一句话反馈：空话不如不回
  if (!rejectReason.value.trim()) {
    ElMessage.warning('请填写驳回原因');
    return;
  }
  rejecting.value = true;
  try {
    const res = await requestClient.post<
      { failed: { error: string; number: string }[]; succeeded: number }
    >('/api/core/over-issue/batch-decide', {
      action: 'reject',
      ids: rejectTargets.value.map((r) => r.id),
      reason: rejectReason.value.trim(),
    });
    rejectVisible.value = false;
    reportResult(res, '已驳回');
  } finally {
    rejecting.value = false;
  }
}

async function exportCsv() {
  if (exporting.value) return;
  exporting.value = true;
  try {
    const blob = await requestClient.get<Blob>('/api/core/over-issue/export', {
      responseType: 'blob',
    });
    triggerBlobDownload(blob, '超领审批.csv');
  } catch {
    ElMessage.error('导出失败');
  } finally {
    exporting.value = false;
  }
}

async function onWorkOrderChange(id: string) {
  form.material_id = '';
  materialOptions.value = [];
  if (!id) return;
  try {
    const detail = await getWorkOrderDetailApi(id);
    materialOptions.value = (detail.materials || []).map((m) => ({
      label:
        `${m.material_number || ''} ${m.material_name || ''}`.trim() ||
        m.material_id,
      value: m.material_id,
    }));
  } catch (e) {
    console.error(e);
    ElMessage.error('加载工单物料失败');
  }
}

function openCreate() {
  Object.assign(form, {
    work_order_id: '',
    reason: '',
    material_id: '',
    extra_qty: 1,
    remark: '',
  });
  materialOptions.value = [];
  visible.value = true;
}

async function submit() {
  if (!form.work_order_id || !form.material_id || !form.reason) {
    ElMessage.warning('请选择工单、物料并填写原因');
    return;
  }
  try {
    await requestClient.post('/api/core/over-issue', {
      work_order_id: form.work_order_id,
      reason: form.reason,
      remark: form.remark || undefined,
      submit: true,
      lines: [{ material_id: form.material_id, extra_qty: form.extra_qty }],
    });
    ElMessage.success('已提交审批');
    visible.value = false;
    gridApi.reload();
  } catch (e) {
    console.error(e);
  }
}

async function approve(row: OverIssue) {
  try {
    await requestClient.post(`/api/core/over-issue/${row.id}/approve`);
    ElMessage.success('已批准');
    gridApi.reload();
  } catch (e) {
    console.error(e);
  }
}

async function reject(row: OverIssue) {
  // 单张驳回也必须留原因，与批量口径一致
  rejectTargets.value = [row];
  rejectReason.value = '';
  rejectVisible.value = true;
}

onMounted(async () => {
  const wos = await getWorkOrderListApi({ page: 1, size: 200 }).catch(() => []);
  workOrderOptions.value = ((wos as any) || [])
    .filter((w: any) => ['released', 'processing'].includes(w.status))
    .map((w: any) => ({
      label: `${w.number} ${w.product_name || ''}`.trim(),
      value: w.id,
    }));
  await loadStats().catch(() => []);
});
</script>

<template>
  <Page auto-content-height>
    <ElCard v-if="stats" shadow="never" class="mb-3">
      <div class="mb-2 flex flex-wrap items-center gap-3 text-sm">
        <span class="font-medium">超领统计</span>
        <ElDatePicker
          v-model="statsMonth"
          type="month"
          size="small"
          :clearable="false"
          style="width: 130px"
          @change="loadStats"
        />
        <span>
          已生效 <b>{{ stats.effective_requests }}</b> 张
        </span>
        <span class="text-orange-600">
          待审 {{ stats.status_counts.pending }} 张
        </span>
        <span class="text-red-500">
          驳回 {{ stats.status_counts.rejected }} 张
        </span>
        <span>
          额外可领 <b>{{ stats.total_extra_qty }}</b> /
          实领 {{ stats.total_used_qty }}
        </span>
      </div>
      <div class="grid grid-cols-2 gap-4">
        <ElTable :data="stats.by_work_order" border size="small" max-height="180">
          <ElTableColumn prop="number" label="工单（Top 10）" width="120" />
          <ElTableColumn prop="product_name" label="产品" min-width="110" show-overflow-tooltip />
          <ElTableColumn prop="requests" label="张数" width="60" align="center" />
          <ElTableColumn prop="extra_qty" label="额外可领" width="90" align="right" />
        </ElTable>
        <ElTable :data="stats.by_material" border size="small" max-height="180">
          <ElTableColumn prop="number" label="物料（Top 10）" width="120" />
          <ElTableColumn prop="name" label="名称" min-width="110" show-overflow-tooltip />
          <ElTableColumn prop="requests" label="张数" width="60" align="center" />
          <ElTableColumn prop="extra_qty" label="额外可领" width="90" align="right" />
        </ElTable>
      </div>
    </ElCard>
    <Grid @selection-change="selection = $event">
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建</ElButton>
        <ElButton
          type="success"
          :disabled="!pendingSelection.length"
          :loading="deciding"
          @click="batchApprove"
        >
          批量批准（{{ pendingSelection.length }}）
        </ElButton>
        <ElButton
          type="danger"
          :disabled="!pendingSelection.length"
          @click="openBatchReject"
        >
          批量驳回（{{ pendingSelection.length }}）
        </ElButton>
        <ElButton :loading="exporting" @click="exportCsv">导出 CSV</ElButton>
        <span class="ml-2 text-xs text-gray-500">
          待审 <b class="text-orange-600">{{ summary.pending }}</b>
          <template v-if="summary.pending">
            ，最久已等 {{ summary.oldest_days }} 天
          </template>
        </span>
      </template>
      <template #cell-lines="{ row }">
        <div v-for="(l, i) in row.lines || []" :key="i">
          {{ l.material_number }} +{{ l.extra_qty }}（已用 {{ l.used_qty }}）
        </div>
      </template>
      <template #cell-pending_days="{ row }">
        <span
          v-if="row.status === 'pending' && row.pending_days != null"
          :class="row.pending_days >= 3 ? 'font-medium text-red-600' : 'text-gray-500'"
        >
          {{ row.pending_days }} 天
        </span>
        <span v-else class="text-gray-300">-</span>
      </template>
      <template #cell-status="{ row }">
        <ElTag
          :type="
            row.status === 'pending'
              ? 'warning'
              : row.status === 'approved'
                ? 'success'
                : row.status === 'rejected'
                  ? 'danger'
                  : 'info'
          "
        >
          {{ row.status_display || row.status }}
        </ElTag>
      </template>
      <template #cell-reject="{ row }">
        <span v-if="row.reject_reason" class="text-xs text-red-500">
          {{ row.reject_reason }}
        </span>
        <span v-else class="text-gray-300">-</span>
      </template>
      <template #cell-actions="{ row }">
        <template v-if="row.status === 'pending'">
          <ElButton link type="primary" @click="approve(row)">批准</ElButton>
          <ElButton link type="danger" @click="reject(row)">驳回</ElButton>
        </template>
      </template>
    </Grid>

    <ElDialog v-model="visible" title="超领申请" width="480px" destroy-on-close>
      <ElForm label-width="100px">
        <ElFormItem label="工单" required>
          <ElSelect
            v-model="form.work_order_id"
            filterable
            clearable
            class="w-full"
            placeholder="选择工单"
            @change="onWorkOrderChange"
          >
            <ElOption
              v-for="w in workOrderOptions"
              :key="w.value"
              :label="w.label"
              :value="w.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="物料" required>
          <ElSelect
            v-model="form.material_id"
            filterable
            clearable
            class="w-full"
            placeholder="先选工单后选物料"
            :disabled="!form.work_order_id"
          >
            <ElOption
              v-for="m in materialOptions"
              :key="m.value"
              :label="m.label"
              :value="m.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="额外数量" required>
          <ElInputNumber v-model="form.extra_qty" :min="0.0001" />
        </ElFormItem>
        <ElFormItem label="原因" required>
          <ElInput v-model="form.reason" type="textarea" />
        </ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="form.remark" /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="visible = false">取消</ElButton>
        <ElButton type="primary" @click="submit">提交</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="rejectVisible"
      title="驳回超领申请"
      width="440px"
      destroy-on-close
    >
      <div class="mb-2 text-xs text-gray-500">
        将驳回
        <b>{{ rejectTargets.length }}</b>
        张申请
        <template v-if="rejectTargets.length === 1">
          （{{ rejectTargets[0]?.number }}）
        </template>
        ：驳回原因会展示给申请人。
      </div>
      <ElInput
        v-model="rejectReason"
        type="textarea"
        :rows="3"
        maxlength="200"
        show-word-limit
        placeholder="请填写驳回原因，如：容差内数量足够"
      />
      <template #footer>
        <ElButton @click="rejectVisible = false">取消</ElButton>
        <ElButton type="danger" :loading="rejecting" @click="confirmReject">
          确认驳回
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

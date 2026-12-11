<script lang="ts" setup>
import type { CostCard } from '#/api/core/erp-cost-alloc';
import type {
  Bom,
  WorkOrder,
  WorkOrderIssue,
  WorkOrderMaterial,
  WorkOrderShortage,
} from '#/api/core/erp-manufacture';

import { computed, onMounted, reactive, ref } from 'vue';
import { useRoute } from 'vue-router';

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

import { getWorkOrderCostCardApi } from '#/api/core/erp-cost-alloc';
import {
  type IssueLimits,
  type OverIssueRequestOut,
  approveOverIssueApi,
  cancelWorkOrderApi,
  closeWorkOrderApi,
  completeWorkOrderApi,
  createOverIssueApi,
  createWorkOrderApi,
  createWorkOrderIssueApi,
  exportWorkOrdersApi,
  getActiveBomsByProductApi,
  getBomDetailApi,
  getBomListApi,
  getNextWorkOrderNumberApi,
  getOverIssueListApi,
  getWorkOrderDetailApi,
  getWorkOrderIssueLimitsApi,
  getWorkOrderIssuesApi,
  getWorkOrderListApi,
  getWorkOrderShortageApi,
  issueWorkOrderApi,
  rejectOverIssueApi,
  releaseWorkOrderApi,
  returnWorkOrderMaterialsApi,
  submitOverIssueApi,
} from '#/api/core/erp-manufacture';
import { getAllWarehouseApi } from '#/api/core/erp-base';
import {
  getActiveRoutingsByProductApi,
  type Routing,
} from '#/api/core/erp-routing';
import { getAllGoodsApi } from '#/api/core/goods';
import {
  getBusinessProjectsAllApi,
  mapBusinessProjectsToSelectOptions,
} from '#/api/core/erp-project';
import { triggerBlobDownload } from '#/api/core/erp-writeoff';
import { requestClient } from '#/api/request';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpWorkOrder' });

const route = useRoute();

type OptionItem = { label: string; value: string };
type IssueDraftLine = {
  material_id: string;
  material_label: string;
  planned_qty: number;
  issued_qty: number;
  quantity: number;
  max: number;
  actual_material_id: string;
  substitute_options: { label: string; value: string }[];
};

const warehouseOptions = ref<OptionItem[]>([]);
const goodsOptions = ref<OptionItem[]>([]);
const bomOptions = ref<Bom[]>([]);
const projectOptions = ref<OptionItem[]>([]);
const projectNameById = ref<Record<string, string>>({});

const createVisible = ref(false);
const createForm = reactive({
  number: '',
  product_id: '',
  bom_id: '',
  routing_id: '',
  warehouse_id: '',
  project_id: '',
  project_name: '',
  source_type: 'manual',
  source_number: '',
  plan_qty: 1,
  plan_date: new Date() as Date | null,
  remark: '',
});
const routingOptions = ref<Routing[]>([]);

const detailVisible = ref(false);
const detail = ref<WorkOrder | null>(null);
const issueHistory = ref<WorkOrderIssue[]>([]);

const issueVisible = ref(false);
const issueMode = ref<'issue' | 'return'>('issue');
const issueLines = ref<IssueDraftLine[]>([]);
const issueSubmitting = ref(false);
// S54：上限由后端给出，界面不再自行「计划−已领」
const issueLimits = ref<IssueLimits | null>(null);
const issueOverReqId = ref('');

// S54：超领审批
const overIssueVisible = ref(false);
const overIssueWo = ref<null | { id: string; number: string }>(null);
const overIssueList = ref<OverIssueRequestOut[]>([]);
const overIssueListLoading = ref(false);
const overIssueReason = ref('');
const overIssueSubmitting = ref(false);
const overIssueActing = ref('');
const overIssueLines = ref<
  {
    extra: number;
    issued: number;
    label: string;
    material_id: string;
    planned: number;
    tol_remain: number;
  }[]
>([]);

const shortageVisible = ref(false);
const shortage = ref<WorkOrderShortage | null>(null);

const costCardVisible = ref(false);
const costCard = ref<CostCard | null>(null);

const SOURCE_OPTIONS = [
  { label: '手工', value: 'manual' },
  { label: '销售订单', value: 'sales_order' },
  { label: '计划', value: 'plan' },
  { label: 'MRP', value: 'mrp' },
];

const STATUS_MAP: Record<string, { text: string; type: any }> = {
  draft: { text: '草稿', type: 'info' },
  released: { text: '已下达', type: 'warning' },
  processing: { text: '生产中', type: '' },
  completed: { text: '已完工', type: 'success' },
  closed: { text: '已关单', type: 'info' },
  cancelled: { text: '已取消', type: 'danger' },
};

const STATUS_OPTIONS = Object.entries(STATUS_MAP).map(([value, cfg]) => ({
  label: cfg.text,
  value,
}));

const initialStatus =
  typeof route.query.status === 'string' ? route.query.status : undefined;

const canIssue = computed(() => {
  const d = detail.value;
  if (!d) return false;
  return d.status === 'released' || d.status === 'processing';
});

const canReturn = computed(() => {
  const d = detail.value;
  if (!d) return false;
  if (d.status !== 'released' && d.status !== 'processing') return false;
  return (d.materials || []).some((m) => Number(m.issued_qty) > 0);
});

function formatDate(d: Date | null | undefined) {
  if (!d) return undefined;
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function money(v: any) {
  return Number(v || 0).toFixed(2);
}

function remainQty(m: WorkOrderMaterial) {
  return Math.max(0, Number(m.planned_qty || 0) - Number(m.issued_qty || 0));
}

// S53：导出用「最近一次列表查询的筛选条件」，而不是自己再拼一遍
const lastFilter = reactive<{ number?: string; status?: string }>({});
const exporting = ref(false);

async function exportWorkOrders() {
  exporting.value = true;
  try {
    const blob = await exportWorkOrdersApi({ ...lastFilter });
    triggerBlobDownload(blob, 'work-orders.csv');
    // 页面在 focus 模式下还会本地二次过滤，导出拿不到该条件，必须说清楚
    const focus = route.query.focus;
    if (focus === 'delayed' || focus === 'active') {
      ElMessage.warning('当前页面按「延期/在制」本地筛选，导出为完整结果');
    }
  } catch {
    ElMessage.error('导出失败');
  } finally {
    exporting.value = false;
  }
}

async function fetchWorkOrderList(params: any) {
  // 记下本次列表用的筛选条件：导出必须和屏幕上这批数据同口径
  lastFilter.number = params.form?.number || undefined;
  lastFilter.status = params.form?.status || undefined;
  let list = await getWorkOrderListApi({
    number: params.form?.number || undefined,
    status: params.form?.status || undefined,
    page: params.page?.currentPage || 1,
    size: params.page?.pageSize || 20,
  });
  const focus = route.query.focus;
  if (focus === 'delayed' || focus === 'active') {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    list = list.filter((row) => {
      if (!['released', 'processing'].includes(row.status)) return false;
      if (focus === 'active') return true;
      if (!row.plan_date) return false;
      const plan = new Date(String(row.plan_date));
      plan.setHours(0, 0, 0, 0);
      return plan < today;
    });
  }
  const rows = list || [];
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '工单号', width: 140 },
      {
        key: 'product',
        title: '产成品',
        minWidth: 160,
        slots: { default: 'cell-product' },
      },
      { key: 'warehouse_name', title: '仓库', width: 120 },
      { key: 'project_name', title: '项目', minWidth: 140 },
      {
        key: 'plan_complete',
        title: '计划/完工',
        width: 130,
        align: 'right',
        slots: { default: 'cell-plan_complete' },
      },
      {
        key: 'total_material_cost',
        title: '领料成本',
        width: 110,
        align: 'right',
        slots: { default: 'cell-material_cost' },
      },
      {
        key: 'status',
        title: '状态',
        width: 100,
        align: 'center',
        slots: { default: 'cell-status' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 300,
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
      ajax: { query: fetchWorkOrderList },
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
        label: '工单号',
        component: 'Input',
        componentProps: { placeholder: '工单号', clearable: true },
      },
      {
        fieldName: 'status',
        label: '状态',
        component: 'Select',
        defaultValue: initialStatus,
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

async function loadOptions() {
  const [warehouses, goods, boms, projects] = await Promise.all([
    getAllWarehouseApi(),
    getAllGoodsApi({ can_produce: true }),
    getBomListApi({ is_active: true, page: 1, size: 200 }),
    getBusinessProjectsAllApi().catch(() => []),
  ]);
  warehouseOptions.value = (warehouses || []).map((w: any) => ({
    label: w.name,
    value: w.id,
  }));
  goodsOptions.value = (goods || []).map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
  bomOptions.value = boms || [];
  const mapped = mapBusinessProjectsToSelectOptions(projects || []);
  projectOptions.value = mapped.options;
  projectNameById.value = mapped.nameById;
}

function onProjectChange(projectId: string) {
  createForm.project_id = projectId || '';
  createForm.project_name = projectId
    ? projectNameById.value[projectId] || ''
    : '';
}

async function onProductChange(productId: string) {
  createForm.bom_id = '';
  createForm.routing_id = '';
  routingOptions.value = [];
  if (!productId) {
    bomOptions.value = await getBomListApi({
      is_active: true,
      page: 1,
      size: 200,
    });
    return;
  }
  const [boms, routings] = await Promise.all([
    getActiveBomsByProductApi(productId),
    getActiveRoutingsByProductApi(productId).catch(() => []),
  ]);
  bomOptions.value = boms || [];
  routingOptions.value = routings || [];
  if (bomOptions.value.length === 1) {
    createForm.bom_id = bomOptions.value[0]!.id;
  }
  if (routingOptions.value.length === 1) {
    createForm.routing_id = routingOptions.value[0]!.id;
  }
}

async function openCreate() {
  Object.assign(createForm, {
    number: '',
    product_id: '',
    bom_id: '',
    routing_id: '',
    warehouse_id: warehouseOptions.value[0]?.value || '',
    project_id: '',
    project_name: '',
    source_type: 'manual',
    source_number: '',
    plan_qty: 1,
    plan_date: new Date(),
    remark: '',
  });
  routingOptions.value = [];
  try {
    const next = await getNextWorkOrderNumberApi();
    createForm.number = next.number;
  } catch {
    /* ignore */
  }
  bomOptions.value = await getBomListApi({
    is_active: true,
    page: 1,
    size: 200,
  });
  createVisible.value = true;
}

async function submitCreate() {
  if (!createForm.bom_id || !createForm.warehouse_id || !createForm.plan_qty) {
    ElMessage.warning('请填写 BOM、仓库和计划数量');
    return;
  }
  const productId =
    createForm.product_id ||
    bomOptions.value.find((b) => b.id === createForm.bom_id)?.product_id;
  if (productId) {
    try {
      const gate = await requestClient.get<{
        ok: boolean;
        warnings?: string[];
      }>(`/api/core/plm/structure-gate/${productId}`, {
        params: { bom_id: createForm.bom_id },
      });
      if (gate && !gate.ok && (gate.warnings || []).length) {
        await ElMessageBox.confirm(
          `${(gate.warnings || []).join('\n')}\n\n仍要创建工单？`,
          '结构门禁提示',
          { type: 'warning', confirmButtonText: '仍要创建', cancelButtonText: '取消' },
        );
      }
    } catch (e: any) {
      if (e === 'cancel' || e?.action === 'cancel') return;
    }
  }
  try {
    await createWorkOrderApi({
      number: createForm.number || undefined,
      bom_id: createForm.bom_id,
      routing_id: createForm.routing_id || undefined,
      product_id: createForm.product_id || undefined,
      warehouse_id: createForm.warehouse_id,
      plan_qty: Number(createForm.plan_qty),
      plan_date: formatDate(createForm.plan_date),
      project_id: createForm.project_id || undefined,
      project_name: createForm.project_name || undefined,
      source_type: createForm.source_type || 'manual',
      source_number: createForm.source_number || undefined,
      remark: createForm.remark,
    });
    ElMessage.success('工单已创建');
    createVisible.value = false;
    gridApi.reload();
  } catch (error) {
    console.error(error);
  }
}

async function refreshDetail(id: string) {
  detail.value = await getWorkOrderDetailApi(id);
  try {
    issueHistory.value = await getWorkOrderIssuesApi(id);
  } catch {
    issueHistory.value = [];
  }
}

async function openDetail(row: WorkOrder) {
  await refreshDetail(row.id);
  detailVisible.value = true;
}

async function buildIssueDraft(mode: 'issue' | 'return') {
  const materials = detail.value?.materials || [];
  issueMode.value = mode;
  const subMap: Record<string, { label: string; value: string }[]> = {};
  if (mode === 'issue' && detail.value?.bom_id) {
    try {
      const bom = await getBomDetailApi(detail.value.bom_id);
      for (const it of bom.items || []) {
        const subs = it.substitutes?.length
          ? it.substitutes
          : it.substitute
            ? [it.substitute]
            : [];
        subMap[it.material_id] = [
          {
            label:
              `${it.material_number || ''} ${it.material_name || ''}（主料）`.trim(),
            value: it.material_id,
          },
          ...subs.map((s) => ({
            label:
              `${s.material_number || ''} ${s.material_name || ''}（替代）`.trim(),
            value: s.material_id,
          })),
        ];
      }
    } catch {
      /* ignore */
    }
  }
  issueLines.value = materials
    .map((m) => {
      const max =
        mode === 'issue'
          ? remainQty(m)
          : Math.max(0, Number(m.issued_qty || 0));
      const options = subMap[m.material_id] || [
        {
          label: `${m.material_number || ''} ${m.material_name || ''}`.trim(),
          value: m.material_id,
        },
      ];
      return {
        material_id: m.material_id,
        material_label:
          `${m.material_number || ''} ${m.material_name || ''}`.trim(),
        planned_qty: Number(m.planned_qty || 0),
        issued_qty: Number(m.issued_qty || 0),
        quantity: max,
        max,
        actual_material_id: m.material_id,
        substitute_options: options,
      };
    })
    .filter((x) => x.max > 0);

  issueLimits.value = null;
  issueOverReqId.value = '';
  if (mode === 'issue' && detail.value) {
    try {
      await applyIssueLimits();
    } catch {
      // 上限取不到时退回「计划−已领」，不阻塞领料主流程
    }
  }
  issueVisible.value = true;
}

/** S54：用后端给的上限覆盖草稿，避免界面比后端宽松或更严 */
async function applyIssueLimits() {
  if (!detail.value) return;
  const limits = await getWorkOrderIssueLimitsApi(
    detail.value.id,
    issueOverReqId.value || undefined,
  );
  issueLimits.value = limits;
  const capMap = new Map(limits.rows.map((r) => [r.material_id, Number(r.cap)]));
  issueLines.value = issueLines.value.map((line) => {
    const cap = capMap.get(line.material_id);
    if (cap === undefined) return line;
    return {
      ...line,
      max: cap,
      quantity: Math.min(Number(line.quantity), cap),
    };
  });
}

async function onIssueOverReqChange() {
  try {
    await applyIssueLimits();
  } catch {
    ElMessage.error('超领单加载失败');
  }
}

async function submitIssueDrawer() {
  if (!detail.value) return;
  const lines = issueLines.value
    .filter((x) => Number(x.quantity) > 0)
    .map((x) => ({
      material_id: x.material_id,
      quantity: Number(x.quantity),
      actual_material_id:
        issueMode.value === 'issue' &&
        x.actual_material_id &&
        x.actual_material_id !== x.material_id
          ? x.actual_material_id
          : undefined,
    }));
  if (!lines.length) {
    ElMessage.warning(
      issueMode.value === 'issue' ? '请填写领料数量' : '请填写退料数量',
    );
    return;
  }
  issueSubmitting.value = true;
  try {
    if (issueMode.value === 'issue') {
      await createWorkOrderIssueApi(detail.value.id, {
        lines,
        over_issue_request_id: issueOverReqId.value || undefined,
      });
      ElMessage.success('领料完成');
    } else {
      await returnWorkOrderMaterialsApi(detail.value.id, {
        lines: lines.map((l) => ({
          material_id: l.material_id,
          quantity: l.quantity,
        })),
      });
      ElMessage.success('退料完成');
    }
    issueVisible.value = false;
    await refreshDetail(detail.value.id);
    gridApi.reload();
  } catch (error) {
    console.error(error);
  } finally {
    issueSubmitting.value = false;
  }
}

// ---------- S54：超领审批 ----------
// 容差内的超领由「生产参数 · 超领容差%」控制；超出容差必须有一张已批准的超领单，
// 领料时绑定它才领得出来——所以申请、审批、绑定三处必须都在页面上。

async function loadOverIssue() {
  if (!overIssueWo.value) return;
  overIssueListLoading.value = true;
  try {
    overIssueList.value = await getOverIssueListApi({
      work_order_id: overIssueWo.value.id,
    });
  } catch {
    ElMessage.error('加载超领单失败');
  } finally {
    overIssueListLoading.value = false;
  }
}

async function openOverIssue(row: WorkOrder) {
  try {
    const limits = await getWorkOrderIssueLimitsApi(row.id);
    overIssueWo.value = { id: row.id, number: row.number };
    overIssueReason.value = '';
    overIssueLines.value = limits.rows.map((r) => ({
      material_id: r.material_id,
      label: `${r.material_number || ''} ${r.material_name || ''}`.trim(),
      planned: Number(r.planned_qty),
      issued: Number(r.issued_qty),
      tol_remain: Number(r.tol_remain),
      extra: 0,
    }));
    overIssueVisible.value = true;
    await loadOverIssue();
  } catch {
    ElMessage.error('加载超领信息失败');
  }
}

async function submitOverIssue() {
  if (!overIssueWo.value) return;
  const lines = overIssueLines.value
    .filter((x) => Number(x.extra) > 0)
    .map((x) => ({ material_id: x.material_id, extra_qty: Number(x.extra) }));
  if (!overIssueReason.value.trim()) {
    ElMessage.warning('请填写申请原因');
    return;
  }
  if (!lines.length) {
    ElMessage.warning('请填写申请额外数量');
    return;
  }
  overIssueSubmitting.value = true;
  try {
    const req = await createOverIssueApi({
      work_order_id: overIssueWo.value.id,
      reason: overIssueReason.value.trim(),
      lines,
      submit: true,
    });
    ElMessage.success(`已提交超领审批 ${req.number}`);
    overIssueReason.value = '';
    overIssueLines.value = overIssueLines.value.map((x) => ({ ...x, extra: 0 }));
    await loadOverIssue();
  } catch {
    ElMessage.error('提交失败');
  } finally {
    overIssueSubmitting.value = false;
  }
}

async function doOverIssueAction(
  req: OverIssueRequestOut,
  action: 'approve' | 'reject' | 'submit',
) {
  overIssueActing.value = req.id + action;
  try {
    if (action === 'submit') {
      await submitOverIssueApi(req.id);
      ElMessage.success('已提交审批');
    } else if (action === 'approve') {
      await approveOverIssueApi(req.id);
      ElMessage.success('已批准，可在领料时绑定');
    } else {
      const input = await ElMessageBox.prompt('请填写驳回原因', '驳回超领申请', {
        confirmButtonText: '驳回',
        cancelButtonText: '取消',
        inputPlaceholder: '例如：损耗率异常，请先说明原因',
      }).catch(() => null);
      if (!input) return;
      await rejectOverIssueApi(req.id, input.value || undefined);
      ElMessage.success('已驳回');
    }
    await loadOverIssue();
  } catch {
    ElMessage.error('操作失败');
  } finally {
    overIssueActing.value = '';
  }
}

async function doRelease(row: WorkOrder) {
  await releaseWorkOrderApi(row.id);
  ElMessage.success('已下达');
  gridApi.reload();
}

async function doIssue(row: WorkOrder) {
  await ElMessageBox.confirm('确认按未领全量领料出库？', '领料确认', {
    type: 'warning',
  });
  await issueWorkOrderApi(row.id);
  ElMessage.success('领料完成');
  gridApi.reload();
}

async function doComplete(row: WorkOrder) {
  const remain = Number(row.plan_qty || 0) - Number(row.completed_qty || 0);
  const { value } = await ElMessageBox.prompt(
    `剩余可完工 ${remain}，请输入本次完工数量`,
    '完工入库',
    {
      inputValue: String(remain),
      inputPattern: /^\d+(\.\d+)?$/,
      inputErrorMessage: '请输入有效数量',
    },
  );
  await completeWorkOrderApi(row.id, Number(value));
  ElMessage.success('完工入库完成');
  gridApi.reload();
}

async function doCancel(row: WorkOrder) {
  await ElMessageBox.confirm(`确认取消工单 ${row.number}？`, '提示', {
    type: 'warning',
  });
  await cancelWorkOrderApi(row.id);
  ElMessage.success('已取消');
  gridApi.reload();
}

const closeVisible = ref(false);
const closeTarget = ref<WorkOrder | null>(null);
const closeForm = reactive({
  remaining_action: 'return' as 'return' | 'scrap' | 'waive',
  remark: '',
});

function openClose(row: WorkOrder) {
  closeTarget.value = row;
  closeForm.remaining_action = 'return';
  closeForm.remark = '';
  closeVisible.value = true;
}

async function confirmClose() {
  const row = closeTarget.value;
  if (!row) return;
  if (closeForm.remaining_action === 'waive' && closeForm.remark.trim().length < 10) {
    ElMessage.warning('放弃余料须填写差异说明（至少10字）');
    return;
  }
  if (closeForm.remaining_action === 'waive') {
    try {
      await ElMessageBox.confirm(
        '放弃余料不会退回库存，成本留在工单。确认继续？',
        '二次确认',
        { type: 'warning' },
      );
    } catch {
      return;
    }
  }
  await closeWorkOrderApi(
    row.id,
    closeForm.remark || undefined,
    closeForm.remaining_action,
  );
  ElMessage.success('已关单');
  closeVisible.value = false;
  gridApi.reload();
  if (detailVisible.value && detail.value?.id === row.id) {
    await refreshDetail(row.id);
  }
}

async function openShortage(row?: WorkOrder) {
  const id = row?.id || detail.value?.id;
  if (!id) return;
  shortage.value = await getWorkOrderShortageApi(id);
  shortageVisible.value = true;
}

async function openCostCard(row?: WorkOrder) {
  const id = row?.id || detail.value?.id;
  if (!id) return;
  try {
    costCard.value = await getWorkOrderCostCardApi(id);
    costCardVisible.value = true;
  } catch (error: any) {
    console.error(error);
    ElMessage.error(error?.message || '加载成本卡失败');
  }
}

function rowCanIssue(row: WorkOrder) {
  return row.status === 'released' || row.status === 'processing';
}

function rowCanClose(row: WorkOrder) {
  return (
    row.status === 'completed' ||
    row.status === 'processing' ||
    row.status === 'released'
  );
}

onMounted(async () => {
  await loadOptions();
  const qId = route.query.id;
  if (typeof qId === 'string' && qId) {
    try {
      const wo = await getWorkOrderDetailApi(qId);
      await openDetail(wo);
    } catch (error) {
      console.error(error);
    }
  }
});
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建</ElButton>
        <ElButton :loading="exporting" @click="exportWorkOrders">导出 CSV</ElButton>
      </template>
      <template #cell-product="{ row }">
        {{ row.product_number }} {{ row.product_name }}
      </template>
      <template #cell-plan_complete="{ row }">
        {{ row.plan_qty }} / {{ row.completed_qty }}
      </template>
      <template #cell-material_cost="{ row }">
        {{ money(row.total_material_cost) }}
      </template>
      <template #cell-status="{ row }">
        <ElTag :type="STATUS_MAP[row.status]?.type || 'info'" size="small">
          {{
            row.status_display || STATUS_MAP[row.status]?.text || row.status
          }}
        </ElTag>
      </template>
      <template #cell-actions="{ row }">
        <ElButton link type="primary" @click="openDetail(row)">详情</ElButton>
        <ElButton
          v-if="row.status === 'draft'"
          link
          type="warning"
          @click="doRelease(row)"
        >
          下达
        </ElButton>
        <ElButton
          v-if="rowCanIssue(row)"
          link
          type="primary"
          @click="doIssue(row)"
        >
          全量领料
        </ElButton>
        <ElButton
          v-if="rowCanIssue(row)"
          link
          type="warning"
          @click="openOverIssue(row)"
        >
          超领
        </ElButton>
        <ElButton
          v-if="
            row.status === 'processing' ||
            (row.status === 'released' && row.materials_issued)
          "
          link
          type="success"
          @click="doComplete(row)"
        >
          完工
        </ElButton>
        <ElButton
          v-if="rowCanClose(row)"
          link
          type="warning"
          @click="openClose(row)"
        >
          关单
        </ElButton>
        <ElButton
          v-if="row.status === 'draft' || row.status === 'released'"
          link
          type="danger"
          @click="doCancel(row)"
        >
          取消
        </ElButton>
      </template>
    </Grid>

    <ElDialog
      v-model="createVisible"
      title="新建生产工单"
      width="560px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="工单号">
          <ElInput v-model="createForm.number" />
        </ElFormItem>
        <ElFormItem label="产成品">
          <ElSelect
            v-model="createForm.product_id"
            filterable
            clearable
            class="w-full"
            @change="onProductChange"
          >
            <ElOption
              v-for="g in goodsOptions"
              :key="g.value"
              :label="g.label"
              :value="g.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="BOM" required>
          <ElSelect v-model="createForm.bom_id" filterable class="w-full">
            <ElOption
              v-for="b in bomOptions"
              :key="b.id"
              :label="`${b.number} ${b.product_name || ''} v${b.version}`"
              :value="b.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="工艺路线">
          <ElSelect
            v-model="createForm.routing_id"
            filterable
            clearable
            class="w-full"
          >
            <ElOption
              v-for="r in routingOptions"
              :key="r.id"
              :label="`${r.number} v${r.version}`"
              :value="r.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="仓库" required>
          <ElSelect v-model="createForm.warehouse_id" filterable class="w-full">
            <ElOption
              v-for="w in warehouseOptions"
              :key="w.value"
              :label="w.label"
              :value="w.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="核算项目">
          <ElSelect
            v-model="createForm.project_id"
            filterable
            clearable
            class="w-full"
            placeholder="选择业务项目（写入核算项目ID）"
            @change="onProjectChange"
          >
            <ElOption
              v-for="p in projectOptions"
              :key="p.value"
              :label="p.label"
              :value="p.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="来源类型">
          <ElSelect v-model="createForm.source_type" class="w-full">
            <ElOption
              v-for="s in SOURCE_OPTIONS"
              :key="s.value"
              :label="s.label"
              :value="s.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="来源单号">
          <ElInput
            v-model="createForm.source_number"
            placeholder="销售订单号/计划号等"
          />
        </ElFormItem>
        <ElFormItem label="计划数量" required>
          <ElInputNumber
            v-model="createForm.plan_qty"
            :min="0.0001"
            :precision="4"
          />
        </ElFormItem>
        <ElFormItem label="计划日期">
          <ElDatePicker
            v-model="createForm.plan_date"
            type="date"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="createForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">创建</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="detailVisible"
      title="工单详情"
      width="860px"
      destroy-on-close
    >
      <div v-if="detail" class="flex flex-col gap-3">
        <div class="flex flex-wrap gap-2">
          <ElButton
            v-if="canIssue"
            type="primary"
            size="small"
            @click="buildIssueDraft('issue')"
          >
            分批领料
          </ElButton>
          <ElButton
            v-if="canReturn"
            type="warning"
            size="small"
            @click="buildIssueDraft('return')"
          >
            退料
          </ElButton>
          <ElButton size="small" @click="openShortage()">欠料分析</ElButton>
          <ElButton size="small" type="success" plain @click="openCostCard()">
            成本卡
          </ElButton>
          <ElButton
            v-if="detail && rowCanClose(detail)"
            type="danger"
            plain
            size="small"
            @click="openClose(detail)"
          >
            关单
          </ElButton>
        </div>
        <div class="grid grid-cols-2 gap-2 text-sm">
          <div>工单号：{{ detail.number }}</div>
          <div>状态：{{ detail.status_display || detail.status }}</div>
          <div>
            产成品：{{ detail.product_number }} {{ detail.product_name }}
          </div>
          <div>仓库：{{ detail.warehouse_name }}</div>
          <div>项目：{{ detail.project_name || detail.project_id || '—' }}</div>
          <div>
            来源：{{
              detail.source_type_display || detail.source_type || '手工'
            }}
            <span v-if="detail.source_number">
              / {{ detail.source_number }}</span
            >
          </div>
          <div>最近领料单：{{ detail.other_out_number || '—' }}</div>
          <div>
            工艺：{{ detail.routing_number || '—' }}
            <span v-if="detail.routing_version">
              v{{ detail.routing_version }}</span
            >
          </div>
          <div>
            计划/完工：{{ detail.plan_qty }} / {{ detail.completed_qty }}
          </div>
          <div>领料成本：{{ money(detail.total_material_cost) }}</div>
        </div>
        <div v-if="(detail.ops || []).length" class="text-sm font-medium">
          工单工序
        </div>
        <ElTable
          v-if="(detail.ops || []).length"
          :data="detail.ops || []"
          border
          size="small"
        >
          <ElTableColumn prop="seq" label="序" width="60" />
          <ElTableColumn prop="name" label="工序" min-width="120" />
          <ElTableColumn prop="work_center_name" label="工作中心" width="100" />
          <ElTableColumn
            prop="input_qty"
            label="投入"
            width="80"
            align="right"
          />
          <ElTableColumn
            prop="good_qty"
            label="合格"
            width="80"
            align="right"
          />
          <ElTableColumn
            prop="scrap_qty"
            label="不良"
            width="80"
            align="right"
          />
          <ElTableColumn prop="wip_qty" label="在制" width="80" align="right" />
          <ElTableColumn
            prop="transferable_qty"
            label="可移转"
            width="80"
            align="right"
          />
          <ElTableColumn
            prop="actual_hours"
            label="工时"
            width="80"
            align="right"
          />
          <ElTableColumn label="状态" width="90">
            <template #default="{ row }">
              {{ row.status_display || row.status }}
            </template>
          </ElTableColumn>
        </ElTable>
        <ElTable :data="detail.materials || []" border stripe>
          <ElTableColumn label="物料" min-width="180">
            <template #default="{ row }">
              {{ row.material_number }} {{ row.material_name }}
            </template>
          </ElTableColumn>
          <ElTableColumn
            prop="planned_qty"
            label="计划"
            width="100"
            align="right"
          />
          <ElTableColumn
            prop="issued_qty"
            label="已领"
            width="100"
            align="right"
          />
          <ElTableColumn label="可领" width="100" align="right">
            <template #default="{ row }">{{ remainQty(row) }}</template>
          </ElTableColumn>
          <ElTableColumn label="成本" width="110" align="right">
            <template #default="{ row }">{{ money(row.amount) }}</template>
          </ElTableColumn>
        </ElTable>

        <div class="text-sm font-medium">领退料历史</div>
        <ElTable :data="issueHistory" border stripe empty-text="暂无领退料记录">
          <ElTableColumn prop="number" label="单号" width="130" />
          <ElTableColumn label="类型" width="80" align="center">
            <template #default="{ row }">
              <ElTag
                :type="row.issue_type === 'return' ? 'warning' : 'success'"
                size="small"
              >
                {{ row.issue_type_display || row.issue_type }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="issue_date" label="日期" width="110" />
          <ElTableColumn
            prop="total_quantity"
            label="数量"
            width="90"
            align="right"
          />
          <ElTableColumn label="成本" width="100" align="right">
            <template #default="{ row }">{{
              money(row.total_amount)
            }}</template>
          </ElTableColumn>
          <ElTableColumn label="关联单据" min-width="140">
            <template #default="{ row }">
              {{ row.other_out_number || row.other_in_number || '—' }}
            </template>
          </ElTableColumn>
        </ElTable>
      </div>
    </ElDialog>

    <ElDialog
      v-model="overIssueVisible"
      :title="`超领审批 · ${overIssueWo?.number || ''}`"
      width="820px"
      destroy-on-close
    >
      <div
        class="mb-3 rounded border border-gray-100 bg-gray-50 px-3 py-2 text-xs text-gray-600"
      >
        容差内的超领不需审批（由「生产参数 · 超领容差%」控制）；超出容差必须有已批准的超领单，领料时绑定才能领出。
      </div>

      <div class="mb-2 text-sm font-medium">申请新的超领</div>
      <ElInput
        v-model="overIssueReason"
        class="mb-2"
        placeholder="申请原因（必填，例如：首件调试损耗）"
      />
      <ElTable :data="overIssueLines" border stripe size="small" max-height="220">
        <ElTableColumn prop="label" label="物料" min-width="160" />
        <ElTableColumn prop="planned" label="计划" width="80" align="right" />
        <ElTableColumn prop="issued" label="已领" width="80" align="right" />
        <ElTableColumn prop="tol_remain" label="容差内可领" width="110" align="right" />
        <ElTableColumn label="申请额外数量" width="170">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.extra"
              :min="0"
              :precision="4"
              :step="1"
              controls-position="right"
            />
          </template>
        </ElTableColumn>
      </ElTable>
      <div class="mt-2 flex justify-end">
        <ElButton type="primary" :loading="overIssueSubmitting" @click="submitOverIssue">
          提交审批
        </ElButton>
      </div>

      <div class="mt-4 mb-2 text-sm font-medium">该工单的超领单</div>
      <ElTable
        v-loading="overIssueListLoading"
        :data="overIssueList"
        border
        stripe
        size="small"
        max-height="260"
      >
        <ElTableColumn prop="number" label="单号" width="150" />
        <ElTableColumn prop="status_display" label="状态" width="90" />
        <ElTableColumn prop="reason" label="原因" min-width="130" />
        <ElTableColumn label="明细" min-width="200">
          <template #default="{ row }">
            <div v-for="l in row.lines" :key="l.material_id" class="text-xs">
              {{ l.material_number }} 额外 {{ l.extra_qty }} / 已用 {{ l.used_qty }}
            </div>
          </template>
        </ElTableColumn>
        <ElTableColumn label="审批" width="150" align="center">
          <template #default="{ row }">
            <ElButton
              v-if="row.status === 'draft'"
              link
              type="primary"
              size="small"
              :loading="overIssueActing === row.id + 'submit'"
              @click="doOverIssueAction(row, 'submit')"
            >
              提交
            </ElButton>
            <template v-if="row.status === 'pending'">
              <ElButton
                link
                type="success"
                size="small"
                :loading="overIssueActing === row.id + 'approve'"
                @click="doOverIssueAction(row, 'approve')"
              >
                批准
              </ElButton>
              <ElButton
                link
                type="danger"
                size="small"
                :loading="overIssueActing === row.id + 'reject'"
                @click="doOverIssueAction(row, 'reject')"
              >
                驳回
              </ElButton>
            </template>
            <span v-if="row.status === 'approved'" class="text-xs text-gray-400">
              {{ row.approved_by || '已批准' }}
            </span>
          </template>
        </ElTableColumn>
        <template #empty>
          <span class="text-xs text-gray-400">还没有超领单</span>
        </template>
      </ElTable>
      <template #footer>
        <ElButton @click="overIssueVisible = false">关闭</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="issueVisible"
      :title="issueMode === 'issue' ? '分批领料' : '退料'"
      width="720px"
      destroy-on-close
    >
      <div
        v-if="issueMode === 'issue' && issueLimits"
        class="mb-3 rounded border border-gray-200 bg-gray-50 px-3 py-2 text-xs text-gray-600"
      >
        <div class="flex flex-wrap items-center gap-2">
          <span>超领容差 {{ issueLimits.tolerance_pct }}%</span>
          <template v-if="issueLimits.approved_requests.length">
            <span class="text-gray-300">|</span>
            <span>绑定超领单</span>
            <ElSelect
              v-model="issueOverReqId"
              size="small"
              class="w-64"
              clearable
              placeholder="不绑定（仅容差内）"
              @change="onIssueOverReqChange"
            >
              <ElOption
                v-for="r in issueLimits.approved_requests"
                :key="r.id"
                :label="`${r.number}（${r.reason}）`"
                :value="r.id"
              />
            </ElSelect>
            <span v-if="issueOverReqId" class="text-gray-500">
              上限 = 容差内可领 + 该单剩余额度
            </span>
          </template>
          <span v-else class="text-orange-600">
            没有已批准的超领单：超出容差的数量领不出来，请先在「超领」里提交并审批。
          </span>
        </div>
      </div>

      <ElTable :data="issueLines" border stripe>
        <ElTableColumn prop="material_label" label="计划物料" min-width="160" />
        <ElTableColumn
          v-if="issueMode === 'issue'"
          label="实发"
          min-width="180"
        >
          <template #default="{ row }">
            <ElSelect
              v-model="row.actual_material_id"
              filterable
              class="w-full"
            >
              <ElOption
                v-for="opt in row.substitute_options"
                :key="opt.value"
                :label="opt.label"
                :value="opt.value"
              />
            </ElSelect>
          </template>
        </ElTableColumn>
        <ElTableColumn
          prop="planned_qty"
          label="计划"
          width="90"
          align="right"
        />
        <ElTableColumn
          prop="issued_qty"
          label="已领"
          width="90"
          align="right"
        />
        <ElTableColumn
          :label="issueMode === 'issue' ? '本次领料' : '本次退料'"
          width="160"
        >
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.quantity"
              :min="0"
              :max="row.max"
              :precision="4"
              :step="1"
              controls-position="right"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn prop="max" label="上限" width="90" align="right" />
      </ElTable>
      <template #footer>
        <ElButton @click="issueVisible = false">取消</ElButton>
        <ElButton
          type="primary"
          :loading="issueSubmitting"
          @click="submitIssueDrawer"
        >
          确认
        </ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="shortageVisible"
      title="欠料分析"
      width="820px"
      destroy-on-close
    >
      <div v-if="shortage" class="flex flex-col gap-2">
        <div class="text-sm">
          工单 {{ shortage.work_order_number }} / 仓库
          {{ shortage.warehouse_name || '—' }} /
          {{ shortage.has_shortage ? '存在欠料' : '无欠料' }}
        </div>
        <ElTable :data="shortage.lines || []" border stripe>
          <ElTableColumn label="物料" min-width="160">
            <template #default="{ row }">
              {{ row.material_number }} {{ row.material_name }}
            </template>
          </ElTableColumn>
          <ElTableColumn
            prop="planned_qty"
            label="计划"
            width="90"
            align="right"
          />
          <ElTableColumn
            prop="issued_qty"
            label="已领"
            width="90"
            align="right"
          />
          <ElTableColumn
            prop="remain_need"
            label="尚需"
            width="90"
            align="right"
          />
          <ElTableColumn
            prop="available_qty"
            label="可用"
            width="90"
            align="right"
          />
          <ElTableColumn
            prop="shortage_qty"
            label="缺口"
            width="90"
            align="right"
          />
          <ElTableColumn
            prop="suggest_purchase_qty"
            label="建议采购"
            width="100"
            align="right"
          />
        </ElTable>
      </div>
    </ElDialog>

    <ElDialog
      v-model="costCardVisible"
      title="工单成本卡"
      width="860px"
      destroy-on-close
    >
      <div v-if="costCard" class="flex flex-col gap-3">
        <div class="grid grid-cols-2 gap-2 text-sm md:grid-cols-4">
          <div>工单：{{ costCard.work_order_number }}</div>
          <div>
            产品：{{ costCard.product_number }} {{ costCard.product_name }}
          </div>
          <div>材料：{{ money(costCard.material_cost) }}</div>
          <div>人工：{{ money(costCard.labor_cost) }}</div>
          <div>制费：{{ money(costCard.overhead_cost) }}</div>
          <div>合计：{{ money(costCard.total_cost) }}</div>
          <div>
            完工约当单位成本：{{ money(costCard.equivalent?.unit_total_cost) }}
          </div>
          <div>
            在制成本：{{ money(costCard.equivalent?.wip_total_cost) }} （约当
            {{ costCard.equivalent_factor?.conversion_pct ?? '—' }}%）
          </div>
        </div>
        <div class="text-sm font-medium">领退料</div>
        <ElTable :data="costCard.issues || []" border stripe empty-text="无">
          <ElTableColumn prop="number" label="单号" width="120" />
          <ElTableColumn prop="issue_type_display" label="类型" width="80" />
          <ElTableColumn prop="issue_date" label="日期" width="110" />
          <ElTableColumn
            prop="total_amount"
            label="金额"
            width="100"
            align="right"
          />
          <ElTableColumn
            prop="other_out_number"
            label="出库单"
            min-width="120"
          />
        </ElTable>
        <div class="text-sm font-medium">报工</div>
        <ElTable :data="costCard.reports || []" border stripe empty-text="无">
          <ElTableColumn prop="number" label="单号" width="120" />
          <ElTableColumn prop="op_name" label="工序" min-width="100" />
          <ElTableColumn
            prop="labor_hours"
            label="工时"
            width="90"
            align="right"
          />
          <ElTableColumn
            prop="good_qty"
            label="合格"
            width="90"
            align="right"
          />
          <ElTableColumn prop="work_center_name" label="工作中心" width="110" />
        </ElTable>
        <div class="text-sm font-medium">分摊</div>
        <ElTable
          :data="costCard.alloc_lines || []"
          border
          stripe
          empty-text="无"
        >
          <ElTableColumn prop="alloc_number" label="分摊单" width="120" />
          <ElTableColumn prop="cost_type_display" label="类型" width="90" />
          <ElTableColumn prop="hours" label="工时" width="90" align="right" />
          <ElTableColumn prop="rate" label="费率" width="90" align="right" />
          <ElTableColumn prop="amount" label="金额" width="100" align="right" />
          <ElTableColumn prop="voucher_number" label="凭证" min-width="110" />
        </ElTable>
      </div>
    </ElDialog>

    <ElDialog
      v-model="closeVisible"
      title="关单确认"
      width="480px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="余料策略" required>
          <ElSelect v-model="closeForm.remaining_action" class="w-full">
            <ElOption label="退库（须先退净）" value="return" />
            <ElOption label="转损耗（退库后报废出库）" value="scrap" />
            <ElOption label="放弃（成本留工单）" value="waive" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem
          :label="closeForm.remaining_action === 'waive' ? '差异说明' : '关单说明'"
          :required="closeForm.remaining_action === 'waive'"
        >
          <ElInput
            v-model="closeForm.remark"
            type="textarea"
            :rows="3"
            :placeholder="
              closeForm.remaining_action === 'waive'
                ? '至少10字差异说明'
                : '可选'
            "
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="closeVisible = false">取消</ElButton>
        <ElButton type="primary" @click="confirmClose">关单</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

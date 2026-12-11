<script lang="ts" setup>
import type {
  PurchaseOrder,
  PurchaseOrderCreateInput,
  PurchaseOrderFulfillment,
} from '#/api/core/erp-purchase';
import type { GoodsItem } from '#/api/core/erp-base';
import { applyTaxProfile, presentUnitPrice, submitUnitPrice, taxedLineAmount } from '#/utils/goods-tax';
import ErpTaxRateSelect from '#/components/erp-tax-rate-select/index.vue';
import type { BusinessTicketInfo } from '#/api/core/workflow-business';

import { reactive, ref, computed, watch } from 'vue';

import { Page } from '@vben/common-ui';
import { Edit, Eye, Plus, Trash2 } from '@vben/icons';
import { useUserStore } from '@vben/stores';

import {
  ElButton,
  ElDatePicker,
  ElDialog,
  ElDivider,
  ElEmpty,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTabPane,
  ElTabs,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  createPurchaseOrderApi,
  deletePurchaseOrderApi,
  getPurchaseOrderDetailApi,
  getPurchaseOrderFulfillmentApi,
  getPurchaseOrderListApi,
  updatePurchaseOrderApi,
} from '#/api/core/erp-purchase';
import {
  getSupplierOptionsApi,
  getWarehouseOptionsApi,
  getGoodsListApi,
} from '#/api/core/erp-base';
import {
  getBusinessProjectsAllApi,
  mapBusinessProjectsToSelectOptions,
} from '#/api/core/erp-project';
import {
  approveWorkflowTicketApi,
  createBusinessTicketApi,
  getBusinessTicketApi,
  rejectWorkflowTicketApi,
} from '#/api/core/workflow-business';
import WorkflowApprovalFlow from '#/components/workflow-approval-flow/index.vue';
import AiAssistantDrawer from '#/components/ai-assistant/index.vue';
import { useZqTable } from '#/components/zq-table';
import { getUserDetailApi } from '#/api/core/user';
import { UserSelector } from '#/components/zq-form/user-selector';
import { DeptSelector } from '#/components/zq-form/dept-selector';
import {
  buildSimplePrintHtml,
  formatPrintNumber,
  openPrintWindow,
} from '#/utils/erp-print';


defineOptions({ name: 'PurchaseOrderManager' });

// 列表 API
const fetchPurchaseOrderList = async (params: any) => {
  const res = await getPurchaseOrderListApi({
    page: params.page.currentPage,
    pageSize: params.page.pageSize,
    number: params.form?.number,
    supplier_id: params.form?.supplier_id,
    warehouse_id: params.form?.warehouse_id,
    status: params.form?.status,
    handler: params.form?.handler,
    start_date: params.form?.dateRange?.[0],
    end_date: params.form?.dateRange?.[1],
  });
  return {
    items: res.items,
    total: res.total,
  };
};

// 使用 ZqTable
const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      {
        key: 'number',
        title: '采购单号',
        width: 150,
        slots: { default: 'cell-number' },
      },
      {
        key: 'supplier_name',
        title: '供应商',
        width: 150,
      },
      {
        key: 'warehouse_name',
        title: '仓库',
        width: 120,
      },
      {
        key: 'total_amount',
        title: '采购金额',
        width: 120,
        align: 'right',
        slots: { default: 'cell-total_amount' },
      },
      {
        key: 'status',
        title: '状态',
        width: 100,
        align: 'center',
        slots: { default: 'cell-status' },
      },
      {
        key: 'supplier_ack_status',
        title: '供应商确认',
        width: 110,
        align: 'center',
      },
      {
        key: 'in_status',
        title: '入库',
        width: 100,
        align: 'center',
        slots: { default: 'cell-in_status' },
      },
      {
        key: 'return_status',
        title: '退货',
        width: 100,
        align: 'center',
        slots: { default: 'cell-return_status' },
      },
      {
        key: 'handler',
        title: '经手人',
        width: 100,
      },
      {
        key: 'dept_name',
        title: '采购部门',
        width: 120,
      },
      {
        key: 'handle_time',
        title: '处理时间',
        width: 170,
        slots: { default: 'cell-handle_time' },
      },
      {
        key: 'sys_create_datetime',
        title: '创建时间',
        width: 170,
        slots: { default: 'cell-sys_create_datetime' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 280,
        fixed: 'right' as any,
        align: 'center',
        slots: { default: 'cell-actions' },
      },
    ],
    border: true,
    stripe: true,
    showSelection: true,
    showIndex: true,
    proxyConfig: {
      autoLoad: true,
      ajax: {
        query: fetchPurchaseOrderList,
      },
    },
    pagerConfig: {
      enabled: true,
      pageSize: 20,
    },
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
        label: '采购单号',
        component: 'Input',
        componentProps: {
          placeholder: '请输入采购单号',
        },
      },
      {
        fieldName: 'supplier_id',
        label: '供应商',
        component: 'Select',
        componentProps: {
          placeholder: '请选择供应商',
          options: [],
          clearable: true,
        },
      },
      {
        fieldName: 'warehouse_id',
        label: '仓库',
        component: 'Select',
        componentProps: {
          placeholder: '请选择仓库',
          options: [],
          clearable: true,
        },
      },
      {
        fieldName: 'status',
        label: '状态',
        component: 'Select',
        componentProps: {
          placeholder: '请选择状态',
          options: [
            { label: '全部', value: '' },
            { label: '草稿', value: 'draft' },
            { label: '待审核', value: 'pending' },
            { label: '已审核', value: 'approved' },
            { label: '处理中', value: 'processing' },
            { label: '已完成', value: 'completed' },
            { label: '已取消', value: 'cancelled' },
          ],
          clearable: true,
        },
      },
      {
        fieldName: 'handler',
        label: '经手人',
        component: 'UserSelector',
        componentProps: {
          placeholder: '请选择经手人',
          valueField: 'name',
        },
      },
      {
        fieldName: 'dateRange',
        label: '日期范围',
        component: 'DatePicker',
        componentProps: {
          type: 'daterange',
          'range-separator': '至',
          'start-placeholder': '开始日期',
          'end-placeholder': '结束日期',
          format: 'YYYY-MM-DD',
          'value-format': 'YYYY-MM-DD',
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

// 状态映射
type TagType = 'danger' | 'info' | 'primary' | 'success' | 'warning';
const statusMap: Record<string, { label: string; type: TagType }> = {
  draft: { label: '草稿', type: 'info' },
  pending: { label: '待审核', type: 'warning' },
  approved: { label: '已审核', type: 'success' },
  processing: { label: '处理中', type: 'primary' },
  completed: { label: '已完成', type: 'success' },
  cancelled: { label: '已取消', type: 'danger' },
};

const selectedItems = ref<PurchaseOrder[]>([]);

// 表单弹窗
const dialogVisible = ref(false);
const dialogTitle = ref('');
const isEdit = ref(false);
const editId = ref('');
const formData = reactive<PurchaseOrderCreateInput>({
  number: '',
  supplier_id: '',
  warehouse_id: '',
  handler: '',
  dept_id: '',
  project_id: '',
  project_name: '',
  handle_time: '',
  order_date: '',
  other_amount: 0,
  remark: '',
  items: [],
});
const projectOptions = ref<Array<{ label: string; value: string }>>([]);
const projectNameById = ref<Record<string, string>>({});

function onProjectChange(val: string) {
  formData.project_id = val || '';
  formData.project_name = val ? projectNameById.value[val] || '' : '';
}

const USER_ID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

watch(
  () => formData.handler,
  async (handler) => {
    if (!handler || !USER_ID_RE.test(handler)) return;
    try {
      const user = await getUserDetailApi(handler);
      if (user?.dept_id) {
        formData.dept_id = user.dept_id;
      }
    } catch (error) {
      console.error('读取经手人部门失败:', error);
    }
  },
);

// 详情弹窗
const detailDialogVisible = ref(false);
const detailActiveTab = ref<'goods' | 'approval'>('goods');
const aiAssistantVisible = ref(false);
const approvalInfo = ref<BusinessTicketInfo | null>(null);
const detailFulfillment = ref<PurchaseOrderFulfillment | null>(null);
const detailData = ref<PurchaseOrder>({
  id: '',
  number: '',
  supplier_id: '',
  supplier_name: '',
  warehouse_id: '',
  warehouse_name: '',
  handler: '',
  handle_time: '',
  other_amount: 0,
  total_amount: 0,
  status: '',
  remark: '',
  sys_create_datetime: '',
  sys_update_datetime: '',
  items: [],
});

const materialKeyword = ref('');
const materialLoading = ref(false);
type MaterialSuggestion = GoodsItem & { display_label: string };
const materialSuggestions = ref<MaterialSuggestion[]>([]);
const materialDropdownVisible = ref(false);
const activeMaterialIndex = ref(-1);
let materialSearchTimer: ReturnType<typeof setTimeout> | null = null;

// 选项数据
type OptionItem = { id: string; name: string };
const supplierOptions = ref<OptionItem[]>([]);
const warehouseOptions = ref<OptionItem[]>([]);

function handleSelectionChange(items: Record<string, any>[]) {
  selectedItems.value = items as PurchaseOrder[];
}

// 获取选项数据
async function loadOptions() {
  try {
    const [supplierRes, warehouseRes, projects] = await Promise.all([
      getSupplierOptionsApi(),
      getWarehouseOptionsApi(),
      getBusinessProjectsAllApi().catch(() => []),
    ]);
    supplierOptions.value = supplierRes || [];
    warehouseOptions.value = warehouseRes || [];
    const mapped = mapBusinessProjectsToSelectOptions(projects || []);
    projectOptions.value = mapped.options;
    projectNameById.value = mapped.nameById;

    // 更新表单选项
    const formSchema = (gridApi as any).getFormSchema?.() || [];
    const supplierSchema = formSchema.find(
      (s: any) => s.fieldName === 'supplier_id',
    );
    const warehouseSchema = formSchema.find(
      (s: any) => s.fieldName === 'warehouse_id',
    );
    if (supplierSchema) {
      supplierSchema.componentProps.options = supplierOptions.value.map((x) => ({
        label: x.name,
        value: x.id,
      }));
    }
    if (warehouseSchema) {
      warehouseSchema.componentProps.options = warehouseOptions.value.map((x) => ({
        label: x.name,
        value: x.id,
      }));
    }
  } catch (error) {
    console.error('获取选项失败:', error);
  }
}

// 新增
async function handleCreate() {
  isEdit.value = false;
  editId.value = '';
  dialogTitle.value = '创建采购单';
  resetForm();
  const info = useUserStore().userInfo;
  const userId = info?.id || info?.userId;
  if (userId) {
    formData.handler = String(userId);
  }
  
  // 获取采购单编号
  try {
    const res = await import('#/api/core/erp-purchase').then(m => m.getPurchaseOrderNumberApi());
    formData.number = res.number;
  } catch (error) {
    console.error('获取采购单编号失败:', error);
  }
  
  dialogVisible.value = true;
}

// 编辑
async function handleEdit(row: PurchaseOrder) {
  isEdit.value = true;
  editId.value = row.id;
  dialogTitle.value = '编辑采购单';

  const detail = await getPurchaseOrderDetailApi(row.id);

  // 映射 items
  const items = (detail.items || []).map((item) => ({
    ...item,
    purchase_quantity: item.quantity || item.purchase_quantity,
    purchase_price: presentUnitPrice(item.price || item.purchase_price, item),
    tax_profile_id: item.tax_profile_id || '',
    price_includes_tax: !!item.price_includes_tax,
  })) as PurchaseOrderCreateInput['items'];

  Object.assign(formData, {
    number: detail.number,
    supplier_id: detail.supplier_id,
    warehouse_id: detail.warehouse_id,
    handler: detail.handler,
    dept_id: detail.dept_id || '',
    project_id: detail.project_id || '',
    project_name: detail.project_name || '',
    handle_time: detail.handle_time,
    order_date: detail.order_date,
    other_amount: detail.other_amount,
    remark: detail.remark,
    items: items,
  });

  dialogVisible.value = true;
}

// 查看详情
async function handleView(
  row: PurchaseOrder,
  options?: { tab?: 'goods' | 'approval' },
) {
  const [detail, fulfillment] = await Promise.all([
    getPurchaseOrderDetailApi(row.id),
    getPurchaseOrderFulfillmentApi(row.id).catch(() => null),
  ]);
  detailData.value = {
    ...detail,
    items: (detail.items || []).map((item) => ({
      ...item,
      purchase_quantity: item.purchase_quantity || item.quantity,
      purchase_price: item.purchase_price || item.price,
    })),
  } as PurchaseOrder;
  detailFulfillment.value = fulfillment;
  await loadApprovalInfo(row.id);
  if (options?.tab) {
    detailActiveTab.value = options.tab;
  } else if (!detailDialogVisible.value) {
    detailActiveTab.value = 'goods';
  }
  detailDialogVisible.value = true;
}

async function loadApprovalInfo(orderId: string) {
  try {
    approvalInfo.value = await getBusinessTicketApi('purchase_order', orderId);
  } catch {
    approvalInfo.value = null;
  }
}

async function handleSubmitApproval(row: PurchaseOrder) {
  try {
    await createBusinessTicketApi({
      business_type: 'purchase_order',
      business_id: row.id,
      title: `采购订单 ${row.number}`,
      data: {
        supplier_name: row.supplier_name || '',
        total_amount: row.total_amount || 0,
      },
    });
    ElMessage.success('采购订单已提交审批');
    gridApi.reload();
    if (detailDialogVisible.value && detailData.value.id === row.id) {
      await handleView(row, { tab: 'approval' });
    }
  } catch (error) {
    console.error('提交审批失败:', error);
    ElMessage.error('提交审批失败');
  }
}

async function handleApprovalAction(action: 'approve' | 'reject') {
  if (!approvalInfo.value || !detailData.value) return;
  try {
    const result = await ElMessageBox.prompt(
      action === 'approve' ? '请输入审批意见（可为空）' : '请输入驳回原因',
      action === 'approve' ? '审批通过' : '审批驳回',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        inputPlaceholder: action === 'approve' ? '例如：同意执行' : '例如：数量需调整',
      },
    );
    if (action === 'approve') {
      await approveWorkflowTicketApi(approvalInfo.value.ticket_id, result.value || '');
      ElMessage.success('已审批通过');
    } else {
      await rejectWorkflowTicketApi(approvalInfo.value.ticket_id, result.value || '');
      ElMessage.success('已驳回');
    }
    await handleView(detailData.value);
    gridApi.reload();
  } catch {
    // ignore cancel
  }
}

// 删除
async function handleDelete(row: PurchaseOrder) {
  try {
    await ElMessageBox.confirm(
      `确定要删除采购单 "${row.number}" 吗？`,
      '删除确认',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      },
    );
    await deletePurchaseOrderApi(row.id);
    ElMessage.success('删除成功');
    gridApi.reload();
  } catch {
    // 用户取消
  }
}

// 打印
async function handlePrint(row: PurchaseOrder) {
  try {
    const detail = await getPurchaseOrderDetailApi(row.id);
    const printData: PurchaseOrder = {
      ...detail,
      items: (detail.items || []).map((item) => ({
        ...item,
        purchase_quantity: item.purchase_quantity || item.quantity,
        purchase_price: item.purchase_price || item.price,
      })),
    } as PurchaseOrder;
    const html = buildSimplePrintHtml({
      title: '采购订单',
      docNumber: printData.number || '',
      meta: [
        { label: '订单日期', value: printData.order_date || '-' },
        { label: '供应商', value: printData.supplier_name || '-' },
        { label: '仓库', value: printData.warehouse_name || '-' },
        { label: '经手人', value: printData.handler || '-' },
        { label: '采购部门', value: printData.dept_name || '-' },
        { label: '交货日期', value: printData.delivery_date || '-' },
        { label: '状态', value: statusMap[printData.status]?.label || printData.status || '-' },
      ],
      columns: [
        { title: '序号', width: '48px', align: 'center', value: (_row, index) => index + 1 },
        { title: '商品编号', width: '100px', value: (item) => item.goods_number || '-' },
        { title: '商品名称', value: (item) => item.goods_name || '' },
        {
          title: '规格',
          width: '100px',
          value: (item) => item.goods_specification || item.goods_spec || '-',
        },
        { title: '单位', width: '56px', align: 'center', value: (item) => item.unit_name || '-' },
        {
          title: '数量',
          width: '72px',
          align: 'right',
          value: (item) => formatPrintNumber(item.purchase_quantity || item.quantity),
        },
        {
          title: '单价',
          width: '80px',
          align: 'right',
          value: (item) => formatPrintNumber(presentUnitPrice(item.purchase_price || item.price, item)),
        },
        {
          title: '税率',
          width: '90px',
          align: 'right',
          value: (item) => item.tax_profile_name || `${Number(item.tax_rate || 0)}%`,
        },
        {
          title: '金额',
          width: '90px',
          align: 'right',
          value: (item) => formatPrintNumber(lineAmount(item)),
        },
      ],
      rows: printData.items || [],
      summary: [
        { label: '其他费用', value: formatPrintNumber(printData.other_amount) },
        { label: '订单合计', value: formatPrintNumber(printData.total_amount) },
      ],
      remark: printData.remark || '',
      signatures: [
        { label: '制单', value: printData.handler || '' },
        { label: '审核' },
        { label: '采购' },
        { label: '供应商确认' },
      ],
      footerLeft: `打印时间：${new Date().toLocaleString()}`,
      footerRight: '白联存根 / 红联供应商',
    });
    if (!openPrintWindow(html)) {
      ElMessage.error('浏览器拦截了打印窗口，请允许弹窗后重试');
      return;
    }
  } catch (error) {
    console.error('打印采购订单失败:', error);
    ElMessage.error('打印失败，请稍后重试');
  }
}

function normalizeHandleDate(value: unknown): string | undefined {
  if (value == null || value === '') return undefined;
  if (typeof value === 'string') {
    const trimmed = value.trim();
    return trimmed || undefined;
  }
  if (value instanceof Date) return value.toISOString().split('T')[0];
  const text = String(value).trim();
  return text || undefined;
}

function todayDateString() {
  return new Date().toISOString().split('T')[0];
}

// 保存
async function handleSave() {
  try {
    const handleTime = normalizeHandleDate(formData.handle_time);
    const orderDate =
      normalizeHandleDate(formData.order_date) || handleTime || todayDateString();

    const payload = {
      ...formData,
      handle_time: handleTime,
      order_date: orderDate,
      delivery_date: normalizeHandleDate((formData as any).delivery_date),
      other_amount: Number(formData.other_amount || 0),
      items: formData.items.map((item: any) => ({
        ...item,
        quantity: item.purchase_quantity ?? item.quantity,
        price: submitUnitPrice(item.purchase_price ?? item.price, item),
        tax_rate: item.tax_rate ?? 0,
        tax_profile_id: item.tax_profile_id || null,
      })),
    };

    if (isEdit.value) {
      await updatePurchaseOrderApi(editId.value, payload);
      ElMessage.success('更新成功');
    } else {
      await createPurchaseOrderApi(payload);
      ElMessage.success('创建成功');
    }
    dialogVisible.value = false;
    gridApi.reload();
  } catch (error) {
    console.error('保存失败:', error);
  }
}

// 重置表单
function resetForm() {
  Object.assign(formData, {
    number: '',
    supplier_id: '',
    warehouse_id: '',
    handler: '',
    dept_id: '',
    project_id: '',
    project_name: '',
    handle_time: '',
    order_date: '',
    other_amount: 0,
    remark: '',
    items: [],
  });
}

async function loadMaterialSuggestions(keyword?: string) {
  try {
    materialLoading.value = true;
    const query = (keyword ?? materialKeyword.value ?? '').trim();
    const res = await getGoodsListApi({
      page: 1,
      pageSize: 20,
      number: query || undefined,
      name: query || undefined,
      is_active: true,
      can_purchase: true,
    });
    materialSuggestions.value = (res.items || []).map((item) => ({
      ...item,
      display_label: `${item.number || ''} - ${item.name || ''}${item.specification || item.spec ? ` / ${(item.specification || item.spec)}` : ''}`,
    }));
    return materialSuggestions.value;
  } finally {
    materialLoading.value = false;
  }
}

function closeMaterialDropdown() {
  materialDropdownVisible.value = false;
  activeMaterialIndex.value = -1;
}

async function searchMaterials(keyword: string) {
  const query = keyword.trim();
  if (!query) {
    materialSuggestions.value = [];
    closeMaterialDropdown();
    return;
  }

  const list = await loadMaterialSuggestions(query);
  materialDropdownVisible.value = list.length > 0;
  activeMaterialIndex.value = list.length > 0 ? 0 : -1;
}

function handleMaterialInput(value: string) {
  materialKeyword.value = value;
  if (materialSearchTimer) {
    clearTimeout(materialSearchTimer);
  }
  materialSearchTimer = setTimeout(() => {
    void searchMaterials(value);
  }, 150);
}

function handleMaterialFocus() {
  if (materialKeyword.value.trim()) {
    void searchMaterials(materialKeyword.value);
    return;
  }
  if (materialSuggestions.value.length > 0) {
    materialDropdownVisible.value = true;
    activeMaterialIndex.value = 0;
  }
}

function handleMaterialBlur() {
  window.setTimeout(() => {
    closeMaterialDropdown();
  }, 120);
}

function moveMaterialSelection(step: number) {
  if (!materialSuggestions.value.length) return;
  if (!materialDropdownVisible.value) {
    materialDropdownVisible.value = true;
    activeMaterialIndex.value = 0;
    return;
  }

  const nextIndex = activeMaterialIndex.value + step;
  if (nextIndex < 0) {
    activeMaterialIndex.value = materialSuggestions.value.length - 1;
    return;
  }
  if (nextIndex >= materialSuggestions.value.length) {
    activeMaterialIndex.value = 0;
    return;
  }
  activeMaterialIndex.value = nextIndex;
}

function confirmMaterialSelection() {
  const target =
    materialSuggestions.value[activeMaterialIndex.value] ||
    materialSuggestions.value[0];
  if (!target) {
    ElMessage.warning('未找到可添加的物料');
    return;
  }
  handleSelectMaterial(target);
}

function handleMaterialKeydown(evt: Event | KeyboardEvent) {
  const event = evt as KeyboardEvent;
  if (event.key === 'ArrowDown') {
    event.preventDefault();
    moveMaterialSelection(1);
    return;
  }
  if (event.key === 'ArrowUp') {
    event.preventDefault();
    moveMaterialSelection(-1);
    return;
  }
  if (event.key === 'Enter') {
    event.preventDefault();
    confirmMaterialSelection();
    return;
  }
  if (event.key === 'Escape') {
    closeMaterialDropdown();
  }
}

// 选择物料
function handleSelectMaterial(goods: GoodsItem) {
  const existingItem = formData.items.find(item => item.goods_id === goods.id);
  if (existingItem) {
    ElMessage.warning('该物料已添加');
    return;
  }
  
  formData.items.push({
    goods_id: goods.id,
    goods_name: goods.name,
    goods_specification: goods.specification,
    unit_id: goods.unit_id,
    unit_name: goods.unit_name,
    quantity: 1,
    price: goods.purchase_price || 0,
    purchase_quantity: 1,
    purchase_price: goods.purchase_price || 0,
    discount_rate: 0,
    tax_profile_id: goods.input_tax_id || '',
    tax_rate: Number(goods.input_tax_rate) || 0,
    price_includes_tax: !!goods.input_price_includes_tax,
  });
  materialKeyword.value = '';
  materialSuggestions.value = [];
  closeMaterialDropdown();
}

// 删除物料
function handleRemoveMaterial(index: number) {
  formData.items.splice(index, 1);
}

function lineAmount(item: {
  purchase_quantity?: number;
  quantity?: number;
  purchase_price?: number;
  price?: number;
  tax_rate?: number;
  price_includes_tax?: boolean;
}) {
  return taxedLineAmount(
    item.purchase_quantity ?? item.quantity,
    item.purchase_price ?? item.price,
    item,
  );
}

// 计算总金额
const totalAmount = computed(() => {
  let amount = 0;
  for (const item of formData.items) {
    amount += lineAmount(item);
  }
  amount += Number(formData.other_amount || 0);
  return amount;
});

// 格式化日期
function getShipReturnTagType(status?: string): TagType {
  const typeMap: Record<string, TagType> = {
    none: 'info',
    partial: 'warning',
    full: 'success',
  };
  return typeMap[status || 'none'] || 'info';
}

function getInStatusText(status?: string) {
  const map: Record<string, string> = {
    none: '未入库',
    partial: '部分入库',
    full: '全部入库',
  };
  return map[status || 'none'] || status || '未入库';
}

function getReturnStatusText(status?: string) {
  const map: Record<string, string> = {
    none: '未退货',
    partial: '部分退货',
    full: '全部退货',
  };
  return map[status || 'none'] || status || '未退货';
}

function fulfillmentLine(itemId?: string) {
  if (!itemId || !detailFulfillment.value?.items?.length) return null;
  return (
    detailFulfillment.value.items.find(
      (x) => x.purchase_order_item_id === String(itemId),
    ) || null
  );
}

function formatDate(dateStr?: string): string {
  if (!dateStr) return '-';
  return new Date(dateStr).toLocaleString();
}

// 格式化金额
function formatAmount(amount: number | string | null | undefined): string {
  const n = typeof amount === 'number' ? amount : Number(amount ?? 0);
  if (!Number.isFinite(n)) return '¥0.00';
  return `¥${n.toFixed(2)}`;
}

function getDetailItemCount() {
  return detailData.value.items?.length || 0;
}

function getDetailTotalQuantity() {
  return (detailData.value.items || []).reduce((sum, item) => {
    return sum + Number(item.purchase_quantity || item.quantity || 0);
  }, 0);
}

// 初始化
loadOptions();
</script>

<template>
  <Page auto-content-height>
    <Grid @selection-change="handleSelectionChange">
      <!-- 工具栏操作 -->
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          新建采购单
        </ElButton>
      </template>

      <!-- 采购单号列 -->
      <template #cell-number="{ row }">
        <ElButton link type="primary" @click="handleView(row)">
          {{ row.number }}
        </ElButton>
      </template>

      <!-- 采购金额列 -->
      <template #cell-total_amount="{ row }">
        {{ formatAmount(row.total_amount || 0) }}
      </template>

      <!-- 状态列 -->
      <template #cell-status="{ row }">
        <ElTag :type="statusMap[row.status]?.type || 'info'" size="small">
          {{ statusMap[row.status]?.label || row.status }}
        </ElTag>
      </template>

      <template #cell-in_status="{ row }">
        <ElTag :type="getShipReturnTagType(row.in_status)" size="small">
          {{ row.in_status_label || getInStatusText(row.in_status) }}
        </ElTag>
      </template>

      <template #cell-return_status="{ row }">
        <ElTag :type="getShipReturnTagType(row.return_status)" size="small">
          {{ row.return_status_label || getReturnStatusText(row.return_status) }}
        </ElTag>
      </template>

      <!-- 处理时间列 -->
      <template #cell-handle_time="{ row }">
        {{ formatDate(row.handle_time) }}
      </template>

      <!-- 创建时间列 -->
      <template #cell-sys_create_datetime="{ row }">
        {{ formatDate(row.sys_create_datetime) }}
      </template>

      <!-- 操作列 -->
      <template #cell-actions="{ row }">
        <ElButton
          v-if="row.status === 'draft'"
          link
          type="primary"
          :icon="Edit"
          @click="handleEdit(row)"
        >
          编辑
        </ElButton>
        <ElButton link type="info" :icon="Eye" @click="handleView(row)">
          详情
        </ElButton>
        <ElButton
          v-if="row.status === 'draft'"
          link
          type="warning"
          @click="handleSubmitApproval(row)"
        >
          提交审批
        </ElButton>
        <ElButton link type="success" @click="handlePrint(row)">
          打印
        </ElButton>
        <ElButton link type="danger" :icon="Trash2" @click="handleDelete(row)">
          删除
        </ElButton>
      </template>
    </Grid>

    <!-- 编辑弹窗 -->
    <ElDialog v-model="dialogVisible" :title="dialogTitle" width="1000px">
      <ElForm :model="formData" label-width="100px">
        <div class="grid grid-cols-1 gap-x-4 md:grid-cols-2">
          <ElFormItem label="采购单号" required>
            <ElInput v-model="formData.number" placeholder="请输入采购单号" disabled />
          </ElFormItem>
          <ElFormItem label="供应商" required>
            <ElSelect v-model="formData.supplier_id" placeholder="请选择供应商" style="width: 100%">
              <ElOption
                v-for="supplier in supplierOptions"
                :key="supplier.id"
                :label="supplier.name"
                :value="supplier.id"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="仓库" required>
            <ElSelect v-model="formData.warehouse_id" placeholder="请选择仓库" style="width: 100%">
              <ElOption
                v-for="warehouse in warehouseOptions"
                :key="warehouse.id"
                :label="warehouse.name"
                :value="warehouse.id"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="经手人">
            <UserSelector
              v-model="formData.handler"
              auto-current-user
              placeholder="请选择经手人"
              style="width: 100%"
            />
          </ElFormItem>
          <ElFormItem label="采购部门">
            <DeptSelector
              v-model="formData.dept_id"
              placeholder="请选择采购部门"
              style="width: 100%"
            />
          </ElFormItem>
          <ElFormItem label="项目">
            <ElSelect
              v-model="formData.project_id"
              clearable
              filterable
              placeholder="请选择项目"
              style="width: 100%"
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
          <ElFormItem label="处理时间">
            <ElDatePicker
              v-model="formData.handle_time"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="请选择处理时间"
              style="width: 100%"
            />
          </ElFormItem>
          <ElFormItem label="其他费用">
            <ElInputNumber v-model="formData.other_amount" :min="0" :precision="2" style="width: 100%" />
          </ElFormItem>
          <ElFormItem label="备注" class="md:col-span-2">
            <ElInput
              v-model="formData.remark"
              type="textarea"
              :rows="2"
              placeholder="请输入备注"
            />
          </ElFormItem>
        </div>
        
        <ElDivider content-position="left">物料清单</ElDivider>
        
        <ElTable :data="formData.items" border>
          <ElTableColumn type="index" width="50" label="序号" />
          <ElTableColumn prop="goods_name" label="物料名称" />
          <ElTableColumn prop="goods_specification" label="规格" />
          <ElTableColumn prop="unit_name" label="单位" />
          <ElTableColumn label="采购数量">
            <template #default="{ row }">
              <ElInputNumber v-model="row.purchase_quantity" :min="0" :precision="2" />
            </template>
          </ElTableColumn>
          <ElTableColumn label="采购价格" width="140">
            <template #default="{ row }">
              <ElInputNumber v-model="row.purchase_price" :min="0" :precision="2" />
            </template>
          </ElTableColumn>
          <ElTableColumn label="税率" width="220">
            <template #default="{ row }">
              <ErpTaxRateSelect
                v-model="row.tax_profile_id"
                @change="(tax) => applyTaxProfile(row, tax, 'purchase_price')"
              />
            </template>
          </ElTableColumn>
          <ElTableColumn label="小计" width="120">
            <template #default="{ row }">
              {{ formatAmount(lineAmount(row)) }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="操作" width="80">
            <template #default="{ $index }">
              <ElButton link type="danger" @click="handleRemoveMaterial($index)">删除</ElButton>
            </template>
          </ElTableColumn>
        </ElTable>

        <div class="mt-4 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div class="rounded-lg border border-[var(--el-border-color-lighter)] bg-[var(--el-fill-color-lighter)] px-4 py-3">
            <div class="text-xs text-[var(--el-text-color-secondary)]">单据总金额</div>
            <div class="mt-1 text-[22px] font-semibold text-[var(--el-color-warning)]">
              {{ formatAmount(totalAmount) }}
            </div>
            <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">
              已录入 {{ formData.items.length }} 条物料明细
            </div>
          </div>

          <div class="relative w-full max-w-[420px] rounded-lg border border-[var(--el-border-color-lighter)] bg-white px-4 py-3 shadow-sm">
            <div class="mb-2 flex items-center justify-between">
              <div class="text-sm font-medium text-[var(--el-text-color-primary)]">
                快捷添加物料
              </div>
              <div class="text-xs text-[var(--el-text-color-secondary)]">
                上下键选择，回车确认
              </div>
            </div>
            <ElInput
              v-model="materialKeyword"
              clearable
              placeholder="输入物料编号或名称"
              @input="handleMaterialInput"
              @focus="handleMaterialFocus"
              @blur="handleMaterialBlur"
              @keydown="handleMaterialKeydown"
            />
            <div
              v-if="materialDropdownVisible"
              class="absolute left-4 right-4 top-[calc(100%-6px)] z-50 mt-1 max-h-72 overflow-auto rounded-md border border-[var(--el-border-color)] bg-white shadow-lg"
            >
              <div
                v-for="(item, index) in materialSuggestions"
                :key="item.id"
                class="cursor-pointer border-b border-[var(--el-border-color-lighter)] px-3 py-2 last:border-b-0"
                :class="
                  index === activeMaterialIndex
                    ? 'bg-[var(--el-color-primary-light-9)] text-[var(--el-color-primary)]'
                    : 'bg-white'
                "
                @mousedown.prevent="handleSelectMaterial(item)"
                @mouseenter="activeMaterialIndex = index"
              >
                <div class="text-sm font-medium">
                  {{ item.name || '-' }}
                </div>
                <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">
                  编号：{{ item.number || '-' }}
                  <span v-if="item.specification || item.spec">
                    / 规格：{{ item.specification || item.spec }}
                  </span>
                  <span v-if="item.unit_name"> / 单位：{{ item.unit_name }}</span>
                </div>
              </div>
            </div>
            <div class="mt-2 text-xs text-[var(--el-text-color-secondary)]">
              适合连续录单，输入关键字后会自动出现候选
            </div>
          </div>
        </div>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" @click="handleSave">保存</ElButton>
      </template>
    </ElDialog>

    <!-- 详情弹窗 -->
    <ElDialog v-model="detailDialogVisible" title="采购单详情" width="1080px" class="purchase-detail-dialog">
      <div class="purchase-detail">
        <div class="purchase-detail__hero">
          <div class="purchase-detail__hero-main">
            <div class="purchase-detail__eyebrow">采购业务详情</div>
            <div class="purchase-detail__number-row">
              <div class="purchase-detail__number">{{ detailData.number || '-' }}</div>
              <ElTag :type="statusMap[detailData.status]?.type || 'info'" size="large">
                {{ statusMap[detailData.status]?.label || detailData.status || '-' }}
              </ElTag>
            </div>
            <div class="purchase-detail__hero-meta">
              <span>供应商：{{ detailData.supplier_name || '-' }}</span>
              <span>仓库：{{ detailData.warehouse_name || '-' }}</span>
              <span>经手人：{{ detailData.handler || '-' }}</span>
              <span>采购部门：{{ detailData.dept_name || '-' }}</span>
              <span>
                入库：{{
                  detailFulfillment?.in_status_label ||
                  detailData.in_status_label ||
                  getInStatusText(detailFulfillment?.in_status || detailData.in_status)
                }}
              </span>
              <span>
                退货：{{
                  detailFulfillment?.return_status_label ||
                  detailData.return_status_label ||
                  getReturnStatusText(
                    detailFulfillment?.return_status || detailData.return_status,
                  )
                }}
              </span>
              <span>处理时间：{{ formatDate(detailData.handle_time) }}</span>
              <span>创建时间：{{ formatDate(detailData.sys_create_datetime) }}</span>
            </div>
            <div class="purchase-detail__hero-note">
              <div class="purchase-detail__hero-note-label">备注说明</div>
              <div class="purchase-detail__hero-note-text">
                {{ detailData.remark || '暂无备注信息' }}
              </div>
            </div>
          </div>

          <div class="purchase-detail__hero-side">
            <div class="purchase-detail__hero-kpi">
              <div class="purchase-detail__hero-label">订单总金额</div>
              <div class="purchase-detail__hero-value">
                {{ formatAmount(detailData.total_amount || 0) }}
              </div>
              <div class="purchase-detail__hero-sub">
                其他费用 {{ formatAmount(detailData.other_amount || 0) }}
              </div>
            </div>

            <div class="purchase-detail__hero-stats">
              <div class="purchase-detail__hero-stat">
                <span>商品条数</span>
                <strong>{{ getDetailItemCount() }}</strong>
              </div>
              <div class="purchase-detail__hero-stat">
                <span>采购总数量</span>
                <strong>{{ getDetailTotalQuantity() }}</strong>
              </div>
              <div class="purchase-detail__hero-stat">
                <span>已入库</span>
                <strong>
                  {{
                    detailFulfillment?.received_quantity ??
                    detailData.received_quantity ??
                    0
                  }}
                </strong>
              </div>
              <div class="purchase-detail__hero-stat">
                <span>已退货</span>
                <strong>
                  {{
                    detailFulfillment?.returned_quantity ??
                    detailData.returned_quantity ??
                    0
                  }}
                </strong>
              </div>
            </div>
          </div>
        </div>

        <ElTabs v-model="detailActiveTab" class="purchase-detail__tabs">
          <ElTabPane name="goods">
            <template #label>
              <span class="purchase-detail__tab-label">
                采购详情
                <span class="purchase-detail__tab-count">{{ getDetailItemCount() }}</span>
              </span>
            </template>
            <div class="purchase-detail__panel">
              <div class="purchase-detail__panel-header">
                <div class="purchase-detail__panel-title">物料清单</div>
                <div class="purchase-detail__panel-extra">
                  共 {{ getDetailItemCount() }} 条
                </div>
              </div>
              <ElTable :data="detailData.items" border stripe max-height="420">
                <ElTableColumn type="index" width="56" label="序号" align="center" />
                <ElTableColumn prop="goods_name" label="物料名称" min-width="160" />
                <ElTableColumn prop="goods_specification" label="规格" min-width="120" />
                <ElTableColumn prop="unit_name" label="单位" width="80" align="center" />
                <ElTableColumn label="采购数量" width="100" align="right">
                  <template #default="{ row }">
                    {{ row.purchase_quantity || row.quantity || 0 }}
                  </template>
                </ElTableColumn>
                <ElTableColumn label="已入库" width="90" align="right">
                  <template #default="{ row }">
                    {{ fulfillmentLine(row.id)?.received_quantity || 0 }}
                  </template>
                </ElTableColumn>
                <ElTableColumn label="已退货" width="90" align="right">
                  <template #default="{ row }">
                    {{ fulfillmentLine(row.id)?.returned_quantity || 0 }}
                  </template>
                </ElTableColumn>
                <ElTableColumn label="待入库" width="90" align="right">
                  <template #default="{ row }">
                    {{
                      fulfillmentLine(row.id)?.remaining_quantity ??
                      (row.purchase_quantity || row.quantity || 0)
                    }}
                  </template>
                </ElTableColumn>
                <ElTableColumn label="采购单价" width="120" align="right">
                  <template #default="{ row }">
                    {{ formatAmount(presentUnitPrice(row.purchase_price || row.price || 0, row)) }}
                  </template>
                </ElTableColumn>
                <ElTableColumn label="税率" min-width="160">
                  <template #default="{ row }">
                    {{ row.tax_profile_name || `${Number(row.tax_rate || 0)}%` }}
                  </template>
                </ElTableColumn>
                <ElTableColumn label="小计金额" width="130" align="right">
                  <template #default="{ row }">
                    {{ formatAmount(lineAmount(row)) }}
                  </template>
                </ElTableColumn>
                <ElTableColumn prop="remark" label="备注" min-width="120">
                  <template #default="{ row }">
                    {{ row.remark || '-' }}
                  </template>
                </ElTableColumn>
              </ElTable>
            </div>
          </ElTabPane>

          <ElTabPane name="approval">
            <template #label>
              <span class="purchase-detail__tab-label">
                审批流程
                <ElTag
                  v-if="approvalInfo"
                  size="small"
                  effect="plain"
                  type="warning"
                  class="purchase-detail__tab-tag"
                >
                  已发起
                </ElTag>
                <ElTag
                  v-else-if="detailData.status === 'draft'"
                  size="small"
                  effect="plain"
                  type="info"
                  class="purchase-detail__tab-tag"
                >
                  未提交
                </ElTag>
              </span>
            </template>
            <div class="purchase-detail__panel purchase-detail__panel--approval">
              <WorkflowApprovalFlow
                v-if="approvalInfo"
                :approval-info="approvalInfo"
                :can-submit="false"
                @approve="handleApprovalAction('approve')"
                @reject="handleApprovalAction('reject')"
              />
              <div v-else class="purchase-detail__approval-empty">
                <ElEmpty
                  :description="
                    detailData.status === 'draft'
                      ? '当前为草稿，提交后将进入审批流程'
                      : '暂无审批记录'
                  "
                  :image-size="72"
                >
                  <ElButton
                    v-if="detailData.status === 'draft'"
                    type="primary"
                    @click="handleSubmitApproval(detailData)"
                  >
                    提交审批
                  </ElButton>
                </ElEmpty>
              </div>
            </div>
          </ElTabPane>
        </ElTabs>
      </div>
      
      <template #footer>
        <ElButton @click="detailDialogVisible = false">关闭</ElButton>
        <ElButton
          type="success"
          plain
          :disabled="!detailData.id"
          @click="aiAssistantVisible = true"
        >
          AI 助手
        </ElButton>
        <ElButton type="primary" @click="handlePrint(detailData)">打印</ElButton>
      </template>
    </ElDialog>

    <AiAssistantDrawer
      v-model="aiAssistantVisible"
      agent-key="purchase"
      business-type="purchase_order"
      :business-id="detailData.id"
      :business-number="detailData.number"
      :title="`采购助手 · ${detailData.number || ''}`"
    />

  </Page>
</template>

<style scoped>
.purchase-detail {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.purchase-detail__hero {
  display: flex;
  justify-content: space-between;
  gap: 24px;
  padding: 20px 22px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 18px;
  background:
    linear-gradient(135deg, rgb(245 248 255 / 95%) 0%, rgb(255 255 255 / 100%) 55%),
    linear-gradient(180deg, rgb(64 158 255 / 6%) 0%, transparent 100%);
}

.purchase-detail__hero-main {
  flex: 1;
  min-width: 0;
}

.purchase-detail__eyebrow {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  letter-spacing: 0.08em;
}

.purchase-detail__number-row {
  margin-top: 8px;
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.purchase-detail__number {
  color: var(--el-text-color-primary);
  font-size: 28px;
  font-weight: 700;
  line-height: 1.2;
}

.purchase-detail__hero-meta {
  margin-top: 12px;
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  color: var(--el-text-color-regular);
  font-size: 13px;
}

.purchase-detail__hero-note {
  margin-top: 16px;
  padding: 14px 16px;
  border-radius: 14px;
  background: rgb(255 255 255 / 72%);
  border: 1px dashed rgb(64 158 255 / 20%);
}

.purchase-detail__hero-note-label {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.purchase-detail__hero-note-text {
  margin-top: 8px;
  color: var(--el-text-color-primary);
  font-size: 14px;
  line-height: 1.7;
  word-break: break-word;
}

.purchase-detail__hero-side {
  width: 320px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.purchase-detail__hero-kpi,
.purchase-detail__hero-stats {
  padding: 16px 18px;
  border-radius: 16px;
  background: rgb(255 255 255 / 88%);
  border: 1px solid rgb(64 158 255 / 12%);
  box-shadow: 0 10px 24px rgb(31 35 41 / 6%);
}

.purchase-detail__hero-label {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.purchase-detail__hero-value {
  margin-top: 8px;
  color: var(--el-color-warning);
  font-size: 28px;
  font-weight: 700;
  line-height: 1.2;
}

.purchase-detail__hero-sub {
  margin-top: 6px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.purchase-detail__tabs {
  margin-top: 2px;
}

.purchase-detail__tabs :deep(.el-tabs__header) {
  margin-bottom: 12px;
}

.purchase-detail__tabs :deep(.el-tabs__nav-wrap::after) {
  height: 1px;
}

.purchase-detail__tab-label {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.purchase-detail__tab-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 20px;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--el-fill-color);
  color: var(--el-text-color-secondary);
  font-size: 12px;
  line-height: 1;
}

.purchase-detail__tab-tag {
  margin-left: 2px;
}

.purchase-detail__panel {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 16px;
  background: var(--el-fill-color-blank);
  box-shadow: 0 10px 24px rgb(31 35 41 / 4%);
  padding: 18px 20px;
}

.purchase-detail__panel--approval {
  min-height: 280px;
}

.purchase-detail__approval-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 260px;
}

.purchase-detail__panel-title {
  color: var(--el-text-color-primary);
  font-size: 16px;
  font-weight: 700;
}

.purchase-detail__panel-header {
  margin-bottom: 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.purchase-detail__panel-extra {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.purchase-detail__hero-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.purchase-detail__hero-stat {
  padding: 12px 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.purchase-detail__hero-stat:nth-last-child(-n + 2) {
  border-bottom: none;
  padding-bottom: 0;
}

.purchase-detail__hero-stat span {
  display: block;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.purchase-detail__hero-stat strong {
  display: block;
  margin-top: 6px;
  color: var(--el-text-color-primary);
  font-size: 15px;
  font-weight: 700;
  line-height: 1.5;
  word-break: break-word;
}

@media (max-width: 960px) {
  .purchase-detail__hero,
  .purchase-detail__hero-stats {
    grid-template-columns: 1fr;
  }

  .purchase-detail__hero {
    flex-direction: column;
  }

  .purchase-detail__hero-side {
    width: 100%;
  }
}
</style>

<script lang="ts" setup>
import type { SalesOrder, SalesOrderFulfillment } from '#/api/core/sales';
import type { BusinessTicketInfo } from '#/api/core/workflow-business';

import { ref, h } from 'vue';

import DocChainModal from '../components/doc-chain-modal.vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElAlert,
  ElButton,
  ElCheckbox,
  ElDialog,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  getSalesOrderListApi,
  getSalesOrderDetailApi,
  getSalesOrderFulfillmentApi,
  getMergeCandidatesApi,
  mergeSalesOrdersApi,
  splitSalesOrderApi,
} from '#/api/core/sales';
import { useZqTable } from '#/components/zq-table';
import { getAllClientApi, getAllWarehouseApi } from '#/api/core/erp-base';
import {
  approveWorkflowTicketApi,
  createBusinessTicketApi,
  getBusinessTicketApi,
  rejectWorkflowTicketApi,
} from '#/api/core/workflow-business';
import {
  buildSimplePrintHtml,
  formatPrintNumber,
  openPrintWindow,
} from '#/utils/erp-print';
import { formatDetailAmount, formatDetailDate, formatDetailNumber } from '#/utils/erp-detail';
import ErpDetailView from '#/components/erp-detail-view/index.vue';
import WorkflowApprovalFlow from '#/components/workflow-approval-flow/index.vue';
import SalesOrderFormModal from './modules/sales-order-form-modal.vue';

defineOptions({ name: 'SalesOrderList' });

const formModalRef = ref<InstanceType<typeof SalesOrderFormModal>>();
const detailVisible = ref(false);
const detailData = ref<SalesOrder>();
const detailFulfillment = ref<SalesOrderFulfillment | null>(null);
const approvalInfo = ref<BusinessTicketInfo | null>(null);

const statusOptions = [
  { label: '草稿', value: 'draft' },
  { label: '待审核', value: 'pending' },
  { label: '已审核', value: 'approved' },
  { label: '处理中', value: 'processing' },
  { label: '已完成', value: 'completed' },
  { label: '已取消', value: 'cancelled' },
];

const clientOptions = ref<any[]>([]);
const warehouseOptions = ref<any[]>([]);

const searchFormSchema = [
  {
    component: 'Input',
    fieldName: 'number',
    label: '订单编号',
    componentProps: {
      placeholder: '请输入订单编号',
    },
  },
  {
    component: 'Select',
    fieldName: 'client_id',
    label: '客户',
    componentProps: {
      options: clientOptions.value,
      placeholder: '请选择客户',
    },
  },
  {
    component: 'Select',
    fieldName: 'warehouse_id',
    label: '仓库',
    componentProps: {
      options: warehouseOptions.value,
      placeholder: '请选择仓库',
    },
  },
  {
    component: 'Select',
    fieldName: 'status',
    label: '状态',
    componentProps: {
      options: statusOptions,
      placeholder: '请选择状态',
    },
  },
];

const [Table, tableApi] = useZqTable({
  gridOptions: {
    columns: [
    {
      key: 'number',
      label: '订单编号',
      width: 140,
    },
    {
      key: 'order_date',
      label: '订单日期',
      width: 120,
    },
    {
      key: 'client_name',
      label: '客户',
      width: 150,
    },
    {
      key: 'warehouse_name',
      label: '仓库',
      width: 120,
    },
    {
      key: 'total_amount',
      label: '订单金额',
      width: 120,
      align: 'right',
    },
    {
      key: 'received_amount',
      label: '已收金额',
      width: 120,
      align: 'right',
    },
    {
      key: 'status',
      label: '状态',
      width: 100,
      align: 'center',
      cellRenderer: ({ row, rowData }: any) => {
        const currentRow = row || rowData;
        if (!currentRow) {
          return '-';
        }
        return h(ElTag, {
          type: getStatusType(currentRow.status),
          size: 'small',
        }, () => getStatusText(currentRow.status));
      },
    },
    {
      key: 'out_status',
      label: '出库',
      width: 100,
      align: 'center',
      cellRenderer: ({ row, rowData }: any) => {
        const currentRow = row || rowData;
        if (!currentRow) return '-';
        return h(
          ElTag,
          { type: getShipReturnTagType(currentRow.out_status), size: 'small' },
          () => currentRow.out_status_label || getOutStatusText(currentRow.out_status),
        );
      },
    },
    {
      key: 'return_status',
      label: '退货',
      width: 100,
      align: 'center',
      cellRenderer: ({ row, rowData }: any) => {
        const currentRow = row || rowData;
        if (!currentRow) return '-';
        return h(
          ElTag,
          { type: getShipReturnTagType(currentRow.return_status), size: 'small' },
          () => currentRow.return_status_label || getReturnStatusText(currentRow.return_status),
        );
      },
    },
    {
      key: 'remark',
      label: '备注',
      minWidth: 150,
    },
    {
      key: 'sys_create_datetime',
      label: '创建时间',
      width: 160,
    },
    {
      key: 'actions',
      label: '操作',
      width: 200,
      fixed: 'right' as any,
      align: 'center',
      cellRenderer: ({ row, rowData }: any) => {
        const currentRow = row || rowData;
        if (!currentRow) {
          return '-';
        }
        return h('div', { class: 'flex items-center gap-2' }, [
          h(ElButton, {
            link: true,
            type: 'primary',
            onClick: () => handleDetail(currentRow),
          }, () => '详情'),
          h(ElButton, {
            link: true,
            type: 'success',
            onClick: () => handlePrint(currentRow),
          }, () => '打印'),
          (currentRow.status === 'draft') && h(ElButton, {
            link: true,
            type: 'primary',
            onClick: () => handleEdit(currentRow),
          }, () => '编辑'),
          currentRow.status === 'draft' && h(ElButton, {
            link: true,
            type: 'warning',
            onClick: () => handleSubmitApproval(currentRow),
          }, () => '提交审批'),
          ['approved', 'processing'].includes(currentRow.status) && h(ElButton, {
            link: true,
            type: 'warning',
            onClick: () => openSplit(currentRow),
          }, () => '拆单'),
          ['approved', 'processing'].includes(currentRow.status) && h(ElButton, {
            link: true,
            type: 'primary',
            onClick: () => openMerge(currentRow),
          }, () => '合并'),
          h(ElButton, {
            link: true,
            type: 'info',
            onClick: () => openChain(currentRow),
          }, () => '链路'),
        ]);
      },
    },
    ],
    border: true,
    stripe: true,
    pagerConfig: { pageSize: 20 },
    proxyConfig: {
      ajax: {
        query: async (params: any) => {
          const res = await getSalesOrderListApi({
            page: params.page.currentPage,
            pageSize: params.page.pageSize,
            number: params.form?.number,
            client_id: params.form?.client_id,
            warehouse_id: params.form?.warehouse_id,
            status: params.form?.status,
          });
          return { items: res.items, total: res.total };
        },
      },
    },
    toolbarConfig: {
      search: true,
      refresh: true,
      zoom: true,
      custom: true,
    },
  },
  formOptions: {
    schema: searchFormSchema,
    showCollapseButton: false,
    submitOnChange: false,
  },
});

function getStatusType(status: string) {
  const typeMap: Record<string, any> = {
    draft: 'info',
    pending: 'warning',
    approved: 'success',
    processing: 'primary',
    completed: 'success',
    cancelled: 'danger',
  };
  return typeMap[status] || 'info';
}

function getStatusText(status: string) {
  const option = statusOptions.find((item) => item.value === status);
  return option?.label || status;
}

function getShipReturnTagType(status?: string) {
  const typeMap: Record<string, 'info' | 'warning' | 'success'> = {
    none: 'info',
    partial: 'warning',
    full: 'success',
  };
  return typeMap[status || 'none'] || 'info';
}

function getOutStatusText(status?: string) {
  const map: Record<string, string> = {
    none: '未出库',
    partial: '部分出库',
    full: '全部出库',
  };
  return map[status || 'none'] || status || '未出库';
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
    detailFulfillment.value.items.find((x) => x.sales_order_item_id === String(itemId)) || null
  );
}

function handleCreate() {
  formModalRef.value?.open();
}

function handleEdit(row: SalesOrder) {
  formModalRef.value?.open(row);
}

// S121c/审计#06：单据链路时间线
const chainVisible = ref(false);
const chainOrderId = ref('');
function openChain(row: SalesOrder) {
  chainOrderId.value = row.id;
  chainVisible.value = true;
}

async function handleDetail(row: SalesOrder) {
  try {
    const [detail, fulfillment] = await Promise.all([
      getSalesOrderDetailApi(row.id),
      getSalesOrderFulfillmentApi(row.id).catch(() => null),
    ]);
    detailData.value = detail;
    detailFulfillment.value = fulfillment;
    await loadApprovalInfo(row.id);
    detailVisible.value = true;
  } catch {
    ElMessage.error('获取详情失败');
  }
}

async function handlePrint(row: SalesOrder) {
  if (!row?.id) {
    ElMessage.error('当前销售订单缺少主键，无法打印');
    return;
  }
  try {
    const detail = await getSalesOrderDetailApi(row.id);
    const html = buildSimplePrintHtml({
      title: '销售订单',
      docNumber: detail.number || '',
      meta: [
        { label: '订单日期', value: detail.order_date || '-' },
        { label: '客户', value: detail.client_name || '-' },
        { label: '仓库', value: detail.warehouse_name || '-' },
        { label: '交货日期', value: detail.delivery_date || '-' },
        { label: '联系人', value: detail.contact || '-' },
        { label: '状态', value: getStatusText(detail.status || '') },
      ],
      columns: [
        { title: '序号', width: '48px', align: 'center', value: (_row, index) => index + 1 },
        { title: '商品编号', width: '100px', value: (item) => item.goods_number || '-' },
        { title: '商品名称', value: (item) => item.goods_name || '' },
        { title: '规格', width: '100px', value: (item) => item.goods_spec || '-' },
        { title: '单位', width: '56px', align: 'center', value: (item) => item.unit_name || '-' },
        {
          title: '数量',
          width: '72px',
          align: 'right',
          value: (item) => formatPrintNumber(item.quantity ?? item.sales_quantity),
        },
        {
          title: '单价',
          width: '80px',
          align: 'right',
          value: (item) => formatPrintNumber(item.sales_price ?? item.price),
        },
        { title: '金额', width: '90px', align: 'right', value: (item) => formatPrintNumber(item.total_amount) },
      ],
      rows: detail.items || [],
      summary: [
        { label: '已收金额', value: formatPrintNumber(detail.received_amount) },
        { label: '订单合计', value: formatPrintNumber(detail.total_amount) },
      ],
      remark: detail.remark || '',
      signatures: [
        { label: '制单' },
        { label: '审核' },
        { label: '业务' },
        { label: '客户确认' },
      ],
      footerLeft: `打印时间：${new Date().toLocaleString()}`,
      footerRight: '白联存根 / 红联客户',
    });
    if (!openPrintWindow(html)) {
      ElMessage.error('浏览器拦截了打印窗口，请允许弹窗后重试');
      return;
    }
  } catch (error) {
    console.error('打印销售订单失败', error);
    ElMessage.error('打印失败，请稍后重试');
  }
}

async function loadApprovalInfo(orderId: string) {
  try {
    approvalInfo.value = await getBusinessTicketApi('sales_order', orderId);
  } catch {
    approvalInfo.value = null;
  }
}

function getApprovalStatusText(status: number) {
  const statusMap: Record<number, string> = {
    0: '待审批',
    1: '已通过',
    2: '已拒绝',
    3: '已转交',
    4: '已跳过',
  };
  return statusMap[status] || '未知';
}

function getApprovalStatusType(status: number) {
  const statusMap: Record<number, 'danger' | 'info' | 'success' | 'warning'> = {
    0: 'warning',
    1: 'success',
    2: 'danger',
    3: 'info',
    4: 'info',
  };
  return statusMap[status] || 'info';
}

// ==================== S32 拆单 ====================
const splitVisible = ref(false);
const splitOrder = ref<SalesOrder | null>(null);
const splitLines = ref<{ item_id: string; goods_name: string; quantity: number; splitQty: number }[]>([]);
const splitting = ref(false);

async function openSplit(row: SalesOrder) {
  const detail = await getSalesOrderDetailApi(row.id);
  splitOrder.value = row;
  splitLines.value = (detail.items || []).map((it: any) => ({
    item_id: it.id,
    goods_name: it.goods_name || it.goods_number || it.goods_id,
    quantity: Number(it.quantity),
    splitQty: 0,
  }));
  splitVisible.value = true;
}

async function submitSplit() {
  const row = splitOrder.value;
  if (!row) return;
  const allocations = splitLines.value
    .filter((l) => l.splitQty > 0)
    .map((l) => ({ item_id: l.item_id, quantity: l.splitQty }));
  if (!allocations.length) {
    ElMessage.warning('请至少填写一行的拆出数量');
    return;
  }
  for (const l of splitLines.value) {
    if (l.splitQty < 0 || l.splitQty > l.quantity) {
      ElMessage.warning(`拆出数量不能超过行数量 ${l.quantity}`);
      return;
    }
  }
  splitting.value = true;
  try {
    const res = await splitSalesOrderApi(row.id, allocations);
    ElMessage.success(`已拆出子单 ${res.child_number}`);
    splitVisible.value = false;
    tableApi?.reload();
  } catch (error) {
    console.error('拆单失败', error);
  } finally {
    splitting.value = false;
  }
}

// ==================== S75 合并 ====================
const mergeVisible = ref(false);
const mergeOrder = ref<SalesOrder | null>(null);
const mergeCandidates = ref<
  { id: string; number: string; status: string; total_amount: string; selected: boolean }[]
>([]);
const merging = ref(false);

async function openMerge(row: SalesOrder) {
  mergeOrder.value = row;
  const res = await getMergeCandidatesApi(row.id);
  mergeCandidates.value = (res.candidates || []).map((c) => ({
    ...c,
    selected: false,
  }));
  mergeVisible.value = true;
}

async function submitMerge() {
  const row = mergeOrder.value;
  if (!row) return;
  const sourceIds = mergeCandidates.value.filter((c) => c.selected).map((c) => c.id);
  if (!sourceIds.length) {
    ElMessage.warning('请勾选至少一张来源订单');
    return;
  }
  merging.value = true;
  try {
    const res = await mergeSalesOrdersApi(row.id, sourceIds);
    ElMessage.success(
      `已合并 ${res.merged.length} 张至 ${res.target_number}`,
    );
    mergeVisible.value = false;
    tableApi?.reload();
  } catch (error) {
    console.error('合并失败', error);
  } finally {
    merging.value = false;
  }
}

async function handleSubmitApproval(row: SalesOrder) {
  try {
    await createBusinessTicketApi({
      business_type: 'sales_order',
      business_id: row.id,
      title: `销售订单 ${row.number}`,
      data: {
        client_name: row.client_name || '',
        total_amount: row.total_amount || 0,
      },
    });
    ElMessage.success('销售订单已提交审批');
    tableApi?.reload();
    if (detailVisible.value && detailData.value?.id === row.id) {
      await handleDetail(row);
    }
  } catch (error) {
    console.error('提交审批失败', error);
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
        inputPlaceholder: action === 'approve' ? '例如：同意执行' : '例如：价格需调整',
      },
    );
    if (action === 'approve') {
      await approveWorkflowTicketApi(approvalInfo.value.ticket_id, result.value || '');
      ElMessage.success('已审批通过');
    } else {
      await rejectWorkflowTicketApi(approvalInfo.value.ticket_id, result.value || '');
      ElMessage.success('已驳回');
    }
    await handleDetail(detailData.value);
    tableApi?.reload();
  } catch {
    // ignore cancel
  }
}

function getDetailItemCount() {
  return detailData.value?.items?.length || 0;
}

function getDetailTotalQuantity() {
  return (detailData.value?.items || []).reduce((sum, item) => {
    return sum + Number(item.sales_quantity || item.quantity || 0);
  }, 0);
}

async function loadOptions() {
  const [clients, warehouses] = await Promise.all([
    getAllClientApi(),
    getAllWarehouseApi(),
  ]);
  clientOptions.value = clients.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  warehouseOptions.value = warehouses.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
}

// 初始化
loadOptions();
</script>

<template>
  <Page auto-content-height>
    <Table @toolbar-refresh="loadOptions">
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          新建销售订单
        </ElButton>
      </template>
    </Table>

    <SalesOrderFormModal ref="formModalRef" @success="tableApi?.reload()" />

    <ElDialog v-model="detailVisible" title="销售订单详情" width="1080px">
      <ErpDetailView
        v-if="detailData"
        :approval-visible="!!approvalInfo"
        eyebrow="销售业务详情"
        :number="detailData.number || '-'"
        :status-label="getStatusText(detailData.status || '')"
        :status-type="getStatusType(detailData.status || '')"
        :meta-items="[
          { label: '客户', value: detailData.client_name || '-' },
          { label: '仓库', value: detailData.warehouse_name || '-' },
          { label: '订单日期', value: formatDetailDate(detailData.order_date) },
          { label: '交货日期', value: formatDetailDate(detailData.delivery_date) },
          {
            label: '出库状态',
            value:
              detailFulfillment?.out_status_label ||
              detailData.out_status_label ||
              getOutStatusText(detailFulfillment?.out_status || detailData.out_status),
          },
          {
            label: '退货状态',
            value:
              detailFulfillment?.return_status_label ||
              detailData.return_status_label ||
              getReturnStatusText(detailFulfillment?.return_status || detailData.return_status),
          },
          { label: '创建时间', value: formatDetailDate(detailData.sys_create_datetime) },
        ]"
        :note="detailData.remark || ''"
        amount-label="订单总金额"
        :amount-value="formatDetailAmount(detailData.total_amount || 0)"
        :amount-sub="`已收金额 ${formatDetailAmount(detailData.received_amount || 0)}`"
        :stats="[
          { label: '商品条数', value: formatDetailNumber(getDetailItemCount()) },
          { label: '销售数量', value: formatDetailNumber(getDetailTotalQuantity()) },
          {
            label: '已出库',
            value: formatDetailNumber(
              detailFulfillment?.shipped_quantity ?? detailData.shipped_quantity ?? 0,
            ),
          },
          {
            label: '已退货',
            value: formatDetailNumber(
              detailFulfillment?.returned_quantity ?? detailData.returned_quantity ?? 0,
            ),
          },
        ]"
        table-title="订单明细"
        :table-extra="`共 ${getDetailItemCount()} 条`"
      >
        <template #table>
          <ElTable :data="detailData.items || []" border stripe>
            <ElTableColumn type="index" width="56" label="序号" align="center" />
            <ElTableColumn prop="goods_number" label="商品编号" min-width="130" />
            <ElTableColumn prop="goods_name" label="商品名称" min-width="180" />
            <ElTableColumn label="规格" min-width="120">
              <template #default="{ row }">
                {{ row.goods_spec || '-' }}
              </template>
            </ElTableColumn>
            <ElTableColumn prop="unit_name" label="单位" width="80" align="center" />
            <ElTableColumn label="订单数量" width="100" align="right">
              <template #default="{ row }">
                {{ formatDetailNumber(row.sales_quantity || row.quantity || 0) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="已出库" width="90" align="right">
              <template #default="{ row }">
                {{ formatDetailNumber(fulfillmentLine(row.id)?.shipped_quantity || 0) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="已退货" width="90" align="right">
              <template #default="{ row }">
                {{ formatDetailNumber(fulfillmentLine(row.id)?.returned_quantity || 0) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="待出库" width="90" align="right">
              <template #default="{ row }">
                {{ formatDetailNumber(fulfillmentLine(row.id)?.remaining_quantity ?? (row.sales_quantity || row.quantity || 0)) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="单价" width="110" align="right">
              <template #default="{ row }">
                {{ formatDetailAmount(row.sales_price || row.price || 0) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="金额" width="120" align="right">
              <template #default="{ row }">
                {{ formatDetailAmount(row.total_amount || 0) }}
              </template>
            </ElTableColumn>
            <ElTableColumn prop="remark" label="备注" min-width="120">
              <template #default="{ row }">
                {{ row.remark || '-' }}
              </template>
            </ElTableColumn>
          </ElTable>
        </template>

        <template #approval>
          <WorkflowApprovalFlow
            :approval-info="approvalInfo"
            :can-submit="detailData?.status === 'draft' && !approvalInfo"
            @submit="detailData && handleSubmitApproval(detailData)"
            @approve="handleApprovalAction('approve')"
            @reject="handleApprovalAction('reject')"
          />
        </template>
      </ErpDetailView>
      <template #footer>
        <ElButton @click="detailVisible = false">关闭</ElButton>
        <ElButton
          v-if="detailData"
          type="primary"
          @click="handlePrint(detailData)"
        >
          打印
        </ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="splitVisible"
      :title="`拆单 · ${splitOrder?.number || ''}`"
      width="620px"
      destroy-on-close
    >
      <ElAlert
        class="mb-3"
        type="info"
        :closable="false"
        title="拆出数量将生成一张新子单（继承单价/客户/仓库），母单行相应减量；需求与净量自动重算。"
      />
      <ElTable :data="splitLines" border size="small">
        <ElTableColumn prop="goods_name" label="物料" min-width="160" />
        <ElTableColumn prop="quantity" label="行数量" width="100" align="right" />
        <ElTableColumn label="本次拆出" width="160">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.splitQty"
              :min="0"
              :max="row.quantity"
              :precision="2"
              size="small"
            />
          </template>
        </ElTableColumn>
      </ElTable>
      <template #footer>
        <ElButton @click="splitVisible = false">取消</ElButton>
        <ElButton :loading="splitting" type="primary" @click="submitSplit">
          确认拆出
        </ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="mergeVisible"
      :title="`合并订单 · ${mergeOrder?.number || ''}`"
      width="640px"
      destroy-on-close
    >
      <ElAlert
        class="mb-3"
        type="info"
        :closable="false"
        title="勾选同客户同仓且未出库的订单并入本单；来源单将取消，行按物料/单价合并加量。"
      />
      <ElTable :data="mergeCandidates" border size="small">
        <ElTableColumn width="56">
          <template #default="{ row }">
            <ElCheckbox v-model="row.selected" />
          </template>
        </ElTableColumn>
        <ElTableColumn prop="number" label="订单号" min-width="140" />
        <ElTableColumn prop="status" label="状态" width="100" />
        <ElTableColumn prop="total_amount" label="金额" width="110" align="right" />
        <ElTableColumn prop="order_date" label="日期" width="120" />
      </ElTable>
      <p v-if="!mergeCandidates.length" class="mt-2 text-sm text-gray-500">
        暂无可合并候选
      </p>
      <template #footer>
        <ElButton @click="mergeVisible = false">取消</ElButton>
        <ElButton :loading="merging" type="primary" @click="submitMerge">
          确认合并
        </ElButton>
      </template>
    </ElDialog>

    <DocChainModal
      v-model:visible="chainVisible"
      order-type="sales_order"
      :order-id="chainOrderId"
    />
  </Page>
</template>

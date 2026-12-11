<script lang="ts" setup>
import type { SalesOut } from '#/api/core/sales';
import type { BusinessTicketInfo } from '#/api/core/workflow-business';

import { ref, h } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import { ElButton, ElDialog, ElForm, ElFormItem, ElInput, ElMessage, ElTag } from 'element-plus';
import { ElMessageBox, ElTable, ElTableColumn } from 'element-plus';

import { getTaxInvoicesByDocApi } from '#/api/core/erp-invoice';
import {
  getSalesOutListApi,
  getSalesOutDetailApi,
  addShipmentTraceApi,
  confirmShipmentReceivedApi,
  createShipmentApi,
  getCarrierProviderApi,
  getShipmentDetailApi,
  listShipmentsApi,
  syncShipmentCarrierApi,
  syncShipmentCarrierBatchApi,
} from '#/api/core/sales';
import type { ShipmentRow } from '#/api/core/sales';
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
import {
  canSettleDocument,
  remainingSettleAmount,
  resolveReceiptRoute,
  setReceiptWriteOffPrefill,
} from '#/utils/erp-writeoff';
import { formatDetailAmount, formatDetailDate, formatDetailNumber } from '#/utils/erp-detail';
import ErpDetailView from '#/components/erp-detail-view/index.vue';
import WorkflowApprovalFlow from '#/components/workflow-approval-flow/index.vue';
import SalesOutFormModal from './modules/sales-out-form-modal.vue';

defineOptions({ name: 'SalesOutList' });

const router = useRouter();
const formModalRef = ref<InstanceType<typeof SalesOutFormModal>>();
const detailVisible = ref(false);
const detailData = ref<SalesOut>();
const linkedInvoiceText = ref('-');
const approvalInfo = ref<BusinessTicketInfo | null>(null);

const statusOptions = [
  { label: '草稿', value: 'draft' },
  { label: '待审核', value: 'pending' },
  { label: '已审核', value: 'approved' },
  { label: '部分出库', value: 'partial' },
  { label: '已出库', value: 'completed' },
  { label: '已取消', value: 'cancelled' },
];

const clientOptions = ref<any[]>([]);
const warehouseOptions = ref<any[]>([]);

const searchFormSchema = [
  {
    component: 'Input',
    fieldName: 'number',
    label: '出库单号',
    componentProps: {
      placeholder: '请输入出库单号',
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
      label: '出库单号',
      width: 140,
    },
    {
      key: 'out_date',
      label: '出库日期',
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
      key: 'sales_order_number',
      label: '来源订单',
      width: 140,
    },
    {
      key: 'wave_number',
      label: '波次',
      width: 120,
      formatter: ({ cellValue }: { cellValue?: null | string }) => cellValue || '—',
    },
    {
      key: 'total_amount',
      label: '出库金额',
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
      width: 260,
      fixed: 'right' as any,
      align: 'center',
      cellRenderer: ({ row, rowData }: any) => {
        const currentRow = row || rowData;
        if (!currentRow) {
          return '-';
        }
        const remaining = remainingSettleAmount(
          currentRow.total_amount,
          currentRow.received_amount,
        );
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
          canSettleDocument(currentRow.status, remaining) && h(ElButton, {
            link: true,
            type: 'warning',
            onClick: () => handleGotoReceipt(currentRow),
          }, () => '去收款'),
          (currentRow.status === 'draft' || currentRow.status === 'pending') && h(ElButton, {
            link: true,
            type: 'primary',
            onClick: () => handleEdit(currentRow),
          }, () => '编辑'),
          currentRow.status === 'draft' && h(ElButton, {
            link: true,
            type: 'warning',
            onClick: () => handleSubmitApproval(currentRow),
          }, () => '提交审批'),
          ['approved', 'completed'].includes(currentRow.status) && h(ElButton, {
            link: true,
            type: 'primary',
            onClick: () => openLogistics(currentRow),
          }, () => '物流'),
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
          const res = await getSalesOutListApi({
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
    partial: 'primary',
    completed: 'success',
    cancelled: 'danger',
  };
  return typeMap[status] || 'info';
}

function getStatusText(status: string) {
  const option = statusOptions.find((item) => item.value === status);
  return option?.label || status;
}

function handleCreate() {
  formModalRef.value?.open();
}

function handleEdit(row: SalesOut) {
  formModalRef.value?.open(row);
}

function handleGotoReceipt(row: SalesOut) {
  const remaining = remainingSettleAmount(row.total_amount, row.received_amount);
  if (!canSettleDocument(row.status, remaining)) {
    ElMessage.warning('当前出库单无可收款余额');
    return;
  }
  if (!row.client_id) {
    ElMessage.error('出库单缺少客户，无法收款');
    return;
  }
  setReceiptWriteOffPrefill({
    clientId: row.client_id,
    salesOutId: row.id,
    salesOutNumber: row.number,
    amount: remaining,
  });
  detailVisible.value = false;
  void router.push(resolveReceiptRoute(router));
}

async function handleDetail(row: SalesOut) {
  try {
    const detail = await getSalesOutDetailApi(row.id);
    detailData.value = detail;
    linkedInvoiceText.value = '-';
    try {
      const invs = await getTaxInvoicesByDocApi({ sales_out_id: row.id });
      const list = Array.isArray(invs) ? invs : [];
      linkedInvoiceText.value = list.length
        ? list.map((i) => `${i.invoice_no}(${i.status_display || i.status})`).join('、')
        : '未开票';
    } catch {
      linkedInvoiceText.value = '-';
    }
    await loadApprovalInfo(row.id);
    detailVisible.value = true;
  } catch {
    ElMessage.error('获取详情失败');
  }
}

async function handlePrint(row: SalesOut) {
  if (!row?.id) {
    ElMessage.error('当前销售出库单缺少主键，无法打印');
    return;
  }
  try {
    const detail = await getSalesOutDetailApi(row.id);
    const html = buildSimplePrintHtml({
      title: '销售出库单',
      docNumber: detail.number || '',
      meta: [
        { label: '出库日期', value: detail.out_date || '-' },
        { label: '客户', value: detail.client_name || '-' },
        { label: '仓库', value: detail.warehouse_name || '-' },
        { label: '来源订单', value: detail.sales_order_number || '-' },
        { label: '联系人', value: detail.contact || '-' },
        { label: '状态', value: getStatusText(detail.status || '') },
      ],
      columns: [
        { title: '序号', width: '48px', align: 'center', value: (_row, index) => index + 1 },
        { title: '商品编号', width: '100px', value: (item) => item.goods_number || '-' },
        { title: '商品名称', value: (item) => item.goods_name || '' },
        { title: '规格', width: '100px', value: (item) => item.goods_spec || '-' },
        { title: '单位', width: '56px', align: 'center', value: (item) => item.unit_name || '-' },
        { title: '批次', width: '90px', value: (item) => item.batch_number || '-' },
        {
          title: '数量',
          width: '72px',
          align: 'right',
          value: (item) => formatPrintNumber(item.quantity ?? item.out_quantity),
        },
        { title: '单价', width: '80px', align: 'right', value: (item) => formatPrintNumber(item.price) },
        { title: '金额', width: '90px', align: 'right', value: (item) => formatPrintNumber(item.total_amount) },
      ],
      rows: detail.items || [],
      summary: [
        { label: '已收金额', value: formatPrintNumber(detail.received_amount) },
        { label: '出库合计', value: formatPrintNumber(detail.total_amount) },
      ],
      remark: detail.remark || '',
      signatures: [
        { label: '制单' },
        { label: '审核' },
        { label: '发货' },
        { label: '客户签收' },
      ],
      footerLeft: `打印时间：${new Date().toLocaleString()}`,
      footerRight: '白联存根 / 红联客户 / 黄联仓库',
    });
    if (!openPrintWindow(html)) {
      ElMessage.error('浏览器拦截了打印窗口，请允许弹窗后重试');
      return;
    }
  } catch (error) {
    console.error('打印销售出库单失败', error);
    ElMessage.error('打印失败，请稍后重试');
  }
}

async function loadApprovalInfo(orderId: string) {
  try {
    approvalInfo.value = await getBusinessTicketApi('sales_out', orderId);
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

// ==================== S33 物流轨迹 ====================
const logisticsVisible = ref(false);
const logisticsOut = ref<SalesOut | null>(null);
const shipments = ref<ShipmentRow[]>([]);
const logisticsLoading = ref(false);
const createVisible = ref(false);
const createForm = ref({
  carrier: '',
  tracking_no: '',
  ship_date: new Date().toISOString().slice(0, 10),
  receiver: '',
  receiver_phone: '',
});
const traceDialogVisible = ref(false);
const traceTarget = ref<ShipmentRow | null>(null);
const traceList = ref<any[]>([]);
const traceForm = ref({ node: '', detail: '' });
/** S81：承运商对接状态 */
const carrierProvider = ref<{ hint?: string; provider: string; ready: boolean } | null>(
  null,
);
const batchSyncing = ref(false);

const STATUS_TAG: Record<string, string> = {
  created: 'info',
  delivered: 'success',
  cancelled: 'danger',
  in_transit: 'warning',
};

async function openLogistics(row: SalesOut) {
  logisticsOut.value = row;
  logisticsVisible.value = true;
  logisticsLoading.value = true;
  try {
    const [res, provider] = await Promise.all([
      listShipmentsApi(row.id),
      getCarrierProviderApi().catch(() => null),
    ]);
    shipments.value = res.items || [];
    carrierProvider.value = provider;
  } finally {
    logisticsLoading.value = false;
  }
}

async function submitCreateShipment() {
  const row = logisticsOut.value;
  if (!row) return;
  if (!createForm.value.carrier || !createForm.value.tracking_no) {
    ElMessage.warning('承运商与物流单号必填');
    return;
  }
  try {
    await createShipmentApi({
      sales_out_id: row.id,
      carrier: createForm.value.carrier,
      tracking_no: createForm.value.tracking_no,
      ship_date: createForm.value.ship_date,
      receiver: createForm.value.receiver || undefined,
      receiver_phone: createForm.value.receiver_phone || undefined,
    });
    ElMessage.success('运单已录入，客户通知已发送');
    createVisible.value = false;
    await openLogistics(row);
  } catch (error) {
    console.error(error);
  }
}

async function openTraces(s: ShipmentRow) {
  const detail = await getShipmentDetailApi(s.id);
  traceTarget.value = s;
  traceList.value = detail.traces || [];
  traceDialogVisible.value = true;
}

async function submitTrace() {
  const s = traceTarget.value;
  if (!s) return;
  if (!traceForm.value.node) {
    ElMessage.warning('请填写轨迹节点');
    return;
  }
  try {
    await addShipmentTraceApi(s.id, {
      node: traceForm.value.node,
      detail: traceForm.value.detail || undefined,
    });
    ElMessage.success('轨迹已追加');
    traceForm.value = { node: '', detail: '' };
    const detail = await getShipmentDetailApi(s.id);
    traceList.value = detail.traces || [];
    await openLogistics(logisticsOut.value!);
  } catch (error) {
    console.error(error);
  }
}

async function syncCarrier(s: ShipmentRow) {
  try {
    const res = await syncShipmentCarrierApi(s.id);
    const via = res.provider ? `（${res.provider}）` : '';
    ElMessage.success(`承运商同步${via}：拉取 ${res.fetched}，新增 ${res.created}`);
    if (traceTarget.value?.id === s.id) {
      const detail = await getShipmentDetailApi(s.id);
      traceList.value = detail.traces || [];
    }
    await openLogistics(logisticsOut.value!);
  } catch (error) {
    console.error(error);
  }
}

async function syncCarrierBatch() {
  batchSyncing.value = true;
  try {
    const res = await syncShipmentCarrierBatchApi(50);
    ElMessage.success(
      `批量同步：成功 ${res.synced} / 失败 ${res.failed}，新增 ${res.created_total}`,
    );
    if (logisticsOut.value) await openLogistics(logisticsOut.value);
  } catch (error) {
    console.error(error);
  } finally {
    batchSyncing.value = false;
  }
}

async function confirmReceived(s: ShipmentRow) {
  try {
    await ElMessageBox.confirm(`确认运单 ${s.tracking_no} 已由客户签收？`, '客户回传确认', {
      type: 'info',
    });
  } catch {
    return;
  }
  try {
    await confirmShipmentReceivedApi(s.id, '客户');
    ElMessage.success('已确认收货');
    await openLogistics(logisticsOut.value!);
  } catch (error) {
    console.error(error);
  }
}

async function handleSubmitApproval(row: SalesOut) {
  try {
    await createBusinessTicketApi({
      business_type: 'sales_out',
      business_id: row.id,
      title: `销售出库单 ${row.number}`,
      data: {
        client_name: row.client_name || '',
        total_amount: row.total_amount || 0,
      },
    });
    ElMessage.success('销售出库单已提交审批');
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
        inputPlaceholder: action === 'approve' ? '例如：同意出库' : '例如：批次信息需补充',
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
    return sum + Number(item.out_quantity || item.quantity || 0);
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
          新建销售出库单
        </ElButton>
      </template>
    </Table>

    <SalesOutFormModal ref="formModalRef" @success="tableApi?.reload()" />

    <ElDialog v-model="detailVisible" title="销售出库单详情" width="1080px">
      <ErpDetailView
        v-if="detailData"
        :approval-visible="!!approvalInfo"
        eyebrow="销售出库详情"
        :number="detailData.number || '-'"
        :status-label="getStatusText(detailData.status || '')"
        :status-type="getStatusType(detailData.status || '')"
        :meta-items="[
          { label: '客户', value: detailData.client_name || '-' },
          { label: '仓库', value: detailData.warehouse_name || '-' },
          { label: '来源订单', value: detailData.sales_order_number || '-' },
          { label: '出库日期', value: formatDetailDate(detailData.out_date) },
          { label: '销项发票', value: linkedInvoiceText },
          { label: '创建时间', value: formatDetailDate(detailData.sys_create_datetime) },
        ]"
        :note="detailData.remark || ''"
        amount-label="出库总金额"
        :amount-value="formatDetailAmount(detailData.total_amount || 0)"
        :amount-sub="`已收金额 ${formatDetailAmount(detailData.received_amount || 0)}`"
        :stats="[
          { label: '商品条数', value: formatDetailNumber(getDetailItemCount()) },
          { label: '出库数量', value: formatDetailNumber(getDetailTotalQuantity()) },
          { label: '已收金额', value: formatDetailAmount(detailData.received_amount || 0) },
          { label: '待收金额', value: formatDetailAmount((detailData.total_amount || 0) - (detailData.received_amount || 0)) },
        ]"
        table-title="出库明细"
        :table-extra="`共 ${getDetailItemCount()} 条`"
      >
        <template #table>
          <ElTable :data="detailData.items || []" border stripe>
            <ElTableColumn type="index" width="56" label="序号" align="center" />
            <ElTableColumn prop="goods_number" label="商品编号" min-width="130" />
            <ElTableColumn prop="goods_name" label="商品名称" min-width="180" />
            <ElTableColumn label="规格" min-width="150">
              <template #default="{ row }">
                {{ row.goods_spec || '-' }}
              </template>
            </ElTableColumn>
            <ElTableColumn prop="unit_name" label="单位" width="90" align="center" />
            <ElTableColumn prop="batch_number" label="批次" min-width="130">
              <template #default="{ row }">
                {{ row.batch_number || '-' }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="数量" width="100" align="right">
              <template #default="{ row }">
                {{ formatDetailNumber(row.out_quantity || row.quantity || 0) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="单价" width="120" align="right">
              <template #default="{ row }">
                {{ formatDetailAmount(row.price || 0) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="金额" width="140" align="right">
              <template #default="{ row }">
                {{ formatDetailAmount(row.total_amount || 0) }}
              </template>
            </ElTableColumn>
            <ElTableColumn prop="remark" label="备注" min-width="160">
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
        <ElButton
          v-if="
            detailData &&
            canSettleDocument(
              detailData.status,
              remainingSettleAmount(detailData.total_amount, detailData.received_amount),
            )
          "
          type="warning"
          @click="handleGotoReceipt(detailData)"
        >
          去收款
        </ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="logisticsVisible"
      :title="`物流 · ${logisticsOut?.number || ''}`"
      width="760px"
      destroy-on-close
    >
      <div class="mb-3 flex flex-wrap items-center gap-2">
        <ElButton type="primary" size="small" @click="createVisible = true">
          录入运单
        </ElButton>
        <ElButton
          size="small"
          type="warning"
          :loading="batchSyncing"
          @click="syncCarrierBatch"
        >
          批量同步未签收
        </ElButton>
        <span v-if="carrierProvider" class="text-xs text-gray-400">
          对接：{{ carrierProvider.provider }}
          <template v-if="!carrierProvider.ready">
            · {{ carrierProvider.hint || '未就绪' }}
          </template>
        </span>
      </div>
      <ElTable :data="shipments" border size="small" v-loading="logisticsLoading">
        <ElTableColumn prop="number" label="运单号" width="110" />
        <ElTableColumn prop="carrier" label="承运商" width="100" />
        <ElTableColumn prop="tracking_no" label="物流单号" width="150" />
        <ElTableColumn prop="ship_date" label="发货日" width="110" />
        <ElTableColumn label="状态" width="90">
          <template #default="{ row }">
            <ElTag :type="(STATUS_TAG[row.status] || 'info')" size="small">
              {{ row.status_display }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="客户确认" width="110">
          <template #default="{ row }">
            <span v-if="row.customer_confirmed_at" class="text-xs">
              {{ row.customer_confirmed_by }} 已确认
            </span>
            <span v-else class="text-gray-400 text-xs">未回传</span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="240">
          <template #default="{ row }">
            <ElButton link type="primary" size="small" @click="openTraces(row)">轨迹</ElButton>
            <ElButton
              v-if="row.status !== 'cancelled'"
              link
              type="warning"
              size="small"
              @click="syncCarrier(row)"
            >
              同步承运商
            </ElButton>
            <ElButton
              v-if="!row.customer_confirmed_at && row.status !== 'cancelled'"
              link type="success" size="small"
              @click="confirmReceived(row)"
            >
              客户确认
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <ElDialog v-model="createVisible" title="录入运单" width="520px" append-to-body destroy-on-close>
        <ElForm label-width="90px">
          <ElFormItem label="承运商" required>
            <ElInput v-model="createForm.carrier" placeholder="如：顺丰" />
          </ElFormItem>
          <ElFormItem label="物流单号" required>
            <ElInput v-model="createForm.tracking_no" />
          </ElFormItem>
          <ElFormItem label="发货日期">
            <ElInput v-model="createForm.ship_date" placeholder="YYYY-MM-DD" />
          </ElFormItem>
          <ElFormItem label="收货人">
            <ElInput v-model="createForm.receiver" />
          </ElFormItem>
          <ElFormItem label="收货电话">
            <ElInput v-model="createForm.receiver_phone" />
          </ElFormItem>
        </ElForm>
        <template #footer>
          <ElButton @click="createVisible = false">取消</ElButton>
          <ElButton type="primary" @click="submitCreateShipment">确认录入</ElButton>
        </template>
      </ElDialog>

      <ElDialog
        v-model="traceDialogVisible"
        :title="`轨迹 · ${traceTarget?.tracking_no || ''}`"
        width="560px"
        append-to-body
        destroy-on-close
      >
        <ElTable :data="traceList" border size="small" class="mb-3">
          <ElTableColumn prop="happened_at" label="时间" width="170" />
          <ElTableColumn prop="node" label="节点" width="110" />
          <ElTableColumn prop="detail" label="详情" min-width="160" />
        </ElTable>
        <div class="flex items-center gap-2">
          <ElInput v-model="traceForm.node" placeholder="节点：运输中/到达/签收" class="w-52" />
          <ElInput v-model="traceForm.detail" placeholder="详情（可选）" class="flex-1" />
          <ElButton type="primary" @click="submitTrace">追加</ElButton>
        </div>
      </ElDialog>
    </ElDialog>
  </Page>
</template>

<script lang="ts" setup>
import type { PurchaseIn } from '#/api/core/erp-purchase';
import type { BusinessTicketInfo } from '#/api/core/workflow-business';

import { h, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElDialog,
  ElMessage,
  ElMessageBox,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getTaxInvoicesByDocApi } from '#/api/core/erp-invoice';
import {
  deletePurchaseInApi,
  getPurchaseInDetailApi,
  getPurchaseInListApi,
} from '#/api/core/erp-purchase';
import {
  getSupplierOptionsApi,
  getWarehouseOptionsApi,
} from '#/api/core/erp-base';
import {
  approveWorkflowTicketApi,
  createBusinessTicketApi,
  getBusinessTicketApi,
  rejectWorkflowTicketApi,
} from '#/api/core/workflow-business';
import WorkflowApprovalFlow from '#/components/workflow-approval-flow/index.vue';
import ErpDetailView from '#/components/erp-detail-view/index.vue';
import { useZqTable } from '#/components/zq-table';
import {
  buildSimplePrintHtml,
  formatPrintNumber,
  openPrintWindow,
} from '#/utils/erp-print';
import {
  canSettleDocument,
  remainingSettleAmount,
  resolvePaymentRoute,
  setPaymentWriteOffPrefill,
} from '#/utils/erp-writeoff';
import { formatDetailAmount, formatDetailDate, formatDetailNumber } from '#/utils/erp-detail';
import PurchaseInFormModal from './modules/purchase-in-form-modal.vue';

defineOptions({ name: 'PurchaseInList' });

const router = useRouter();
const formModalRef = ref<InstanceType<typeof PurchaseInFormModal>>();
const detailVisible = ref(false);
const detailData = ref<PurchaseIn>();
const linkedInvoiceText = ref('-');
const approvalInfo = ref<BusinessTicketInfo | null>(null);

const statusOptions = [
  { label: '草稿', value: 'draft' },
  { label: '待审核', value: 'pending' },
  { label: '已审核', value: 'approved' },
  { label: '已完成', value: 'completed' },
  { label: '已取消', value: 'cancelled' },
];

const supplierOptions = ref<any[]>([]);
const warehouseOptions = ref<any[]>([]);

const searchFormSchema = [
  {
    component: 'Input',
    fieldName: 'number',
    label: '入库单号',
    componentProps: {
      placeholder: '请输入入库单号',
    },
  },
  {
    component: 'Select',
    fieldName: 'supplier_id',
    label: '供应商',
    componentProps: {
      options: supplierOptions.value,
      placeholder: '请选择供应商',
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
        label: '入库单号',
        width: 140,
      },
      {
        key: 'in_date',
        label: '入库日期',
        width: 120,
      },
      {
        key: 'supplier_name',
        label: '供应商',
        width: 150,
      },
      {
        key: 'warehouse_name',
        label: '仓库',
        width: 120,
      },
      {
        key: 'purchase_order_number',
        label: '来源采购单',
        width: 150,
      },
      {
        key: 'total_amount',
        label: '入库金额',
        width: 120,
        align: 'right',
      },
      {
        key: 'paid_amount',
        label: '已付金额',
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
        key: 'actions',
        label: '操作',
        width: 280,
        fixed: 'right' as any,
        align: 'center',
        cellRenderer: ({ row, rowData }: any) => {
          const currentRow = row || rowData;
          if (!currentRow) {
            return '-';
          }
          const remaining = remainingSettleAmount(
            currentRow.total_amount,
            currentRow.paid_amount,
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
              onClick: () => handleGotoPayment(currentRow),
            }, () => '去付款'),
            currentRow.status === 'draft' && h(ElButton, {
              link: true,
              type: 'primary',
              onClick: () => handleEdit(currentRow),
            }, () => '编辑'),
            currentRow.status === 'draft' && h(ElButton, {
              link: true,
              type: 'warning',
              onClick: () => handleSubmitApproval(currentRow),
            }, () => '提交审批'),
            currentRow.status === 'draft' && h(ElButton, {
              link: true,
              type: 'danger',
              onClick: () => handleDelete(currentRow),
            }, () => '删除'),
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
          const res = await getPurchaseInListApi({
            page: params.page.currentPage,
            pageSize: params.page.pageSize,
            number: params.form?.number,
            supplier_id: params.form?.supplier_id,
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

function handleEdit(row: PurchaseIn) {
  formModalRef.value?.open(row);
}

function handleGotoPayment(row: PurchaseIn) {
  const remaining = remainingSettleAmount(row.total_amount, row.paid_amount);
  if (!canSettleDocument(row.status, remaining)) {
    ElMessage.warning('当前入库单无可付款余额');
    return;
  }
  if (!row.supplier_id) {
    ElMessage.error('入库单缺少供应商，无法付款');
    return;
  }
  setPaymentWriteOffPrefill({
    supplierId: row.supplier_id,
    purchaseInId: row.id,
    purchaseInNumber: row.number,
    amount: remaining,
  });
  detailVisible.value = false;
  void router.push(resolvePaymentRoute(router));
}

async function handleDetail(row: PurchaseIn) {
  if (!row?.id) {
    ElMessage.error('当前入库单缺少主键，无法查看详情');
    return;
  }
  try {
    detailData.value = await getPurchaseInDetailApi(row.id);
    linkedInvoiceText.value = '-';
    try {
      const invs = await getTaxInvoicesByDocApi({ purchase_in_id: row.id });
      const list = Array.isArray(invs) ? invs : [];
      linkedInvoiceText.value = list.length
        ? list.map((i) => `${i.invoice_no}(${i.status_display || i.status})`).join('、')
        : '未收票';
    } catch {
      linkedInvoiceText.value = '-';
    }
    await loadApprovalInfo(row.id);
    detailVisible.value = true;
  } catch {
    ElMessage.error('获取详情失败');
  }
}

async function handleDelete(row: PurchaseIn) {
  if (!row?.id) {
    ElMessage.error('当前入库单缺少主键，无法删除');
    return;
  }
  try {
    await ElMessageBox.confirm(
      `确定要删除采购入库单 "${row.number}" 吗？`,
      '删除确认',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      },
    );
    await deletePurchaseInApi(row.id);
    ElMessage.success('删除成功');
    tableApi?.reload();
  } catch {
    // ignore cancel
  }
}

async function handlePrint(row: PurchaseIn) {
  if (!row?.id) {
    ElMessage.error('当前入库单缺少主键，无法打印');
    return;
  }
  try {
    const detail = await getPurchaseInDetailApi(row.id);
    const html = buildSimplePrintHtml({
      title: '采购入库单',
      docNumber: detail.number || '',
      meta: [
        { label: '入库日期', value: detail.in_date || '-' },
        { label: '供应商', value: detail.supplier_name || '-' },
        { label: '仓库', value: detail.warehouse_name || '-' },
        { label: '来源采购单', value: detail.purchase_order_number || '-' },
        { label: '经手人', value: detail.handler || '-' },
        { label: '状态', value: getStatusText(detail.status || '') },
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
        { title: '批次', width: '90px', value: (item) => item.batch_number || '-' },
        { title: '数量', width: '72px', align: 'right', value: (item) => formatPrintNumber(item.quantity) },
        { title: '单价', width: '80px', align: 'right', value: (item) => formatPrintNumber(item.price) },
        { title: '金额', width: '90px', align: 'right', value: (item) => formatPrintNumber(item.total_amount) },
      ],
      rows: detail.items || [],
      summary: [
        { label: '已付金额', value: formatPrintNumber(detail.paid_amount) },
        { label: '入库合计', value: formatPrintNumber(detail.total_amount) },
      ],
      remark: detail.remark || '',
      signatures: [
        { label: '制单' },
        { label: '审核' },
        { label: '收货' },
        { label: '供应商确认' },
      ],
      footerLeft: `打印时间：${new Date().toLocaleString()}`,
      footerRight: '白联存根 / 红联供应商 / 黄联仓库',
    });
    if (!openPrintWindow(html)) {
      ElMessage.error('浏览器拦截了打印窗口，请允许弹窗后重试');
      return;
    }
  } catch (error) {
    console.error('打印采购入库单失败', error);
    ElMessage.error('打印失败，请稍后重试');
  }
}

async function loadApprovalInfo(orderId: string) {
  try {
    approvalInfo.value = await getBusinessTicketApi('purchase_in', orderId);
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

async function handleSubmitApproval(row: PurchaseIn) {
  try {
    await createBusinessTicketApi({
      business_type: 'purchase_in',
      business_id: row.id,
      title: `采购入库单 ${row.number}`,
      data: {
        supplier_name: row.supplier_name || '',
        total_amount: row.total_amount || 0,
      },
    });
    ElMessage.success('采购入库单已提交审批');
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
        inputPlaceholder: action === 'approve' ? '例如：同意入库' : '例如：入库明细需核对',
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
    return sum + Number(item.quantity || 0);
  }, 0);
}

async function loadOptions() {
  const [suppliers, warehouses] = await Promise.all([
    getSupplierOptionsApi(),
    getWarehouseOptionsApi(),
  ]);
  supplierOptions.value = suppliers.map((item) => ({
    label: item.name,
    value: item.id,
  }));
  warehouseOptions.value = warehouses.map((item) => ({
    label: item.name,
    value: item.id,
  }));
}

loadOptions();
</script>

<template>
  <Page auto-content-height>
    <Table @toolbar-refresh="loadOptions">
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          新建采购入库单
        </ElButton>
      </template>
    </Table>

    <PurchaseInFormModal ref="formModalRef" @success="tableApi?.reload()" />

    <ElDialog v-model="detailVisible" title="采购入库单详情" width="1080px">
      <ErpDetailView
        v-if="detailData"
        :approval-visible="!!approvalInfo"
        eyebrow="采购入库详情"
        :number="detailData.number || '-'"
        :status-label="getStatusText(detailData.status || '')"
        :status-type="getStatusType(detailData.status || '')"
        :meta-items="[
          { label: '供应商', value: detailData.supplier_name || '-' },
          { label: '仓库', value: detailData.warehouse_name || '-' },
          { label: '来源采购单', value: detailData.purchase_order_number || '-' },
          { label: '入库日期', value: formatDetailDate(detailData.in_date) },
          { label: '进项发票', value: linkedInvoiceText },
          { label: '创建时间', value: formatDetailDate(detailData.sys_create_datetime) },
        ]"
        :note="detailData.remark || ''"
        amount-label="入库总金额"
        :amount-value="formatDetailAmount(detailData.total_amount || 0)"
        :amount-sub="`已付金额 ${formatDetailAmount(detailData.paid_amount || 0)}`"
        :stats="[
          { label: '商品条数', value: formatDetailNumber(getDetailItemCount()) },
          { label: '入库数量', value: formatDetailNumber(getDetailTotalQuantity()) },
          { label: '已付金额', value: formatDetailAmount(detailData.paid_amount || 0) },
          { label: '待付金额', value: formatDetailAmount((detailData.total_amount || 0) - (detailData.paid_amount || 0)) },
        ]"
        table-title="入库明细"
        :table-extra="`共 ${getDetailItemCount()} 条`"
      >
        <template #table>
          <ElTable :data="detailData.items || []" border stripe>
            <ElTableColumn type="index" width="56" label="序号" align="center" />
            <ElTableColumn prop="goods_number" label="商品编号" min-width="130" />
            <ElTableColumn prop="goods_name" label="商品名称" min-width="180" />
            <ElTableColumn label="规格" min-width="150">
              <template #default="{ row }">
                {{ row.goods_specification || row.goods_spec || '-' }}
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
                {{ formatDetailNumber(row.quantity || 0) }}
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
              remainingSettleAmount(detailData.total_amount, detailData.paid_amount),
            )
          "
          type="warning"
          @click="handleGotoPayment(detailData)"
        >
          去付款
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

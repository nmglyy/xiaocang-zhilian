<script lang="ts" setup>
import type { SalesReturn } from '#/api/core/sales';
import type { BusinessTicketInfo } from '#/api/core/workflow-business';

import { ref, h } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import { ElButton, ElDialog, ElMessage, ElTag, ElInput, ElInputNumber, ElOption, ElSelect, ElDatePicker, ElForm, ElFormItem } from 'element-plus';
import { ElMessageBox, ElTable, ElTableColumn } from 'element-plus';

import {
  getSalesReturnListApi,
  getSalesReturnDetailApi,
} from '#/api/core/sales';
import { useZqTable } from '#/components/zq-table';
import { getAllClientApi, getAllWarehouseApi } from '#/api/core/erp-base';
import { getAllAccountApi } from '#/api/core/erp-base';
import { createSalesReturnRefundApi, getSalesReturnRefundsApi, updateReturnRefundStatusApi, type ReturnRefund } from '#/api/core/erp-refund';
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
import SalesReturnFormModal from './modules/sales-return-form-modal.vue';

defineOptions({ name: 'SalesReturnList' });

const formModalRef = ref<InstanceType<typeof SalesReturnFormModal>>();
const detailVisible = ref(false);
const detailData = ref<SalesReturn>();
const approvalInfo = ref<BusinessTicketInfo | null>(null);
const refundRows = ref<ReturnRefund[]>([]);
const refundDlg = ref(false);
const accountOptions = ref<any[]>([]);
const refundForm = ref({ account_id: '', refund_date: new Date().toISOString().slice(0, 10), amount: 0, remark: '' });

const statusOptions = [
  { label: '草稿', value: 'draft' },
  { label: '待审核', value: 'pending' },
  { label: '已审核', value: 'approved' },
  { label: '部分入库', value: 'partial' },
  { label: '已入库', value: 'completed' },
  { label: '已取消', value: 'cancelled' },
];

const clientOptions = ref<any[]>([]);
const warehouseOptions = ref<any[]>([]);

const searchFormSchema = [
  {
    component: 'Input',
    fieldName: 'number',
    label: '退货单号',
    componentProps: {
      placeholder: '请输入退货单号',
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
      label: '退货单号',
      width: 140,
    },
    {
      key: 'return_date',
      label: '退货日期',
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
      key: 'sales_out_number',
      label: '来源出库单',
      width: 140,
    },
    {
      key: 'total_amount',
      label: '退货金额',
      width: 120,
      align: 'right',
    },
    {
      key: 'refund_amount',
      label: '已退款金额',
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
          const res = await getSalesReturnListApi({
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

function handleEdit(row: SalesReturn) {
  formModalRef.value?.open(row);
}

async function handleDetail(row: SalesReturn) {
  try {
    const detail = await getSalesReturnDetailApi(row.id);
    detailData.value = detail;
    refundRows.value = await getSalesReturnRefundsApi(row.id);
    if (!accountOptions.value.length) accountOptions.value = (await getAllAccountApi()).map((a: any) => ({ label: a.name, value: a.id }));
    await loadApprovalInfo(row.id);
    detailVisible.value = true;
  } catch {
    ElMessage.error('获取详情失败');
  }
}

async function submitRefund() {
  if (!detailData.value?.id || !refundForm.value.account_id || refundForm.value.amount <= 0) return;
  await createSalesReturnRefundApi(detailData.value.id, refundForm.value);
  refundDlg.value = false;
  refundForm.value.amount = 0;
  refundRows.value = await getSalesReturnRefundsApi(detailData.value.id);
  detailData.value = await getSalesReturnDetailApi(detailData.value.id);
  ElMessage.success('退款单已创建，请完成过账');
}

async function postRefund(row: ReturnRefund) {
  await updateReturnRefundStatusApi(row.id, 'completed');
  if (detailData.value?.id) {
    refundRows.value = await getSalesReturnRefundsApi(detailData.value.id);
    detailData.value = await getSalesReturnDetailApi(detailData.value.id);
  }
  ElMessage.success('退款已过账');
}

async function cancelRefund(row: ReturnRefund) {
  await ElMessageBox.confirm('取消将冲销退款凭证并恢复退货单待退款金额，确认继续？', '取消退款', { type: 'warning' });
  await updateReturnRefundStatusApi(row.id, 'cancelled');
  if (detailData.value?.id) {
    refundRows.value = await getSalesReturnRefundsApi(detailData.value.id);
    detailData.value = await getSalesReturnDetailApi(detailData.value.id);
  }
  ElMessage.success('退款单已取消');
}

async function handlePrint(row: SalesReturn) {
  if (!row?.id) {
    ElMessage.error('当前销售退货单缺少主键，无法打印');
    return;
  }
  try {
    const detail = await getSalesReturnDetailApi(row.id);
    const html = buildSimplePrintHtml({
      title: '销售退货单',
      docNumber: detail.number || '',
      meta: [
        { label: '退货日期', value: detail.return_date || '-' },
        { label: '客户', value: detail.client_name || '-' },
        { label: '仓库', value: detail.warehouse_name || '-' },
        { label: '来源出库单', value: detail.sales_out_number || '-' },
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
          value: (item) => formatPrintNumber(item.quantity ?? item.return_quantity),
        },
        { title: '单价', width: '80px', align: 'right', value: (item) => formatPrintNumber(item.price) },
        { title: '金额', width: '90px', align: 'right', value: (item) => formatPrintNumber(item.total_amount) },
      ],
      rows: detail.items || [],
      summary: [
        { label: '已退款金额', value: formatPrintNumber(detail.refund_amount) },
        { label: '退货合计', value: formatPrintNumber(detail.total_amount) },
      ],
      remark: detail.remark || '',
      signatures: [
        { label: '制单' },
        { label: '审核' },
        { label: '收货' },
        { label: '客户确认' },
      ],
      footerLeft: `打印时间：${new Date().toLocaleString()}`,
      footerRight: '白联存根 / 红联客户 / 黄联仓库',
    });
    if (!openPrintWindow(html)) {
      ElMessage.error('浏览器拦截了打印窗口，请允许弹窗后重试');
      return;
    }
  } catch (error) {
    console.error('打印销售退货单失败', error);
    ElMessage.error('打印失败，请稍后重试');
  }
}

async function loadApprovalInfo(orderId: string) {
  try {
    approvalInfo.value = await getBusinessTicketApi('sales_return', orderId);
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

async function handleSubmitApproval(row: SalesReturn) {
  try {
    await createBusinessTicketApi({
      business_type: 'sales_return',
      business_id: row.id,
      title: `销售退货单 ${row.number}`,
      data: {
        client_name: row.client_name || '',
        total_amount: row.total_amount || 0,
      },
    });
    ElMessage.success('销售退货单已提交审批');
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
        inputPlaceholder: action === 'approve' ? '例如：同意退货' : '例如：退款信息需核对',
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
    return sum + Number(item.return_quantity || item.quantity || 0);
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
          新建销售退货单
        </ElButton>
      </template>
    </Table>

    <SalesReturnFormModal ref="formModalRef" @success="tableApi?.reload()" />

    <ElDialog v-model="detailVisible" title="销售退货单详情" width="1080px">
      <div v-if="detailData" class="mb-3 flex justify-end">
        <ElButton type="primary" :disabled="detailData.status !== 'approved' && detailData.status !== 'completed'" @click="refundDlg = true">登记退款</ElButton>
      </div>
      <ErpDetailView
        v-if="detailData"
        :approval-visible="!!approvalInfo"
        eyebrow="销售退货详情"
        :number="detailData.number || '-'"
        :status-label="getStatusText(detailData.status || '')"
        :status-type="getStatusType(detailData.status || '')"
        :meta-items="[
          { label: '客户', value: detailData.client_name || '-' },
          { label: '仓库', value: detailData.warehouse_name || '-' },
          { label: '来源出库单', value: detailData.sales_out_number || '-' },
          { label: '退货日期', value: formatDetailDate(detailData.return_date) },
          { label: '创建时间', value: formatDetailDate(detailData.sys_create_datetime) },
        ]"
        :note="detailData.remark || ''"
        amount-label="退货总金额"
        :amount-value="formatDetailAmount(detailData.total_amount || 0)"
        :amount-sub="`已退款 ${formatDetailAmount(detailData.refund_amount || 0)}`"
        :stats="[
          { label: '商品条数', value: formatDetailNumber(getDetailItemCount()) },
          { label: '退货数量', value: formatDetailNumber(getDetailTotalQuantity()) },
          { label: '已退款', value: formatDetailAmount(detailData.refund_amount || 0) },
          { label: '待退款', value: formatDetailAmount((detailData.total_amount || 0) - (detailData.refund_amount || 0)) },
        ]"
        table-title="退货明细"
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
                {{ formatDetailNumber(row.return_quantity || row.quantity || 0) }}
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
      <ElTable :data="refundRows" border size="small" class="mt-3">
        <ElTableColumn prop="number" label="退款单号" />
        <ElTableColumn prop="refund_date" label="日期" />
        <ElTableColumn prop="amount" label="金额" />
        <ElTableColumn prop="status" label="状态" />
        <ElTableColumn label="操作" width="120">
          <template #default="{ row }"><ElButton v-if="row.status === 'draft'" link type="primary" @click="postRefund(row)">完成退款</ElButton><ElButton v-if="row.status !== 'cancelled'" link type="danger" @click="cancelRefund(row)">取消</ElButton></template>
        </ElTableColumn>
      </ElTable>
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
    <ElDialog v-model="refundDlg" title="登记客户退款" width="460px">
      <ElForm label-width="100px">
        <ElFormItem label="退款账户"><ElSelect v-model="refundForm.account_id" class="w-full"><ElOption v-for="a in accountOptions" :key="a.value" :label="a.label" :value="a.value" /></ElSelect></ElFormItem>
        <ElFormItem label="退款日期"><ElDatePicker v-model="refundForm.refund_date" value-format="YYYY-MM-DD" class="w-full" /></ElFormItem>
        <ElFormItem label="退款金额"><ElInputNumber v-model="refundForm.amount" :min="0.01" :precision="2" class="w-full" /></ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="refundForm.remark" /></ElFormItem>
      </ElForm>
      <template #footer><ElButton @click="refundDlg = false">取消</ElButton><ElButton type="primary" @click="submitRefund">创建退款单</ElButton></template>
    </ElDialog>
  </Page>
</template>

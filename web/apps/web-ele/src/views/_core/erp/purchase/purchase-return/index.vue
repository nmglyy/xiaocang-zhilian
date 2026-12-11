<script lang="ts" setup>
import type { PurchaseReturn } from '#/api/core/erp-purchase';
import type { BusinessTicketInfo } from '#/api/core/workflow-business';

import { h, onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import { Plus } from '@vben/icons';

import {
  ElButton,
  ElDialog,
  ElMessage,
  ElMessageBox,
  ElTag,
  ElTable,
  ElTableColumn,
  ElInput,
  ElInputNumber,
  ElOption,
  ElSelect,
  ElDatePicker,
  ElForm,
  ElFormItem,
} from 'element-plus';

import {
  getPurchaseReturnDetailApi,
  getPurchaseReturnListApi,
  updatePurchaseReturnStatusApi,
} from '#/api/core/erp-purchase';
import { getSupplierOptionsApi } from '#/api/core/erp-base';
import { getAllAccountApi } from '#/api/core/erp-base';
import { createPurchaseReturnRefundApi, getPurchaseReturnRefundsApi, updateReturnRefundStatusApi, type ReturnRefund } from '#/api/core/erp-refund';
import {
  approveWorkflowTicketApi,
  createBusinessTicketApi,
  getBusinessTicketApi,
  rejectWorkflowTicketApi,
} from '#/api/core/workflow-business';
import ErpDetailView from '#/components/erp-detail-view/index.vue';
import WorkflowApprovalFlow from '#/components/workflow-approval-flow/index.vue';
import { useZqTable } from '#/components/zq-table';
import {
  buildSimplePrintHtml,
  formatPrintNumber,
  openPrintWindow,
} from '#/utils/erp-print';
import { formatDetailAmount, formatDetailDate, formatDetailNumber } from '#/utils/erp-detail';
import { formatAmount, formatDate, getStatusLabel, getStatusType } from './data';
import PurchaseReturnFormModal from './modules/purchase-return-form-modal.vue';

defineOptions({ name: 'PurchaseReturnRecord' });

const formModalRef = ref<InstanceType<typeof PurchaseReturnFormModal>>();
const detailVisible = ref(false);
const detailData = ref<PurchaseReturn>();
const approvalInfo = ref<BusinessTicketInfo | null>(null);
const refundRows = ref<ReturnRefund[]>([]);
const refundDlg = ref(false);
const accountOptions = ref<any[]>([]);
const refundForm = ref({ account_id: '', refund_date: new Date().toISOString().slice(0, 10), amount: 0, remark: '' });

// 选项数据
const supplierOptions = ref<any[]>([]);

const statusOptions = [
  { label: '草稿', value: 'draft' },
  { label: '待审核', value: 'pending' },
  { label: '已审核', value: 'approved' },
  { label: '已完成', value: 'completed' },
  { label: '已取消', value: 'cancelled' },
];

const searchFormSchema = [
  {
    component: 'Input',
    fieldName: 'number',
    label: '退货编号',
    componentProps: {
      placeholder: '请输入退货编号',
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
    fieldName: 'status',
    label: '状态',
    componentProps: {
      options: statusOptions,
      placeholder: '请选择状态',
    },
  },
  {
    component: 'DatePicker',
    fieldName: 'dateRange',
    label: '退货日期',
    componentProps: {
      type: 'daterange',
      'range-separator': '至',
      'start-placeholder': '开始日期',
      'end-placeholder': '结束日期',
      format: 'YYYY-MM-DD',
      'value-format': 'YYYY-MM-DD',
    },
  },
];

const [Table, tableApi] = useZqTable({
  gridOptions: {
    columns: [
      {
        key: 'number',
        label: '退货编号',
        width: 150,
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
        key: 'purchase_in_number',
        label: '来源入库单',
        width: 150,
      },
      {
        key: 'return_date',
        label: '退货日期',
        width: 120,
        cellRenderer: ({ row, rowData }: any) => {
          const currentRow = resolveGridRow(row, rowData);
          if (!currentRow) {
            return '-';
          }
          return formatDate(currentRow.return_date);
        },
      },
      {
        key: 'total_amount',
        label: '退货总金额',
        width: 120,
        align: 'right',
        cellRenderer: ({ row, rowData }: any) => {
          const currentRow = resolveGridRow(row, rowData);
          if (!currentRow) {
            return '-';
          }
          return formatAmount(currentRow.total_amount || 0);
        },
      },
      {
        key: 'refund_amount',
        label: '退款金额',
        width: 120,
        align: 'right',
        cellRenderer: ({ row, rowData }: any) => {
          const currentRow = resolveGridRow(row, rowData);
          if (!currentRow) {
            return '-';
          }
          return formatAmount(currentRow.refund_amount || 0);
        },
      },
      {
        key: 'status',
        label: '状态',
        width: 100,
        align: 'center',
        cellRenderer: ({ row, rowData }: any) => {
          const currentRow = resolveGridRow(row, rowData);
          if (!currentRow) {
            return '-';
          }
          return h(
            ElTag,
            {
              type: getStatusType(currentRow.status || ''),
              size: 'small',
            },
            () => getStatusLabel(currentRow.status || ''),
          );
        },
      },
      {
        key: 'remark',
        label: '备注',
        minWidth: 160,
      },
      {
        key: 'actions',
        label: '操作',
        width: 220,
        fixed: 'right' as any,
        align: 'center',
        cellRenderer: ({ row, rowData }: any) => {
          const currentRow = resolveGridRow(row, rowData);
          if (!currentRow?.id) {
            return '-';
          }
          return h('div', { class: 'flex items-center gap-2' }, [
            h(
              ElButton,
              {
                link: true,
                type: 'primary',
                onClick: () => viewDetail(currentRow),
              },
              () => '详情',
            ),
            h(
              ElButton,
              {
                link: true,
                type: 'success',
                onClick: () => handlePrint(currentRow),
              },
              () => '打印',
            ),
            currentRow.status === 'draft' &&
              h(
                ElButton,
                {
                  link: true,
                  type: 'primary',
                  onClick: () => handleEdit(currentRow),
                },
                () => '编辑',
              ),
            currentRow.status === 'draft' &&
              h(
                ElButton,
                {
                  link: true,
                  type: 'warning',
                  onClick: () => handleSubmitApproval(currentRow),
                },
                () => '提交审批',
              ),
            currentRow.status === 'draft' &&
              h(
                ElButton,
                {
                  link: true,
                  type: 'danger',
                  onClick: () => cancelPurchaseReturn(currentRow),
                },
                () => '取消',
              ),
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
          const res = await getPurchaseReturnListApi({
            page: params.page.currentPage,
            pageSize: params.page.pageSize,
            number: params.form?.number,
            supplier_id: params.form?.supplier_id,
            status: params.form?.status,
            return_date_start: params.form?.dateRange?.[0],
            return_date_end: params.form?.dateRange?.[1],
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

function resolveGridRow(row: any, rowData: any) {
  if (rowData?.id) return rowData;
  if (row?.id) return row;
  return rowData || row;
}

/**
 * 获取选项数据
 */
async function fetchOptions() {
  try {
    const supplierResponse = await getSupplierOptionsApi();
    supplierOptions.value = supplierResponse || [];
    tableApi.formApi?.updateSchema?.([
      {
        fieldName: 'supplier_id',
        componentProps: {
          options: supplierOptions.value,
        },
      },
    ]);
  } catch (error) {
    console.error('获取选项数据失败:', error);
  }
}

/**
 * 查看详情
 */
async function viewDetail(returnOrder: PurchaseReturn) {
  if (!returnOrder?.id) {
    ElMessage.error('当前采购退货单缺少主键，无法查看详情');
    return;
  }
  try {
    detailData.value = await getPurchaseReturnDetailApi(returnOrder.id);
    refundRows.value = await getPurchaseReturnRefundsApi(returnOrder.id);
    if (!accountOptions.value.length) accountOptions.value = (await getAllAccountApi()).map((a: any) => ({ label: a.name, value: a.id }));
    await loadApprovalInfo(returnOrder.id);
    detailVisible.value = true;
  } catch {
    ElMessage.error('获取详情失败');
  }
}

async function submitRefund() {
  if (!detailData.value?.id || !refundForm.value.account_id || refundForm.value.amount <= 0) return;
  await createPurchaseReturnRefundApi(detailData.value.id, refundForm.value);
  refundDlg.value = false;
  refundForm.value.amount = 0;
  refundRows.value = await getPurchaseReturnRefundsApi(detailData.value.id);
  detailData.value = await getPurchaseReturnDetailApi(detailData.value.id);
  ElMessage.success('退款单已创建，请完成过账');
}

async function postRefund(row: ReturnRefund) {
  await updateReturnRefundStatusApi(row.id, 'completed');
  if (detailData.value?.id) {
    refundRows.value = await getPurchaseReturnRefundsApi(detailData.value.id);
    detailData.value = await getPurchaseReturnDetailApi(detailData.value.id);
  }
  ElMessage.success('退款已过账');
}

async function cancelRefund(row: ReturnRefund) {
  await ElMessageBox.confirm('取消将冲销退款凭证并恢复退货单待退款金额，确认继续？', '取消退款', { type: 'warning' });
  await updateReturnRefundStatusApi(row.id, 'cancelled');
  if (detailData.value?.id) {
    refundRows.value = await getPurchaseReturnRefundsApi(detailData.value.id);
    detailData.value = await getPurchaseReturnDetailApi(detailData.value.id);
  }
  ElMessage.success('退款单已取消');
}

async function handlePrint(returnOrder: PurchaseReturn) {
  if (!returnOrder?.id) {
    ElMessage.error('当前退货单缺少主键，无法打印');
    return;
  }
  try {
    const detail = await getPurchaseReturnDetailApi(returnOrder.id);
    const html = buildSimplePrintHtml({
      title: '采购退货单',
      docNumber: detail.number || '',
      meta: [
        { label: '退货日期', value: detail.return_date || '-' },
        { label: '供应商', value: detail.supplier_name || '-' },
        { label: '仓库', value: detail.warehouse_name || '-' },
        { label: '来源入库单', value: detail.purchase_in_number || '-' },
        { label: '状态', value: getStatusLabel(detail.status || '') },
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
        { label: '退款金额', value: formatPrintNumber(detail.refund_amount) },
        { label: '退货合计', value: formatPrintNumber(detail.total_amount) },
      ],
      remark: detail.remark || '',
      signatures: [
        { label: '制单' },
        { label: '审核' },
        { label: '发货' },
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
    console.error('打印采购退货单失败', error);
    ElMessage.error('打印失败，请稍后重试');
  }
}

/**
 * 取消采购退货单
 */
async function cancelPurchaseReturn(returnOrder: PurchaseReturn) {
  if (returnOrder.status === 'cancelled') {
    ElMessage.warning('该采购退货单已取消');
    return;
  }

  ElMessageBox.confirm(
    `确定要取消采购退货单 "${returnOrder.number}" 吗？`,
    '取消确认',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
      showClose: false,
    },
  )
    .then(async () => {
      try {
        await updatePurchaseReturnStatusApi(returnOrder.id, { status: 'cancelled' });
        ElMessage.success('取消成功');
        tableApi?.reload();
      } catch {
        ElMessage.error('取消失败');
      }
    })
    .catch(() => {
      // 用户取消了操作
    });
}

async function loadApprovalInfo(returnId: string) {
  try {
    approvalInfo.value = await getBusinessTicketApi('purchase_return', returnId);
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

async function handleSubmitApproval(row: PurchaseReturn) {
  try {
    await createBusinessTicketApi({
      business_type: 'purchase_return',
      business_id: row.id,
      title: `采购退货单 ${row.number}`,
      data: {
        supplier_name: row.supplier_name || '',
        total_amount: row.total_amount || 0,
      },
    });
    ElMessage.success('采购退货单已提交审批');
    tableApi?.reload();
    if (detailVisible.value && detailData.value?.id === row.id) {
      await viewDetail(row);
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
        inputPlaceholder: action === 'approve' ? '例如：同意退货出库' : '例如：退货数量需核对',
      },
    );
    if (action === 'approve') {
      await approveWorkflowTicketApi(approvalInfo.value.ticket_id, result.value || '');
      ElMessage.success('已审批通过');
    } else {
      await rejectWorkflowTicketApi(approvalInfo.value.ticket_id, result.value || '');
      ElMessage.success('已驳回');
    }
    await viewDetail(detailData.value);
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

/**
 * 创建采购退货单
 */
function createPurchaseReturn() {
  formModalRef.value?.open();
}

function handleEdit(returnOrder: PurchaseReturn) {
  if (!returnOrder?.id) {
    ElMessage.error('当前采购退货单缺少主键，无法编辑');
    return;
  }
  formModalRef.value?.open(returnOrder);
}

onMounted(() => {
  fetchOptions();
});
</script>

<template>
  <Page auto-content-height>
    <Table @toolbar-refresh="fetchOptions">
      <template #toolbar-actions>
        <ElButton :icon="Plus" type="primary" @click="createPurchaseReturn">
          新增退货单
        </ElButton>
      </template>
    </Table>

    <PurchaseReturnFormModal ref="formModalRef" @success="tableApi?.reload()" />

    <ElDialog v-model="detailVisible" title="采购退货单详情" width="1080px">
      <div v-if="detailData" class="mb-3 flex justify-end">
        <ElButton type="primary" :disabled="detailData.status !== 'approved' && detailData.status !== 'completed'" @click="refundDlg = true">登记退款</ElButton>
      </div>
      <ErpDetailView
        v-if="detailData"
        :approval-visible="!!approvalInfo"
        eyebrow="采购退货详情"
        :number="detailData.number || '-'"
        :status-label="getStatusLabel(detailData.status || '')"
        :status-type="getStatusType(detailData.status || '')"
        :meta-items="[
          { label: '供应商', value: detailData.supplier_name || '-' },
          { label: '仓库', value: detailData.warehouse_name || '-' },
          { label: '来源入库单', value: detailData.purchase_in_number || '-' },
          { label: '退货日期', value: formatDetailDate(detailData.return_date) },
          { label: '创建时间', value: formatDetailDate(detailData.sys_create_datetime) },
        ]"
        :note="detailData.remark || ''"
        amount-label="退货总金额"
        :amount-value="formatDetailAmount(detailData.total_amount || 0)"
        :amount-sub="`退款金额 ${formatDetailAmount(detailData.refund_amount || 0)}`"
        :stats="[
          { label: '商品条数', value: formatDetailNumber(getDetailItemCount()) },
          { label: '退货数量', value: formatDetailNumber(getDetailTotalQuantity()) },
          { label: '退款金额', value: formatDetailAmount(detailData.refund_amount || 0) },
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
        <ElButton
          v-if="detailData?.status === 'draft'"
          type="primary"
          @click="handleEdit(detailData)"
        >
          编辑
        </ElButton>
      </template>
    </ElDialog>
    <ElDialog v-model="refundDlg" title="登记供应商退款" width="460px">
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

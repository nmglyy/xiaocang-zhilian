<script lang="ts" setup>
import type { Payment } from '#/api/core/finance';
import type { BusinessTicketInfo } from '#/api/core/workflow-business';

import { nextTick, onMounted, ref, h } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import { ElButton, ElDialog, ElMessage, ElTag } from 'element-plus';
import { ElMessageBox, ElTable, ElTableColumn } from 'element-plus';

import {
  getPaymentListApi,
  getPaymentDetailApi,
  updatePaymentStatusApi,
} from '#/api/core/finance';
import { useZqTable } from '#/components/zq-table';
import { getAllSupplierApi, getAllAccountApi, getAllChargeItemApi } from '#/api/core/erp-base';
import {
  approveWorkflowTicketApi,
  createBusinessTicketApi,
  getBusinessTicketApi,
  rejectWorkflowTicketApi,
} from '#/api/core/workflow-business';
import ErpDetailView from '#/components/erp-detail-view/index.vue';
import { formatDetailAmount, formatDetailDate, formatDetailNumber } from '#/utils/erp-detail';
import WorkflowApprovalFlow from '#/components/workflow-approval-flow/index.vue';
import PaymentFormModal from './modules/payment-form-modal.vue';
import { consumePaymentWriteOffPrefill } from '#/utils/erp-writeoff';

defineOptions({ name: 'PaymentList' });

const formModalRef = ref<InstanceType<typeof PaymentFormModal>>();
const detailVisible = ref(false);
const detailData = ref<Payment>();
const approvalInfo = ref<BusinessTicketInfo | null>(null);

const statusOptions = [
  { label: '草稿', value: 'draft' },
  { label: '待审核', value: 'pending' },
  { label: '已审核', value: 'approved' },
  { label: '部分付款', value: 'partial' },
  { label: '已付款', value: 'completed' },
  { label: '已取消', value: 'cancelled' },
];

const supplierOptions = ref<any[]>([]);
const accountOptions = ref<any[]>([]);
const chargeItemOptions = ref<any[]>([]);

// 搜索表单
const searchFormSchema = [
  {
    component: 'Input',
    fieldName: 'number',
    label: '付款单号',
    componentProps: {
      placeholder: '请输入付款单号',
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
    fieldName: 'account_id',
    label: '付款账户',
    componentProps: {
      options: accountOptions.value,
      placeholder: '请选择账户',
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
      label: '付款单号',
      width: 140,
    },
    {
      key: 'payment_date',
      label: '付款日期',
      width: 120,
    },
    {
      key: 'supplier_name',
      label: '供应商',
      width: 150,
    },
    {
      key: 'account_name',
      label: '付款账户',
      width: 120,
    },
    {
      key: 'charge_item_name',
      label: '付款项目',
      width: 120,
    },
    {
      key: 'total_amount',
      label: '应付金额',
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
      cellRenderer: ({ row, rowData }: { row?: Payment; rowData?: Payment }) => {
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
      fixed: true,
      align: 'center',
      cellRenderer: ({ row, rowData }: { row?: Payment; rowData?: Payment }) => {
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
          (currentRow.status === 'draft' || currentRow.status === 'pending') && h(ElButton, {
            link: true,
            type: 'primary',
            onClick: () => handleEdit(currentRow),
          }, () => '编辑'),
          currentRow.status === 'draft' && h(ElButton, {
            link: true,
            type: 'warning',
            onClick: () => handleSubmitApproval(currentRow),
          }, () => '提交审核'),
          currentRow.status === 'approved' && h(ElButton, {
            link: true,
            type: 'success',
            onClick: () => handleUpdateStatus(currentRow, 'completed'),
          }, () => '确认付款'),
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
          const res = await getPaymentListApi({
            page: params.page.currentPage,
            pageSize: params.page.pageSize,
            number: params.form?.number,
            supplier_id: params.form?.supplier_id,
            account_id: params.form?.account_id,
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

function handleEdit(row: Payment) {
  formModalRef.value?.open(row);
}

async function handleDetail(row: Payment) {
  try {
    const detail = await getPaymentDetailApi(row.id);
    detailData.value = detail;
    await loadApprovalInfo(row.id);
    detailVisible.value = true;
  } catch {
    ElMessage.error('获取详情失败');
  }
}

async function loadApprovalInfo(paymentId: string) {
  try {
    approvalInfo.value = await getBusinessTicketApi('payment', paymentId);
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

async function handleSubmitApproval(row: Payment) {
  try {
    await createBusinessTicketApi({
      business_type: 'payment',
      business_id: row.id,
      title: `付款单 ${row.number}`,
      data: {
        supplier_name: row.supplier_name || '',
        total_amount: row.total_amount || 0,
      },
    });
    ElMessage.success('付款单已提交审批');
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
        inputPlaceholder: action === 'approve' ? '例如：同意付款' : '例如：付款金额需复核',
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

async function handleUpdateStatus(row: Payment, status: string) {
  try {
    await updatePaymentStatusApi(row.id, { status });
    ElMessage.success('状态更新成功');
    tableApi?.reload();
  } catch {
    ElMessage.error('状态更新失败');
  }
}

function getDetailItemCount() {
  return detailData.value?.items?.length || 0;
}

function getDetailPaymentAmount() {
  return (detailData.value?.items || []).reduce((sum, item) => {
    return sum + Number(item.amount || 0);
  }, 0);
}

async function loadOptions() {
  const [suppliers, accounts, chargeItems] = await Promise.all([
    getAllSupplierApi(),
    getAllAccountApi(),
    getAllChargeItemApi(),
  ]);
  supplierOptions.value = suppliers.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  accountOptions.value = accounts.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  chargeItemOptions.value = chargeItems.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
}

async function consumeWriteOffPrefill() {
  const prefill = consumePaymentWriteOffPrefill();
  if (!prefill) return;
  await nextTick();
  await formModalRef.value?.openForWriteOff(prefill);
}

// 初始化
loadOptions();
onMounted(() => {
  void consumeWriteOffPrefill();
});
</script>

<template>
  <Page auto-content-height>
    <Table @toolbar-refresh="loadOptions">
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          新建付款单
        </ElButton>
      </template>
    </Table>

    <PaymentFormModal ref="formModalRef" @success="tableApi?.reload()" />

    <ElDialog v-model="detailVisible" title="付款单详情" width="1080px">
      <ErpDetailView
        v-if="detailData"
        :approval-visible="!!approvalInfo"
        eyebrow="财务付款详情"
        :number="detailData.number || '-'"
        :status-label="getStatusText(detailData.status || '')"
        :status-type="getStatusType(detailData.status || '')"
        :meta-items="[
          { label: '供应商', value: detailData.supplier_name || '-' },
          { label: '付款账户', value: detailData.account_name || '-' },
          { label: '付款项目', value: detailData.charge_item_name || '-' },
          { label: '付款日期', value: formatDetailDate(detailData.payment_date) },
          { label: '创建时间', value: formatDetailDate(detailData.sys_create_datetime) },
        ]"
        :note="detailData.remark || ''"
        amount-label="应付金额"
        :amount-value="formatDetailAmount(detailData.total_amount || 0)"
        :amount-sub="`已付金额 ${formatDetailAmount(detailData.paid_amount || 0)}`"
        :stats="[
          { label: '明细条数', value: formatDetailNumber(getDetailItemCount()) },
          { label: '明细付款合计', value: formatDetailAmount(getDetailPaymentAmount()) },
          { label: '已付金额', value: formatDetailAmount(detailData.paid_amount || 0) },
          { label: '待付金额', value: formatDetailAmount((detailData.total_amount || 0) - (detailData.paid_amount || 0)) },
        ]"
        table-title="付款明细"
        :table-extra="`共 ${getDetailItemCount()} 条`"
      >
        <template #table>
          <ElTable :data="detailData.items || []" border stripe>
            <ElTableColumn type="index" width="56" label="序号" align="center" />
            <ElTableColumn label="结算类型" min-width="100">
              <template #default="{ row }">
                {{
                  row.settle_type === 'opening'
                    ? '期初往来'
                    : row.settle_type === 'advance'
                      ? '预付款'
                      : row.purchase_in_number || row.purchase_in_id
                        ? '采购入库'
                        : row.settle_type === 'purchase_in'
                          ? '采购入库'
                          : '预付款'
                }}
              </template>
            </ElTableColumn>
            <ElTableColumn prop="purchase_in_number" label="入库单号" min-width="160">
              <template #default="{ row }">
                {{ row.purchase_in_number || '-' }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="付款金额" width="140" align="right">
              <template #default="{ row }">
                {{ formatDetailAmount(row.amount || 0) }}
              </template>
            </ElTableColumn>
            <ElTableColumn prop="remark" label="备注" min-width="180">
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
          v-if="detailData?.status === 'approved'"
          type="primary"
          @click="handleUpdateStatus(detailData, 'completed')"
        >
          确认付款
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

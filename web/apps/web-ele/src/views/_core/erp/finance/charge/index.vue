<script lang="ts" setup>
import type { Charge } from '#/api/core/finance';
import type { BusinessTicketInfo } from '#/api/core/workflow-business';

import { ref, h } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import { ElButton, ElDialog, ElMessage, ElTag } from 'element-plus';
import { ElMessageBox, ElTable, ElTableColumn } from 'element-plus';

import {
  getChargeListApi,
  getChargeDetailApi,
  updateChargeStatusApi,
} from '#/api/core/finance';
import { useZqTable } from '#/components/zq-table';
import { getAllAccountApi, getAllChargeItemApi } from '#/api/core/erp-base';
import {
  approveWorkflowTicketApi,
  createBusinessTicketApi,
  getBusinessTicketApi,
  rejectWorkflowTicketApi,
} from '#/api/core/workflow-business';
import ErpDetailView from '#/components/erp-detail-view/index.vue';
import { formatDetailAmount, formatDetailDate } from '#/utils/erp-detail';
import WorkflowApprovalFlow from '#/components/workflow-approval-flow/index.vue';
import ChargeFormModal from './modules/charge-form-modal.vue';

defineOptions({ name: 'ChargeList' });

const formModalRef = ref<InstanceType<typeof ChargeFormModal>>();
const detailVisible = ref(false);
const detailData = ref<Charge>();
const approvalInfo = ref<BusinessTicketInfo | null>(null);

const statusOptions = [
  { label: '草稿', value: 'draft' },
  { label: '待审核', value: 'pending' },
  { label: '已审核', value: 'approved' },
  { label: '已确认', value: 'completed' },
  { label: '已取消', value: 'cancelled' },
];

const typeOptions = [
  { label: '收入', value: 'income' },
  { label: '支出', value: 'expenditure' },
];

const accountOptions = ref<Array<{ label: string; value: string }>>([]);
const chargeItemOptions = ref<Array<{ label: string; value: string }>>([]);

const searchFormSchema = [
  {
    component: 'Input',
    fieldName: 'number',
    label: '单据编号',
    componentProps: {
      placeholder: '请输入单据编号',
    },
  },
  {
    component: 'Select',
    fieldName: 'type',
    label: '类型',
    componentProps: {
      options: typeOptions,
      placeholder: '请选择类型',
    },
  },
  {
    component: 'Select',
    fieldName: 'account_id',
    label: '收支账户',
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
      label: '单据编号',
      width: 140,
    },
    {
      key: 'charge_date',
      label: '收支日期',
      width: 120,
    },
    {
      key: 'type',
      label: '类型',
      width: 100,
      align: 'center',
      cellRenderer: ({ row, rowData }: { row?: Charge; rowData?: Charge }) => {
        const currentRow = row || rowData;
        if (!currentRow) {
          return '-';
        }
        const typeMap: Record<string, any> = {
          income: { text: '收入', color: 'success' },
          expenditure: { text: '支出', color: 'danger' },
        };
        const config = typeMap[currentRow.type] || { text: currentRow.type, color: 'info' };
        return h(ElTag, {
          type: config.color,
          size: 'small',
        }, () => config.text);
      },
    },
    {
      key: 'account_name',
      label: '收支账户',
      width: 150,
    },
    {
      key: 'charge_item_name',
      label: '收支项目',
      width: 150,
    },
    {
      key: 'amount',
      label: '金额',
      width: 120,
      align: 'right',
    },
    {
      key: 'status',
      label: '状态',
      width: 100,
      align: 'center',
      cellRenderer: ({ row, rowData }: { row?: Charge; rowData?: Charge }) => {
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
      width: 180,
      fixed: true,
      align: 'center',
      cellRenderer: ({ row, rowData }: { row?: Charge; rowData?: Charge }) => {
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
          }, () => '确认'),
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
          const res = await getChargeListApi({
            page: params.page.currentPage,
            pageSize: params.page.pageSize,
            number: params.form?.number,
            type: params.form?.type,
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

function handleEdit(row: Charge) {
  formModalRef.value?.open(row);
}

async function handleDetail(row: Charge) {
  try {
    const detail = await getChargeDetailApi(row.id);
    detailData.value = detail;
    await loadApprovalInfo(row.id);
    detailVisible.value = true;
  } catch {
    ElMessage.error('获取详情失败');
  }
}

async function loadApprovalInfo(chargeId: string) {
  try {
    approvalInfo.value = await getBusinessTicketApi('charge', chargeId);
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

async function handleSubmitApproval(row: Charge) {
  try {
    await createBusinessTicketApi({
      business_type: 'charge',
      business_id: row.id,
      title: `收支记录 ${row.number}`,
      data: {
        type: row.type,
        amount: row.amount || 0,
      },
    });
    ElMessage.success('收支记录已提交审批');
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
        inputPlaceholder: action === 'approve' ? '例如：同意确认' : '例如：金额需核对',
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

async function handleUpdateStatus(row: Charge, status: string) {
  try {
    await updateChargeStatusApi(row.id, { status });
    ElMessage.success('状态更新成功');
    tableApi?.reload();
  } catch {
    ElMessage.error('状态更新失败');
  }
}

function getChargeTypeText(type?: string) {
  return typeOptions.find((item) => item.value === type)?.label || type || '-';
}

async function loadOptions() {
  const [accounts, chargeItems] = await Promise.all([
    getAllAccountApi(),
    getAllChargeItemApi(),
  ]);
  accountOptions.value = accounts.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  chargeItemOptions.value = chargeItems.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  tableApi.formApi?.updateSchema?.([
    {
      fieldName: 'account_id',
      componentProps: {
        options: accountOptions.value,
      },
    },
  ]);
}

// 初始化
loadOptions();
</script>

<template>
  <Page auto-content-height>
    <Table @toolbar-refresh="loadOptions">
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          新建收支记录
        </ElButton>
      </template>
    </Table>

    <ChargeFormModal ref="formModalRef" @success="tableApi?.reload()" />

    <ElDialog v-model="detailVisible" title="收支记录详情" width="1080px">
      <ErpDetailView
        v-if="detailData"
        :approval-visible="!!approvalInfo"
        eyebrow="财务收支详情"
        :number="detailData.number || '-'"
        :status-label="getStatusText(detailData.status || '')"
        :status-type="getStatusType(detailData.status || '')"
        :meta-items="[
          { label: '类型', value: getChargeTypeText(detailData.type) },
          { label: '收支账户', value: detailData.account_name || '-' },
          { label: '收支项目', value: detailData.charge_item_name || '-' },
          { label: '收支日期', value: formatDetailDate(detailData.charge_date) },
          { label: '创建时间', value: formatDetailDate(detailData.sys_create_datetime) },
        ]"
        :note="detailData.remark || ''"
        amount-label="收支金额"
        :amount-value="formatDetailAmount(detailData.amount || 0)"
        :amount-sub="detailData.type === 'income' ? '收入登记' : '支出登记'"
        :stats="[
          { label: '业务类型', value: getChargeTypeText(detailData.type) },
          { label: '账户', value: detailData.account_name || '-' },
          { label: '项目', value: detailData.charge_item_name || '-' },
          { label: '状态', value: getStatusText(detailData.status || '') },
        ]"
      >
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
          确认
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

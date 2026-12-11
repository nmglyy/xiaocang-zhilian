<script lang="ts" setup>
import type { StockOut } from '#/api/core/warehouse';
import type { BusinessTicketInfo } from '#/api/core/workflow-business';

import { onMounted, ref, h } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import { ElButton, ElDialog, ElMessage, ElMessageBox, ElTable, ElTableColumn, ElTag } from 'element-plus';

import {
  getStockOutListApi,
  getStockOutDetailApi,
  updateStockOutStatusApi,
} from '#/api/core/warehouse';
import { useZqTable } from '#/components/zq-table';
import { getAllWarehouseApi } from '#/api/core/erp-base';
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
import { formatDetailDate, formatDetailNumber } from '#/utils/erp-detail';
import ErpDetailView from '#/components/erp-detail-view/index.vue';
import WorkflowApprovalFlow from '#/components/workflow-approval-flow/index.vue';
import  StockOutFormModal  from './modules/stock-out-form-modal.vue';

defineOptions({ name: 'StockOutList' });

const formModalRef = ref<InstanceType<typeof StockOutFormModal>>();
const detailVisible = ref(false);
const detailData = ref<StockOut>();
const approvalInfo = ref<BusinessTicketInfo | null>(null);

const statusOptions = [
  { label: '草稿', value: 'draft' },
  { label: '待审核', value: 'pending' },
  { label: '已审核', value: 'approved' },
  { label: '部分出库', value: 'partial' },
  { label: '已出库', value: 'completed' },
  { label: '已取消', value: 'cancelled' },
];

const typeOptions = [
  { label: '销售出库', value: 'sales' },
  { label: '采购退货出库', value: 'purchase_return' },
  { label: '调拨出库', value: 'transfer' },
  { label: '盘点出库', value: 'check' },
];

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
    fieldName: 'warehouse_id',
    label: '仓库',
    componentProps: {
      options: warehouseOptions.value,
      placeholder: '请选择仓库',
    },
  },
  {
    component: 'Select',
    fieldName: 'type',
    label: '出库类型',
    componentProps: {
      options: typeOptions,
      placeholder: '请选择类型',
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
      key: 'warehouse_name',
      label: '仓库',
      width: 120,
    },
    {
      key: 'type',
      label: '出库类型',
      width: 120,
      cellRenderer: ({ row, rowData }: { row?: StockOut; rowData?: StockOut }) => {
        const currentRow = row || rowData;
        if (!currentRow) {
          return '-';
        }

        const option = typeOptions.find((item) => item.value === currentRow.type);
        return option?.label || currentRow.type || '-';
      },
    },
    {
      key: 'source_order_number',
      label: '来源单据',
      width: 140,
    },
    {
      key: 'total_quantity',
      label: '总数量',
      width: 100,
      align: 'right',
    },
    {
      key: 'completed_quantity',
      label: '已出库数量',
      width: 120,
      align: 'right',
    },
    {
      key: 'status',
      label: '状态',
      width: 100,
      align: 'center',
      cellRenderer: ({ row, rowData }: { row?: StockOut; rowData?: StockOut }) => {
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
      cellRenderer: ({ row, rowData }: { row?: StockOut; rowData?: StockOut }) => {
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
          }, () => '提交审核'),
          currentRow.status === 'approved' && h(ElButton, {
            link: true,
            type: 'success',
            onClick: () => handleUpdateStatus(currentRow, 'completed'),
          }, () => '确认出库'),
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
          const res = await getStockOutListApi({
            page: params.page.currentPage,
            pageSize: params.page.pageSize,
            number: params.form?.number,
            warehouse_id: params.form?.warehouse_id,
            type: params.form?.type,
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

function handleEdit(row: StockOut) {
  formModalRef.value?.open(row);
}

async function handleDetail(row: StockOut) {
  try {
    const detail = await getStockOutDetailApi(row.id);
    detailData.value = detail;
    await loadApprovalInfo(row.id);
    detailVisible.value = true;
  } catch {
    ElMessage.error('获取详情失败');
  }
}

async function handlePrint(row: StockOut) {
  if (!row?.id) {
    ElMessage.error('当前出库单缺少主键，无法打印');
    return;
  }
  try {
    const detail = await getStockOutDetailApi(row.id);
    const html = buildSimplePrintHtml({
      title: '其他出库单',
      docNumber: detail.number || '',
      meta: [
        { label: '出库日期', value: detail.out_date || '-' },
        { label: '仓库', value: detail.warehouse_name || '-' },
        {
          label: '出库类型',
          value: typeOptions.find((t) => t.value === detail.type)?.label || detail.type || '-',
        },
        { label: '来源单据', value: detail.source_order_number || '-' },
        { label: '状态', value: getStatusText(detail.status || '') },
      ],
      columns: [
        { title: '序号', width: '48px', align: 'center', value: (_row, index) => index + 1 },
        { title: '商品编号', width: '100px', value: (item) => item.goods_number || '-' },
        { title: '商品名称', value: (item) => item.goods_name || '' },
        { title: '规格', width: '100px', value: (item) => item.goods_spec || '-' },
        { title: '单位', width: '56px', align: 'center', value: (item) => item.unit_name || '-' },
        { title: '批次', width: '90px', value: (item) => item.batch_number || '-' },
        { title: '数量', width: '72px', align: 'right', value: (item) => formatPrintNumber(item.quantity) },
        { title: '单价', width: '80px', align: 'right', value: (item) => formatPrintNumber(item.price) },
      ],
      rows: detail.items || [],
      summary: [
        { label: '总数量', value: formatPrintNumber(detail.total_quantity) },
        { label: '已出库数量', value: formatPrintNumber(detail.completed_quantity) },
      ],
      remark: detail.remark || '',
      signatures: [
        { label: '制单' },
        { label: '审核' },
        { label: '发货' },
        { label: '仓管' },
      ],
      footerLeft: `打印时间：${new Date().toLocaleString()}`,
      footerRight: '白联存根 / 黄联仓库',
    });
    if (!openPrintWindow(html)) {
      ElMessage.error('浏览器拦截了打印窗口，请允许弹窗后重试');
      return;
    }
  } catch (error) {
    console.error('打印出库单失败', error);
    ElMessage.error('打印失败，请稍后重试');
  }
}

async function loadApprovalInfo(orderId: string) {
  try {
    approvalInfo.value = await getBusinessTicketApi('stock_out', orderId);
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

async function handleSubmitApproval(row: StockOut) {
  try {
    await createBusinessTicketApi({
      business_type: 'stock_out',
      business_id: row.id,
      title: `其他出库单 ${row.number}`,
      data: {
        warehouse_name: row.warehouse_name || '',
        total_quantity: row.total_quantity || 0,
      },
    });
    ElMessage.success('出库单已提交审批');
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
        inputPlaceholder: action === 'approve' ? '例如：同意出库' : '例如：出库明细需核对',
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

async function handleUpdateStatus(row: StockOut, status: string) {
  try {
    await updateStockOutStatusApi(row.id, { status });
    ElMessage.success('状态更新成功');
    tableApi?.reload();
  } catch {
    ElMessage.error('状态更新失败');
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
  const warehouses = await getAllWarehouseApi();
  warehouseOptions.value = warehouses.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  tableApi.formApi?.updateSchema?.([
    {
      fieldName: 'warehouse_id',
      componentProps: {
        options: warehouseOptions.value,
      },
    },
  ]);
}

onMounted(() => {
  loadOptions();
});
</script>

<template>
  <Page auto-content-height>
    <Table @toolbar-refresh="loadOptions">
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          新建出库单
        </ElButton>
      </template>
    </Table>

    <StockOutFormModal ref="formModalRef" @success="tableApi?.reload()" />

    <ElDialog v-model="detailVisible" title="出库单详情" width="1080px">
      <ErpDetailView
        v-if="detailData"
        :approval-visible="!!approvalInfo"
        eyebrow="库存出库详情"
        :number="detailData.number || '-'"
        :status-label="getStatusText(detailData.status || '')"
        :status-type="getStatusType(detailData.status || '')"
        :meta-items="[
          { label: '仓库', value: detailData.warehouse_name || '-' },
          { label: '出库类型', value: typeOptions.find(t => t.value === detailData?.type)?.label || '-' },
          { label: '来源单据', value: detailData.source_order_number || '-' },
          { label: '出库日期', value: formatDetailDate(detailData.out_date) },
          { label: '创建时间', value: formatDetailDate(detailData.sys_create_datetime) },
        ]"
        :note="detailData.remark || ''"
        amount-label="执行进度"
        :amount-value="`${formatDetailNumber(detailData.completed_quantity || 0)} / ${formatDetailNumber(detailData.total_quantity || 0)}`"
        :amount-sub="`已出库 ${formatDetailNumber(detailData.completed_quantity || 0)}，目标 ${formatDetailNumber(detailData.total_quantity || 0)}`"
        :stats="[
          { label: '商品条数', value: formatDetailNumber(getDetailItemCount()) },
          { label: '出库数量', value: formatDetailNumber(getDetailTotalQuantity()) },
          { label: '目标数量', value: formatDetailNumber(detailData.total_quantity || 0) },
          { label: '已完成数量', value: formatDetailNumber(detailData.completed_quantity || 0) },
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
            <ElTableColumn prop="location_code" label="库位" width="110" align="center">
              <template #default="{ row }">
                {{ row.location_code || '-' }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="数量" width="100" align="right">
              <template #default="{ row }">
                {{ formatDetailNumber(row.quantity || 0) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="单价" width="120" align="right">
              <template #default="{ row }">
                {{ formatDetailNumber(row.price || 0) }}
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
          v-if="detailData?.status === 'approved'"
          type="primary"
          @click="handleUpdateStatus(detailData, 'completed')"
        >
          确认出库
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

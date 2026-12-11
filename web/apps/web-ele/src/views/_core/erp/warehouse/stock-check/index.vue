<script lang="ts" setup>
import type { StockCheck } from '#/api/core/warehouse';
import type { BusinessTicketInfo } from '#/api/core/workflow-business';

import { ref, h, onMounted } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';
import { ElButton, ElDialog, ElMessage, ElMessageBox, ElTable, ElTableColumn, ElTag } from 'element-plus';


import {
  getStockCheckListApi,
  getStockCheckDetailApi,
  updateStockCheckStatusApi,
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
import StockCheckFormModal from './modules/stock-check-form-modal.vue';

defineOptions({ name: 'StockCheckList' });

const formModalRef = ref<InstanceType<typeof StockCheckFormModal>>();
const detailVisible = ref(false);
const detailData = ref<StockCheck>();
const approvalInfo = ref<BusinessTicketInfo | null>(null);

const statusOptions = [
  { label: '草稿', value: 'draft' },
  { label: '待审核', value: 'pending' },
  { label: '已审核', value: 'approved' },
  { label: '已完成', value: 'completed' },
  { label: '已取消', value: 'cancelled' },
];

const warehouseOptions = ref<any[]>([]);

const searchFormSchema = [
  {
    component: 'Input',
    fieldName: 'number',
    label: '盘点单号',
    componentProps: {
      placeholder: '请输入盘点单号',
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
      label: '盘点单号',
      width: 140,
    },
    {
      key: 'check_date',
      label: '盘点日期',
      width: 120,
    },
    {
      key: 'warehouse_name',
      label: '仓库',
      width: 150,
    },
    {
      key: 'total_difference',
      label: '差异数量',
      width: 120,
      align: 'right',
    },
    {
      key: 'status',
      label: '状态',
      width: 100,
      align: 'center',
      cellRenderer: ({ row, rowData }: { row?: StockCheck; rowData?: StockCheck }) => {
        const currentRow = row || rowData;
        if (!currentRow) {
          return '-';
        }
        return h(ElTag, {
          type: getStatusType(currentRow.status),
          size: 'small',
        }, { default: () => getStatusText(currentRow.status) });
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
      cellRenderer: ({ row, rowData }: { row?: StockCheck; rowData?: StockCheck }) => {
        const currentRow = row || rowData;
        if (!currentRow) {
          return '-';
        }
        return h('div', { class: 'flex items-center gap-2' }, [
          h(ElButton, {
            link: true,
            type: 'primary',
            onClick: () => handleDetail(currentRow),
          }, { default: () => '详情' }),
          h(ElButton, {
            link: true,
            type: 'success',
            onClick: () => handlePrint(currentRow),
          }, { default: () => '打印' }),
          (currentRow.status === 'draft' || currentRow.status === 'pending') && h(ElButton, {
            link: true,
            type: 'primary',
            onClick: () => handleEdit(currentRow),
          }, { default: () => '编辑' }),
          currentRow.status === 'draft' && h(ElButton, {
            link: true,
            type: 'warning',
            onClick: () => handleSubmitApproval(currentRow),
          }, { default: () => '提交审核' }),
          currentRow.status === 'approved' && h(ElButton, {
            link: true,
            type: 'success',
            onClick: () => handleUpdateStatus(currentRow, 'completed'),
          }, { default: () => '确认盘点' }),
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
          const res = await getStockCheckListApi({
            page: params.page.currentPage,
            pageSize: params.page.pageSize,
            number: params.form?.number,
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

function handleEdit(row: StockCheck) {
  formModalRef.value?.open(row);
}

async function handleDetail(row: StockCheck) {
  try {
    const detail = await getStockCheckDetailApi(row.id);
    detailData.value = detail;
    await loadApprovalInfo(row.id);
    detailVisible.value = true;
  } catch {
    ElMessage.error('获取详情失败');
  }
}

async function handlePrint(row: StockCheck) {
  if (!row?.id) {
    ElMessage.error('当前盘点单缺少主键，无法打印');
    return;
  }
  try {
    const detail = await getStockCheckDetailApi(row.id);
    const html = buildSimplePrintHtml({
      title: '盘点单',
      docNumber: detail.number || '',
      meta: [
        { label: '盘点日期', value: detail.check_date || '-' },
        { label: '仓库', value: detail.warehouse_name || '-' },
        { label: '状态', value: getStatusText(detail.status || '') },
      ],
      columns: [
        { title: '序号', width: '48px', align: 'center', value: (_row, index) => index + 1 },
        { title: '商品编号', width: '100px', value: (item) => item.goods_number || '-' },
        { title: '商品名称', value: (item) => item.goods_name || '' },
        { title: '规格', width: '100px', value: (item) => item.goods_spec || '-' },
        { title: '单位', width: '56px', align: 'center', value: (item) => item.unit_name || '-' },
        {
          title: '账面',
          width: '72px',
          align: 'right',
          value: (item) => formatPrintNumber(item.book_quantity),
        },
        {
          title: '实盘',
          width: '72px',
          align: 'right',
          value: (item) => formatPrintNumber(item.actual_quantity),
        },
        {
          title: '差异',
          width: '72px',
          align: 'right',
          value: (item) => formatPrintNumber(item.difference_quantity),
        },
      ],
      rows: detail.items || [],
      summary: [{ label: '总差异数量', value: formatPrintNumber(detail.total_difference) }],
      remark: detail.remark || '',
      signatures: [
        { label: '制单' },
        { label: '审核' },
        { label: '盘点人' },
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
    console.error('打印盘点单失败', error);
    ElMessage.error('打印失败，请稍后重试');
  }
}

async function loadApprovalInfo(orderId: string) {
  try {
    approvalInfo.value = await getBusinessTicketApi('stock_check', orderId);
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

async function handleSubmitApproval(row: StockCheck) {
  try {
    await createBusinessTicketApi({
      business_type: 'stock_check',
      business_id: row.id,
      title: `盘点单 ${row.number}`,
      data: {
        warehouse_name: row.warehouse_name || '',
        total_difference: row.total_difference || 0,
      },
    });
    ElMessage.success('盘点单已提交审批');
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
        inputPlaceholder: action === 'approve' ? '例如：同意盘点' : '例如：差异数量需复核',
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

async function handleUpdateStatus(row: StockCheck, status: string) {
  try {
    await updateStockCheckStatusApi(row.id, { status });
    ElMessage.success('状态更新成功');
    tableApi?.reload();
  } catch {
    ElMessage.error('状态更新失败');
  }
}

function getDetailItemCount() {
  return detailData.value?.items?.length || 0;
}

function getDetailDifferenceQuantity() {
  return (detailData.value?.items || []).reduce((sum, item) => {
    return sum + Number(item.difference_quantity || 0);
  }, 0);
}

async function loadOptions() {
  try {
    const warehouses = await getAllWarehouseApi();
    const options = warehouses.map((item: any) => ({
      label: item.name,
      value: item.id,
    }));
    warehouseOptions.value = options;

    if (tableApi.formApi?.updateSchema) {
      tableApi.formApi.updateSchema([
        {
          fieldName: 'warehouse_id',
          componentProps: {
            options,
          },
        },
      ]);
    }
  } catch {
    ElMessage.error('加载仓库数据失败');
  }
}

// 初始化
onMounted(() => {
  loadOptions();
});
</script>

<template>
  <Page auto-content-height>
    <Table @toolbar-refresh="loadOptions">
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          新建盘点单
        </ElButton>
      </template>
    </Table>

    <StockCheckFormModal ref="formModalRef" @success="tableApi?.reload()" />

    <ElDialog v-model="detailVisible" title="盘点单详情" width="1080px">
      <ErpDetailView
        v-if="detailData"
        :approval-visible="!!approvalInfo"
        eyebrow="库存盘点详情"
        :number="detailData.number || '-'"
        :status-label="getStatusText(detailData.status || '')"
        :status-type="getStatusType(detailData.status || '')"
        :meta-items="[
          { label: '仓库', value: detailData.warehouse_name || '-' },
          { label: '盘点日期', value: formatDetailDate(detailData.check_date) },
          { label: '创建时间', value: formatDetailDate(detailData.sys_create_datetime) },
        ]"
        :note="detailData.remark || ''"
        amount-label="总差异数量"
        :amount-value="formatDetailNumber(detailData.total_difference || 0)"
        :amount-sub="`明细累计差异 ${formatDetailNumber(getDetailDifferenceQuantity())}`"
        :stats="[
          { label: '商品条数', value: formatDetailNumber(getDetailItemCount()) },
          { label: '账面差异', value: formatDetailNumber(detailData.total_difference || 0) },
          { label: '盘盈盘亏明细', value: formatDetailNumber(getDetailDifferenceQuantity()) },
          { label: '状态', value: getStatusText(detailData.status || '') },
        ]"
        table-title="盘点明细"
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
            <ElTableColumn prop="location_code" label="库位" width="110" align="center">
              <template #default="{ row }">
                {{ row.location_code || '-' }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="账面数量" width="110" align="right">
              <template #default="{ row }">
                {{ formatDetailNumber(row.book_quantity || 0) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="实际数量" width="110" align="right">
              <template #default="{ row }">
                {{ formatDetailNumber(row.actual_quantity || 0) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="差异数量" width="110" align="right">
              <template #default="{ row }">
                <span :class="row.difference_quantity < 0 ? 'text-red-600' : row.difference_quantity > 0 ? 'text-green-600' : ''">
                  {{ formatDetailNumber(row.difference_quantity || 0) }}
                </span>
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
          确认盘点
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

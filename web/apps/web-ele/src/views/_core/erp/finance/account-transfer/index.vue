<script lang="ts" setup>
import type { AccountTransfer } from '#/api/core/finance';

import { ref, h } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import { ElButton, ElDialog, ElMessage } from 'element-plus';

import {
  getAccountTransferListApi,
  getAccountTransferDetailApi,
} from '#/api/core/finance';
import ErpDetailView from '#/components/erp-detail-view/index.vue';
import { useZqTable } from '#/components/zq-table';
import { getAllAccountApi } from '#/api/core/erp-base';
import { formatDetailAmount, formatDetailDate } from '#/utils/erp-detail';
import AccountTransferFormModal from './modules/account-transfer-form-modal.vue';

defineOptions({ name: 'AccountTransferList' });

const formModalRef = ref<InstanceType<typeof AccountTransferFormModal>>();
const detailVisible = ref(false);
const detailData = ref<AccountTransfer>();

const accountOptions = ref<Array<{ label: string; value: string }>>([]);

const searchFormSchema = [
  {
    component: 'Input',
    fieldName: 'number',
    label: '转账单号',
    componentProps: {
      placeholder: '请输入转账单号',
    },
  },
  {
    component: 'Select',
    fieldName: 'out_account_id',
    label: '转出账户',
    componentProps: {
      options: accountOptions.value,
      placeholder: '请选择账户',
    },
  },
  {
    component: 'Select',
    fieldName: 'in_account_id',
    label: '转入账户',
    componentProps: {
      options: accountOptions.value,
      placeholder: '请选择账户',
    },
  },
];

const [Table, tableApi] = useZqTable({
  gridOptions: {
    columns: [
    {
      key: 'number',
      label: '转账单号',
      width: 140,
    },
    {
      key: 'transfer_date',
      label: '转账日期',
      width: 120,
    },
    {
      key: 'out_account_name',
      label: '转出账户',
      width: 150,
    },
    {
      key: 'in_account_name',
      label: '转入账户',
      width: 150,
    },
    {
      key: 'transfer_amount',
      label: '转账金额',
      width: 120,
      align: 'right',
    },
    {
      key: 'service_charge',
      label: '手续费',
      width: 120,
      align: 'right',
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
      width: 150,
      fixed: true,
      align: 'center',
      cellRenderer: ({ row, rowData }: { row?: AccountTransfer; rowData?: AccountTransfer }) => {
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
          const res = await getAccountTransferListApi({
            page: params.page.currentPage,
            pageSize: params.page.pageSize,
            number: params.form?.number,
            out_account_id: params.form?.out_account_id,
            in_account_id: params.form?.in_account_id,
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

function handleCreate() {
  formModalRef.value?.open();
}

async function handleDetail(row: AccountTransfer) {
  try {
    const detail = await getAccountTransferDetailApi(row.id);
    detailData.value = detail;
    detailVisible.value = true;
  } catch {
    ElMessage.error('获取详情失败');
  }
}

async function loadOptions() {
  const accounts = await getAllAccountApi();
  accountOptions.value = accounts.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  tableApi.formApi?.updateSchema?.([
    {
      fieldName: 'out_account_id',
      componentProps: {
        options: accountOptions.value,
      },
    },
    {
      fieldName: 'in_account_id',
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
          新建账户转账
        </ElButton>
      </template>
    </Table>

    <AccountTransferFormModal ref="formModalRef" @success="tableApi?.reload()" />

    <ElDialog v-model="detailVisible" title="账户转账详情" width="1080px">
      <ErpDetailView
        v-if="detailData"
        eyebrow="资金调拨详情"
        :number="detailData.number || '-'"
        status-label="已登记"
        status-type="success"
        :meta-items="[
          { label: '转出账户', value: detailData.out_account_name || '-' },
          { label: '转入账户', value: detailData.in_account_name || '-' },
          { label: '转账日期', value: formatDetailDate(detailData.transfer_date) },
          { label: '创建时间', value: formatDetailDate(detailData.sys_create_datetime) },
        ]"
        :note="detailData.remark || ''"
        amount-label="转账金额"
        :amount-value="formatDetailAmount(detailData.transfer_amount || 0)"
        :amount-sub="`手续费 ${formatDetailAmount(detailData.service_charge || 0)}`"
        :stats="[
          { label: '转出账户', value: detailData.out_account_name || '-' },
          { label: '转入账户', value: detailData.in_account_name || '-' },
          { label: '到账金额', value: formatDetailAmount((detailData.transfer_amount || 0) - (detailData.service_charge || 0)) },
          { label: '手续费', value: formatDetailAmount(detailData.service_charge || 0) },
        ]"
      />
    </ElDialog>
  </Page>
</template>

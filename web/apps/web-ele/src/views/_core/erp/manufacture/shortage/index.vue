<script lang="ts" setup>
import type { WorkOrderShortage } from '#/api/core/erp-manufacture';

import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import { ElButton, ElMessage, ElTag } from 'element-plus';

import { getManufactureShortageListApi } from '#/api/core/erp-manufacture';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpManufactureShortage' });

const router = useRouter();

type FlatRow = {
  work_order_id: string;
  work_order_number: string;
  warehouse_name?: string;
  material_number?: string;
  material_name?: string;
  planned_qty: number;
  issued_qty: number;
  remain_need: number;
  available_qty: number;
  shortage_qty: number;
  suggest_purchase_qty: number;
};

let cached: WorkOrderShortage[] = [];

async function fetchList(params: any) {
  cached = (await getManufactureShortageListApi()) || [];
  const keyword = (params.form?.keyword || '').trim().toLowerCase();
  const flat: FlatRow[] = [];
  for (const wo of cached) {
    for (const line of wo.lines || []) {
      if (Number(line.shortage_qty) <= 0) continue;
      flat.push({
        work_order_id: wo.work_order_id,
        work_order_number: wo.work_order_number,
        warehouse_name: wo.warehouse_name,
        material_number: line.material_number,
        material_name: line.material_name,
        planned_qty: Number(line.planned_qty || 0),
        issued_qty: Number(line.issued_qty || 0),
        remain_need: Number(line.remain_need || 0),
        available_qty: Number(line.available_qty || 0),
        shortage_qty: Number(line.shortage_qty || 0),
        suggest_purchase_qty: Number(line.suggest_purchase_qty || 0),
      });
    }
  }
  const rows = keyword
    ? flat.filter((r) =>
        `${r.work_order_number} ${r.material_number || ''} ${r.material_name || ''}`
          .toLowerCase()
          .includes(keyword),
      )
    : flat;
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'work_order_number', title: '工单号', width: 130 },
      { key: 'warehouse_name', title: '仓库', width: 120 },
      {
        key: 'material',
        title: '物料',
        minWidth: 180,
        slots: { default: 'cell-material' },
      },
      { key: 'planned_qty', title: '计划', width: 90, align: 'right' },
      { key: 'issued_qty', title: '已领', width: 90, align: 'right' },
      { key: 'remain_need', title: '尚需', width: 90, align: 'right' },
      { key: 'available_qty', title: '可用', width: 90, align: 'right' },
      {
        key: 'shortage_qty',
        title: '缺口',
        width: 90,
        align: 'right',
        slots: { default: 'cell-shortage' },
      },
      {
        key: 'suggest_purchase_qty',
        title: '建议采购',
        width: 100,
        align: 'right',
      },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    proxyConfig: {
      autoLoad: true,
      ajax: { query: fetchList },
    },
    pagerConfig: { enabled: true, pageSize: 20 },
    toolbarConfig: {
      search: true,
      refresh: true,
      zoom: true,
      custom: true,
    },
  },
  formOptions: {
    schema: [
      {
        fieldName: 'keyword',
        label: '关键字',
        component: 'Input',
        componentProps: {
          placeholder: '工单号/料号/料名',
          clearable: true,
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

function goWorkOrder() {
  router.push('/manufacture/work-order');
}

function exportCsv() {
  const lines = [
    '工单号,仓库,物料编号,物料名称,计划,已领,尚需,可用,缺口,建议采购',
  ];
  for (const wo of cached) {
    for (const line of wo.lines || []) {
      if (Number(line.shortage_qty) <= 0) continue;
      lines.push(
        [
          wo.work_order_number,
          wo.warehouse_name || '',
          line.material_number || '',
          line.material_name || '',
          line.planned_qty,
          line.issued_qty,
          line.remain_need,
          line.available_qty,
          line.shortage_qty,
          line.suggest_purchase_qty,
        ].join(','),
      );
    }
  }
  if (lines.length <= 1) {
    ElMessage.warning('当前无欠料可导出');
    return;
  }
  const blob = new Blob([`\uFEFF${lines.join('\n')}`], {
    type: 'text/csv;charset=utf-8;',
  });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `manufacture-shortage-${Date.now()}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton @click="exportCsv">导出 CSV</ElButton>
        <ElButton type="primary" @click="goWorkOrder">生产工单</ElButton>
        <ElButton @click="gridApi.reload()">刷新</ElButton>
      </template>
      <template #cell-material="{ row }">
        {{ row.material_number }} {{ row.material_name }}
      </template>
      <template #cell-shortage="{ row }">
        <ElTag type="danger" size="small">{{ row.shortage_qty }}</ElTag>
      </template>
    </Grid>
  </Page>
</template>

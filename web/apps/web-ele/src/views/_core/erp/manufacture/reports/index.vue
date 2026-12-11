<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElDatePicker,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElOption,
  ElSelect,
  ElTabPane,
  ElTabs,
  ElTag,
} from 'element-plus';

import {
  getEfficiencyYieldReportApi,
  getWipCompleteReportApi,
} from '#/api/core/erp-mfg-ext';
import { getAllGoodsApi } from '#/api/core/goods';
import { getWorkCenterListApi } from '#/api/core/erp-routing';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpMfgReports' });

const activeTab = ref('wip');
const productOptions = ref<{ label: string; value: string }[]>([]);
const centerOptions = ref<{ label: string; value: string }[]>([]);
const filters = reactive({
  product_id: '',
  project_id: '',
  work_center_id: '',
  start_date: '',
  end_date: '',
  status: '',
});

async function fetchWip(_params?: any) {
  const list =
    (await getWipCompleteReportApi({
      product_id: filters.product_id || undefined,
      project_id: filters.project_id || undefined,
      work_center_id: filters.work_center_id || undefined,
      start_date: filters.start_date || undefined,
      end_date: filters.end_date || undefined,
      status: filters.status || undefined,
    })) || [];
  return { items: list, total: list.length };
}

async function fetchEff(_params?: any) {
  const list =
    (await getEfficiencyYieldReportApi({
      work_center_id: filters.work_center_id || undefined,
    })) || [];
  return { items: list, total: list.length };
}

const [WipGrid, wipGridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'work_order_number', title: '工单号', width: 130 },
      {
        key: 'product',
        title: '产品',
        minWidth: 160,
        slots: { default: 'cell-product' },
      },
      { key: 'project_name', title: '项目', minWidth: 120 },
      { key: 'warehouse_name', title: '仓库', width: 110 },
      {
        key: 'status_display',
        title: '状态',
        width: 90,
        slots: { default: 'cell-status' },
      },
      { key: 'plan_qty', title: '计划', width: 90, align: 'right' },
      { key: 'completed_qty', title: '完工', width: 90, align: 'right' },
      { key: 'remain_qty', title: '剩余', width: 90, align: 'right' },
      { key: 'plan_date', title: '计划日', width: 110 },
      { key: 'finish_date', title: '完工日', width: 110 },
      { key: 'material_cost', title: '料费', width: 100, align: 'right' },
      { key: 'labor_cost', title: '人工', width: 100, align: 'right' },
      { key: 'overhead_cost', title: '制费', width: 100, align: 'right' },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    proxyConfig: { autoLoad: true, ajax: { query: fetchWip } },
    pagerConfig: { enabled: true, pageSize: 20 },
    toolbarConfig: { search: false, refresh: true, zoom: true, custom: true },
  },
  showSearchForm: false,
});

const [EffGrid, effGridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'work_center_name', title: '工作中心', minWidth: 140 },
      { key: 'std_hours', title: '标准工时', width: 110, align: 'right' },
      { key: 'actual_hours', title: '实际工时', width: 110, align: 'right' },
      { key: 'efficiency', title: '效率', width: 100, align: 'right' },
      { key: 'good_qty', title: '合格', width: 100, align: 'right' },
      { key: 'scrap_qty', title: '不良', width: 100, align: 'right' },
      { key: 'yield_rate', title: '良率', width: 100, align: 'right' },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    proxyConfig: { autoLoad: true, ajax: { query: fetchEff } },
    pagerConfig: { enabled: true, pageSize: 20 },
    toolbarConfig: { search: false, refresh: true, zoom: true, custom: true },
  },
  showSearchForm: false,
});

function reload() {
  if (activeTab.value === 'wip') wipGridApi.reload();
  else effGridApi.reload();
}

function exportCsv() {
  const api = activeTab.value === 'wip' ? getWipCompleteReportApi : getEfficiencyYieldReportApi;
  const params =
    activeTab.value === 'wip'
      ? {
          product_id: filters.product_id || undefined,
          project_id: filters.project_id || undefined,
          work_center_id: filters.work_center_id || undefined,
          start_date: filters.start_date || undefined,
          end_date: filters.end_date || undefined,
          status: filters.status || undefined,
        }
      : { work_center_id: filters.work_center_id || undefined };
  api(params as any)
    .then((list: any) => {
      const rows = list || [];
      if (!rows.length) {
        ElMessage.warning('无数据可导出');
        return;
      }
      const keys = Object.keys(rows[0]);
      const lines = [keys.join(',')];
      for (const r of rows) {
        lines.push(keys.map((k) => JSON.stringify(r[k] ?? '')).join(','));
      }
      const blob = new Blob([`\uFEFF${lines.join('\n')}`], {
        type: 'text/csv;charset=utf-8;',
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `mfg-report-${activeTab.value}-${Date.now()}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    })
    .catch((e) => {
      console.error(e);
      ElMessage.error('导出失败');
    });
}

onMounted(async () => {
  const [goods, centers] = await Promise.all([
    getAllGoodsApi({ can_produce: true }).catch(() => []),
    getWorkCenterListApi({ page: 1, size: 200 }).catch(() => []),
  ]);
  productOptions.value = (goods || []).map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
  centerOptions.value = (centers || []).map((c: any) => ({
    label: `${c.number} ${c.name}`,
    value: c.id,
  }));
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex h-full min-h-0 flex-col gap-2 p-3">
      <ElForm inline class="flex flex-wrap items-end gap-1">
        <ElFormItem label="产品">
          <ElSelect
            v-model="filters.product_id"
            clearable
            filterable
            class="!w-56"
            placeholder="全部"
          >
            <ElOption
              v-for="p in productOptions"
              :key="p.value"
              :label="p.label"
              :value="p.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="项目ID">
          <ElInput
            v-model="filters.project_id"
            clearable
            class="!w-44"
            placeholder="核算项目ID"
          />
        </ElFormItem>
        <ElFormItem label="工作中心">
          <ElSelect
            v-model="filters.work_center_id"
            clearable
            filterable
            class="!w-48"
            placeholder="全部"
          >
            <ElOption
              v-for="c in centerOptions"
              :key="c.value"
              :label="c.label"
              :value="c.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="filters.status" clearable class="!w-36">
            <ElOption label="下达" value="released" />
            <ElOption label="在制" value="processing" />
            <ElOption label="完工" value="completed" />
            <ElOption label="关单" value="closed" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="计划日起">
          <ElDatePicker
            v-model="filters.start_date"
            value-format="YYYY-MM-DD"
            placeholder="开始"
          />
        </ElFormItem>
        <ElFormItem label="至">
          <ElDatePicker
            v-model="filters.end_date"
            value-format="YYYY-MM-DD"
            placeholder="结束"
          />
        </ElFormItem>
        <ElFormItem>
          <ElButton type="primary" @click="reload">查询</ElButton>
          <ElButton @click="exportCsv">导出 CSV</ElButton>
        </ElFormItem>
      </ElForm>

      <ElTabs v-model="activeTab" @tab-change="reload">
        <ElTabPane label="在制/完工" name="wip" />
        <ElTabPane label="效率/良率" name="eff" />
      </ElTabs>

      <div class="min-h-0 flex-1">
        <WipGrid v-show="activeTab === 'wip'">
          <template #cell-product="{ row }">
            {{ row.product_number }} {{ row.product_name }}
          </template>
          <template #cell-status="{ row }">
            <ElTag size="small">{{ row.status_display || row.status }}</ElTag>
          </template>
        </WipGrid>
        <EffGrid v-show="activeTab === 'eff'" />
      </div>
    </div>
  </Page>
</template>

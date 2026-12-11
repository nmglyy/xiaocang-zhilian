<script lang="ts" setup>
import type { MpsPlan, MrpRun, MrpSuggestion } from '#/api/core/erp-mrp';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElDialog,
  ElMessage,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  getMpsListApi,
  getMrpRunDetailApi,
  getMrpRunListApi,
  handleMrpExceptionsApi,
  releaseMrpSuggestionsApi,
  runMrpApi,
} from '#/api/core/erp-mrp';
import { getAllWarehouseApi } from '#/api/core/erp-base';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpMrp' });

const running = ref(false);
const current = ref<MrpRun | null>(null);
const detailVisible = ref(false);
const mpsList = ref<MpsPlan[]>([]);
const warehouses = ref<{ label: string; value: string }[]>([]);
const selectedSugIds = ref<string[]>([]);
const form = reactive({
  mps_plan_id: '',
  warehouse_id: '',
  is_simulate: false,
});

async function fetchList(params: any) {
  const list = ((await getMrpRunListApi()) || []).filter(
    (r) => r.run_type !== 'lrp',
  );
  const number = (params.form?.number || '').trim().toLowerCase();
  const rows = number
    ? list.filter((r) => String(r.number || '').toLowerCase().includes(number))
    : list;
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '运行号', width: 120 },
      { key: 'run_date', title: '日期', width: 110 },
      {
        key: 'run_type',
        title: '类型',
        width: 100,
        align: 'center',
        slots: { default: 'cell-run_type' },
      },
      { key: 'demand_count', title: '需求', width: 80, align: 'right' },
      { key: 'suggestion_count', title: '建议', width: 80, align: 'right' },
      { key: 'exception_count', title: '例外', width: 80, align: 'right' },
      {
        key: 'actions',
        title: '操作',
        width: 100,
        fixed: true,
        align: 'center',
        slots: { default: 'cell-actions' },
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
        fieldName: 'number',
        label: '运行号',
        component: 'Input',
        componentProps: { placeholder: '运行号', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

async function openRun(id: string) {
  current.value = await getMrpRunDetailApi(id);
  selectedSugIds.value = [];
  detailVisible.value = true;
}

async function doRun() {
  running.value = true;
  try {
    current.value = await runMrpApi({
      run_type: 'mrp',
      mps_plan_id: form.mps_plan_id || undefined,
      is_simulate: form.is_simulate,
      sync_so: true,
    });
    ElMessage.success(
      form.is_simulate
        ? `模拟完成：建议 ${current.value.suggestion_count}`
        : `运算完成：建议 ${current.value.suggestion_count}`,
    );
    gridApi.reload();
    selectedSugIds.value = [];
    detailVisible.value = true;
  } catch (error: any) {
    ElMessage.error(error?.message || '运算失败');
  } finally {
    running.value = false;
  }
}

async function doRelease() {
  if (!selectedSugIds.value.length) {
    ElMessage.warning('请勾选待发放建议');
    return;
  }
  try {
    const res: any = await releaseMrpSuggestionsApi({
      suggestion_ids: selectedSugIds.value,
      warehouse_id: form.warehouse_id || undefined,
    });
    ElMessage.success(
      `工单 ${res.released_work_orders?.length || 0} / 采购 ${res.released_purchase_orders?.length || 0} / 委外 ${res.released_subcontracts?.length || 0}`,
    );
    if (current.value) await openRun(current.value.id);
  } catch (error: any) {
    ElMessage.error(error?.message || '发放失败');
  }
}

async function markExceptionsDone() {
  const ids = (current.value?.exceptions || [])
    .filter((e) => e.status === 'open')
    .map((e) => e.id);
  if (!ids.length) return;
  await handleMrpExceptionsApi({ exception_ids: ids, status: 'done' });
  ElMessage.success('例外已处理');
  if (current.value) await openRun(current.value.id);
}

function onSugSelect(rows: MrpSuggestion[]) {
  selectedSugIds.value = rows
    .filter((r) => r.status === 'open')
    .map((r) => r.id);
}

onMounted(async () => {
  const [mps, wh] = await Promise.all([
    getMpsListApi().catch(() => []),
    getAllWarehouseApi().catch(() => []),
  ]);
  mpsList.value = mps || [];
  warehouses.value = (wh || []).map((w: any) => ({
    label: w.name,
    value: w.id,
  }));
  if (warehouses.value[0]) form.warehouse_id = warehouses.value[0].value;
});
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElSelect
          v-model="form.mps_plan_id"
          clearable
          placeholder="关联MPS"
          class="w-48"
        >
          <ElOption
            v-for="m in mpsList"
            :key="m.id"
            :label="`${m.number} ${m.name}`"
            :value="m.id"
          />
        </ElSelect>
        <ElSelect
          v-model="form.warehouse_id"
          placeholder="发放仓库"
          class="w-40"
        >
          <ElOption
            v-for="w in warehouses"
            :key="w.value"
            :label="w.label"
            :value="w.value"
          />
        </ElSelect>
        <span class="text-sm">模拟</span>
        <ElSwitch v-model="form.is_simulate" />
        <ElButton type="primary" :loading="running" @click="doRun"
          >运行 MRP</ElButton
        >
      </template>
      <template #cell-run_type="{ row }">
        <ElTag :type="row.is_simulate ? 'info' : 'success'" size="small">
          {{ row.run_type_display || row.run_type }}
        </ElTag>
      </template>
      <template #cell-actions="{ row }">
        <ElButton link type="primary" @click="openRun(row.id)">详情</ElButton>
      </template>
    </Grid>

    <ElDialog
      v-model="detailVisible"
      :title="
        current
          ? `当前：${current.number} — 建议 ${current.suggestion_count} / 例外 ${current.exception_count}`
          : 'MRP 详情'
      "
      width="960px"
      destroy-on-close
    >
      <div class="mb-2 flex flex-wrap items-center gap-2">
        <ElButton :disabled="!selectedSugIds.length" @click="doRelease"
          >发放勾选</ElButton
        >
        <ElButton size="small" @click="markExceptionsDone"
          >全部标为已处理</ElButton
        >
      </div>
      <ElTable
        :data="current?.suggestions || []"
        border
        stripe
        empty-text="无建议"
        max-height="320"
        @selection-change="onSugSelect"
      >
        <ElTableColumn
          type="selection"
          width="48"
          :selectable="(row) => row.status === 'open'"
        />
        <ElTableColumn prop="level" label="阶" width="50" />
        <ElTableColumn label="类型" width="100">
          <template #default="{ row }">{{
            row.suggest_type_display || row.suggest_type
          }}</template>
        </ElTableColumn>
        <ElTableColumn label="物料" min-width="150">
          <template #default="{ row }"
            >{{ row.product_number }} {{ row.product_name }}</template
          >
        </ElTableColumn>
        <ElTableColumn
          prop="gross_qty"
          label="毛需求"
          width="90"
          align="right"
        />
        <ElTableColumn
          prop="on_hand_qty"
          label="现有"
          width="80"
          align="right"
        />
        <ElTableColumn
          prop="supply_qty"
          label="在途"
          width="80"
          align="right"
        />
        <ElTableColumn prop="net_qty" label="净需求" width="90" align="right" />
        <ElTableColumn prop="due_date" label="需求日" width="110" />
        <ElTableColumn label="状态" width="100">
          <template #default="{ row }">
            <ElTag size="small">{{ row.status_display || row.status }}</ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn
          prop="released_doc_number"
          label="发放单号"
          width="120"
        />
      </ElTable>

      <div class="mb-2 mt-4 text-sm font-medium">例外消息</div>
      <ElTable
        :data="current?.exceptions || []"
        border
        stripe
        empty-text="无例外"
        max-height="220"
      >
        <ElTableColumn prop="severity" label="级别" width="80" />
        <ElTableColumn prop="action_display" label="动作" width="90" />
        <ElTableColumn prop="product_number" label="物料" width="110" />
        <ElTableColumn prop="message" label="消息" min-width="220" />
        <ElTableColumn prop="status" label="状态" width="90" />
      </ElTable>
    </ElDialog>
  </Page>
</template>

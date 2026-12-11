<script lang="ts" setup>
import type { BarcodeRule, WorkOrderBarcode } from '#/api/core/erp-barcode';
import type { WorkOrder } from '#/api/core/erp-manufacture';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElButton,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  generateWorkOrderBarcodesApi,
  getBarcodeRuleListApi,
  getWorkOrderBarcodesApi,
  printBarcodesApi,
} from '#/api/core/erp-barcode';
import { getWorkOrderListApi } from '#/api/core/erp-manufacture';

defineOptions({ name: 'ErpBarcodePrint' });

const loading = ref(false);
const workOrders = ref<WorkOrder[]>([]);
const selectedWoId = ref('');
const barcodes = ref<WorkOrderBarcode[]>([]);
const rules = ref<BarcodeRule[]>([]);
const selectedIds = ref<string[]>([]);

async function loadWo() {
  const rows = await getWorkOrderListApi({ page: 1, size: 200 });
  workOrders.value = (rows || []).filter(
    (w) => w.status !== 'draft' && w.status !== 'cancelled',
  );
}

async function loadRules() {
  rules.value = (await getBarcodeRuleListApi()) || [];
}

async function loadBarcodes() {
  if (!selectedWoId.value) {
    barcodes.value = [];
    return;
  }
  loading.value = true;
  try {
    barcodes.value = (await getWorkOrderBarcodesApi(selectedWoId.value)) || [];
  } finally {
    loading.value = false;
  }
}

async function onSelectWo(id: string) {
  selectedWoId.value = id;
  selectedIds.value = [];
  await loadBarcodes();
}

async function doGenerate(force = false) {
  if (!selectedWoId.value) {
    ElMessage.warning('请选择工单');
    return;
  }
  loading.value = true;
  try {
    barcodes.value =
      (await generateWorkOrderBarcodesApi(selectedWoId.value, force)) || [];
    ElMessage.success(force ? '已重新生成' : '已生成条码');
  } catch (error: any) {
    ElMessage.error(error?.message || '生成失败');
  } finally {
    loading.value = false;
  }
}

async function doPrint() {
  const ids = selectedIds.value.length
    ? selectedIds.value
    : barcodes.value.map((b) => b.id);
  if (!ids.length) {
    ElMessage.warning('无可打印条码');
    return;
  }
  try {
    await printBarcodesApi(ids);
    // 简易打印：打开新窗口输出码值（可对接真实标签打印机）
    const rows = barcodes.value.filter((b) => ids.includes(b.id));
    const html = rows
      .map(
        (b) =>
          `<div style="page-break-after:always;padding:24px;font-family:monospace">
            <div style="font-size:14px;margin-bottom:8px">${b.object_type_display || b.object_type}</div>
            <div style="font-size:22px;font-weight:700">${b.code}</div>
            <div style="margin-top:8px;font-size:12px">${b.work_order_number || ''} ${b.op_name || ''}</div>
            <svg id="c-${b.id}"></svg>
          </div>`,
      )
      .join('');
    const w = window.open('', '_blank');
    if (w) {
      w.document.write(
        `<html><head><title>条码打印</title></head><body>${html}</body></html>`,
      );
      w.document.close();
      w.focus();
      w.print();
    }
    ElMessage.success(`已记录打印 ${ids.length} 条`);
    await loadBarcodes();
  } catch (error: any) {
    ElMessage.error(error?.message || '打印失败');
  }
}

function onSelectionChange(rows: WorkOrderBarcode[]) {
  selectedIds.value = rows.map((r) => r.id);
}

onMounted(async () => {
  await Promise.all([loadWo(), loadRules()]);
  if (workOrders.value[0]) {
    await onSelectWo(workOrders.value[0].id);
  }
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <ElSelect
          v-model="selectedWoId"
          filterable
          clearable
          class="w-80"
          placeholder="选择工单"
          @change="onSelectWo"
        >
          <ElOption
            v-for="wo in workOrders"
            :key="wo.id"
            :label="`${wo.number} / ${wo.product_name || ''}`"
            :value="wo.id"
          />
        </ElSelect>
        <ElButton :icon="Refresh" @click="loadBarcodes">刷新</ElButton>
        <ElButton @click="doGenerate(false)">生成</ElButton>
        <ElButton @click="doGenerate(true)">重新生成</ElButton>
        <ElButton type="primary" @click="doPrint">打印</ElButton>
      </div>

      <div class="text-muted-foreground text-xs">
        规则：
        <span v-for="r in rules" :key="r.id" class="mr-3">
          {{ r.object_type_display }} → {{ r.pattern }}
          <ElTag v-if="r.is_default" size="small" type="success" class="ml-1"
            >默认</ElTag
          >
        </span>
      </div>

      <ElTable
        v-loading="loading"
        :data="barcodes"
        border
        stripe
        empty-text="请选择工单并生成条码"
        @selection-change="onSelectionChange"
      >
        <ElTableColumn type="selection" width="48" />
        <ElTableColumn prop="code" label="码值" min-width="180" />
        <ElTableColumn label="类型" width="100">
          <template #default="{ row }">{{
            row.object_type_display || row.object_type
          }}</template>
        </ElTableColumn>
        <ElTableColumn label="工序" min-width="140">
          <template #default="{ row }">
            <span v-if="row.op_seq">{{ row.op_seq }} {{ row.op_name }}</span>
            <span v-else>—</span>
          </template>
        </ElTableColumn>
        <ElTableColumn
          prop="print_count"
          label="打印次数"
          width="100"
          align="right"
        />
        <ElTableColumn
          prop="last_printed_at"
          label="最近打印"
          min-width="160"
        />
      </ElTable>
    </div>
  </Page>
</template>

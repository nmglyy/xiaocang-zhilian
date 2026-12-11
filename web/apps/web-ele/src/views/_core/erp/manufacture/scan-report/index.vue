<script lang="ts" setup>
import type { ScanReportOp, ScanReportPreview } from '#/api/core/erp-barcode';

import { nextTick, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElButton,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  confirmScanReportApi,
  getScanReportPreviewApi,
  resolveBarcodeApi,
} from '#/api/core/erp-barcode';

defineOptions({ name: 'ErpScanReport' });

const scanCode = ref('');
const scanInputRef = ref<InstanceType<typeof ElInput>>();
const loading = ref(false);
const submitting = ref(false);
const preview = ref<ScanReportPreview | null>(null);
const draftOps = ref<
  (ScanReportOp & {
    good_qty: number;
    scrap_qty: number;
    labor_hours: number;
  })[]
>([]);
const lastHint = ref('');
const state = reactive({ workOrderId: '', focusOpId: '' });

async function focusScan() {
  await nextTick();
  scanInputRef.value?.focus?.();
}

async function onScan() {
  const code = scanCode.value.trim();
  if (!code) return;
  loading.value = true;
  try {
    const resolved = await resolveBarcodeApi(code);
    if (resolved.kind !== 'work_order' && resolved.kind !== 'work_order_op') {
      ElMessage.warning('请扫描工单或工序条码');
      scanCode.value = '';
      return;
    }
    state.workOrderId = resolved.work_order_id;
    state.focusOpId = resolved.op_id || '';
    preview.value = await getScanReportPreviewApi(
      resolved.work_order_id,
      resolved.op_id || undefined,
    );
    draftOps.value = (preview.value.ops || []).map((op) => ({
      ...op,
      good_qty: Number(op.suggest_good_qty || 0),
      scrap_qty: 0,
      labor_hours: 0,
    }));
    lastHint.value = `已载入工单 ${preview.value.work_order_number}`;
    if (resolved.op_seq) {
      lastHint.value += ` / 工序 ${resolved.op_seq} ${resolved.op_name || ''}`;
    }
    scanCode.value = '';
  } catch (error: any) {
    ElMessage.error(error?.message || '扫码失败');
    scanCode.value = '';
  } finally {
    loading.value = false;
  }
}

async function submitOne(row: (typeof draftOps.value)[0]) {
  if (!state.workOrderId) return;
  if (!row.can_report) {
    ElMessage.warning('当前工序不可报工');
    return;
  }
  if (
    Number(row.good_qty) <= 0 &&
    Number(row.scrap_qty) <= 0 &&
    Number(row.labor_hours) <= 0
  ) {
    ElMessage.warning('请填写合格、不良或工时');
    return;
  }
  submitting.value = true;
  try {
    await confirmScanReportApi(state.workOrderId, {
      op_id: row.op_id,
      good_qty: Number(row.good_qty || 0),
      scrap_qty: Number(row.scrap_qty || 0),
      labor_hours: Number(row.labor_hours || 0),
      remark: '扫码报工',
    });
    ElMessage.success(`工序 ${row.op_seq} 报工成功`);
    preview.value = await getScanReportPreviewApi(
      state.workOrderId,
      state.focusOpId || undefined,
    );
    draftOps.value = (preview.value.ops || []).map((op) => ({
      ...op,
      good_qty: Number(op.suggest_good_qty || 0),
      scrap_qty: 0,
      labor_hours: 0,
    }));
  } catch (error: any) {
    ElMessage.error(error?.message || '报工失败');
  } finally {
    submitting.value = false;
  }
}

function resetAll() {
  scanCode.value = '';
  preview.value = null;
  draftOps.value = [];
  state.workOrderId = '';
  state.focusOpId = '';
  lastHint.value = '';
  focusScan();
}

onMounted(focusScan);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <ElButton :icon="Refresh" @click="resetAll">清空</ElButton>
      </div>

      <div>
        <div class="mb-1 text-sm font-medium">扫工单 / 工序条码</div>
        <ElInput
          ref="scanInputRef"
          v-model="scanCode"
          size="large"
          clearable
          placeholder="扫描后回车"
          @keyup.enter="onScan"
        />
      </div>

      <div v-if="lastHint" class="text-muted-foreground text-sm">
        {{ lastHint }}
      </div>

      <div v-if="preview" class="flex flex-wrap items-center gap-3 text-sm">
        <span>工单 {{ preview.work_order_number }}</span>
        <ElTag size="small">{{
          preview.status_display || preview.status
        }}</ElTag>
        <span>{{ preview.product_number }} {{ preview.product_name }}</span>
        <span>计划量 {{ preview.plan_qty }}</span>
      </div>

      <ElTable
        v-loading="loading"
        :data="draftOps"
        border
        stripe
        empty-text="请先扫描条码"
      >
        <ElTableColumn label="工序" width="160">
          <template #default="{ row }">
            {{ row.op_seq }} {{ row.op_name }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="work_center_name" label="工作中心" width="120" />
        <ElTableColumn prop="op_status" label="状态" width="90" />
        <ElTableColumn
          prop="remain_qty"
          label="可报"
          width="90"
          align="right"
        />
        <ElTableColumn label="合格" width="130">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.good_qty"
              :min="0"
              :precision="4"
              controls-position="right"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="不良" width="130">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.scrap_qty"
              :min="0"
              :precision="4"
              controls-position="right"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="工时" width="130">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.labor_hours"
              :min="0"
              :precision="2"
              controls-position="right"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="110" fixed="right">
          <template #default="{ row }">
            <ElButton
              type="primary"
              size="small"
              :loading="submitting"
              :disabled="!row.can_report || !preview?.can_report"
              @click="submitOne(row)"
            >
              报工
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </div>
  </Page>
</template>

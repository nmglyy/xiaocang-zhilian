<script lang="ts" setup>
import type { ScanIssueLine, ScanIssuePreview } from '#/api/core/erp-barcode';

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
  confirmScanIssueApi,
  getScanIssuePreviewApi,
  matchScanMaterialApi,
  resolveBarcodeApi,
} from '#/api/core/erp-barcode';

defineOptions({ name: 'ErpScanIssue' });

const scanCode = ref('');
const materialCode = ref('');
const scanInputRef = ref<InstanceType<typeof ElInput>>();
const materialInputRef = ref<InstanceType<typeof ElInput>>();
const loading = ref(false);
const submitting = ref(false);
const preview = ref<ScanIssuePreview | null>(null);
const draftLines = ref<(ScanIssueLine & { quantity: number })[]>([]);
const lastHint = ref('');

const state = reactive({
  workOrderId: '',
});

async function focusScan() {
  await nextTick();
  scanInputRef.value?.focus?.();
}

async function focusMaterial() {
  await nextTick();
  materialInputRef.value?.focus?.();
}

async function onScanWorkOrder() {
  const code = scanCode.value.trim();
  if (!code) return;
  loading.value = true;
  try {
    const resolved = await resolveBarcodeApi(code);
    if (resolved.kind === 'goods') {
      ElMessage.warning('请先扫描工单条码');
      scanCode.value = '';
      return;
    }
    if (resolved.kind !== 'work_order' && resolved.kind !== 'work_order_op') {
      ElMessage.error('无法识别为工单条码');
      return;
    }
    state.workOrderId = resolved.work_order_id;
    preview.value = await getScanIssuePreviewApi(resolved.work_order_id);
    draftLines.value = (preview.value.lines || []).map((l) => ({
      ...l,
      quantity: 0,
    }));
    lastHint.value = `已载入工单 ${preview.value.work_order_number}`;
    if (resolved.kind === 'work_order_op') {
      lastHint.value += ` / 工序 ${resolved.op_seq} ${resolved.op_name || ''}`;
    }
    scanCode.value = '';
    await focusMaterial();
  } catch (error: any) {
    ElMessage.error(error?.message || '扫码失败');
    scanCode.value = '';
  } finally {
    loading.value = false;
  }
}

async function onScanMaterial() {
  const code = materialCode.value.trim();
  if (!code) return;
  if (!state.workOrderId) {
    ElMessage.warning('请先扫描工单条码');
    materialCode.value = '';
    return;
  }
  try {
    // 也允许直接扫工单码切换
    try {
      const maybeWo = await resolveBarcodeApi(code);
      if (maybeWo.kind === 'work_order' || maybeWo.kind === 'work_order_op') {
        scanCode.value = code;
        materialCode.value = '';
        await onScanWorkOrder();
        return;
      }
    } catch {
      // not a wo barcode
    }
    const line = await matchScanMaterialApi(state.workOrderId, code);
    const target = draftLines.value.find(
      (l) => l.material_id === line.material_id,
    );
    if (!target) {
      ElMessage.error('用料行不存在');
      return;
    }
    if (Number(target.remain_qty) <= 0) {
      ElMessage.warning(`${target.material_name} 已无可领数量`);
    } else if (Number(target.quantity) <= 0) {
      target.quantity = Number(target.remain_qty);
    }
    lastHint.value = `已匹配 ${target.material_number} ${target.material_name}，应领 ${target.remain_qty}`;
    materialCode.value = '';
    await focusMaterial();
  } catch (error: any) {
    ElMessage.error(error?.message || '物料匹配失败');
    materialCode.value = '';
  }
}

function fillAllRemain() {
  for (const line of draftLines.value) {
    line.quantity = Number(line.remain_qty || 0);
  }
}

async function submitIssue() {
  if (!state.workOrderId) {
    ElMessage.warning('请先扫描工单');
    return;
  }
  const lines = draftLines.value
    .filter((l) => Number(l.quantity) > 0)
    .map((l) => ({ material_id: l.material_id, quantity: Number(l.quantity) }));
  if (!lines.length) {
    ElMessage.warning('请扫描物料或填写领料数量');
    return;
  }
  submitting.value = true;
  try {
    await confirmScanIssueApi(state.workOrderId, {
      lines,
      remark: '扫码领料',
    });
    ElMessage.success('领料完成');
    preview.value = await getScanIssuePreviewApi(state.workOrderId);
    draftLines.value = (preview.value.lines || []).map((l) => ({
      ...l,
      quantity: 0,
    }));
    await focusMaterial();
  } catch (error: any) {
    ElMessage.error(error?.message || '领料失败');
  } finally {
    submitting.value = false;
  }
}

function resetAll() {
  scanCode.value = '';
  materialCode.value = '';
  preview.value = null;
  draftLines.value = [];
  state.workOrderId = '';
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

      <div class="grid gap-3 md:grid-cols-2">
        <div>
          <div class="mb-1 text-sm font-medium">① 扫工单条码</div>
          <ElInput
            ref="scanInputRef"
            v-model="scanCode"
            size="large"
            clearable
            placeholder="扫描 / 输入工单码后回车"
            @keyup.enter="onScanWorkOrder"
          />
        </div>
        <div>
          <div class="mb-1 text-sm font-medium">② 扫物料条码</div>
          <ElInput
            ref="materialInputRef"
            v-model="materialCode"
            size="large"
            clearable
            :disabled="!state.workOrderId"
            placeholder="扫描物料条码后回车（自动填应领量）"
            @keyup.enter="onScanMaterial"
          />
        </div>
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
        <ElButton size="small" @click="fillAllRemain">全部按应领填充</ElButton>
        <ElButton
          type="primary"
          size="small"
          :loading="submitting"
          :disabled="!preview.can_issue"
          @click="submitIssue"
        >
          确认领料
        </ElButton>
      </div>

      <ElTable
        v-loading="loading"
        :data="draftLines"
        border
        stripe
        empty-text="请先扫描工单条码"
      >
        <ElTableColumn label="物料" min-width="180">
          <template #default="{ row }">
            {{ row.material_number }} {{ row.material_name }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="material_barcode" label="条码" width="140" />
        <ElTableColumn
          prop="planned_qty"
          label="计划"
          width="90"
          align="right"
        />
        <ElTableColumn
          prop="issued_qty"
          label="已领"
          width="90"
          align="right"
        />
        <ElTableColumn
          prop="remain_qty"
          label="应领"
          width="90"
          align="right"
        />
        <ElTableColumn label="本次" width="150">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.quantity"
              :min="0"
              :max="Number(row.remain_qty)"
              :precision="4"
              controls-position="right"
            />
          </template>
        </ElTableColumn>
      </ElTable>
    </div>
  </Page>
</template>

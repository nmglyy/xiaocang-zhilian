<script lang="ts" setup>
import { computed, nextTick, onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElRadioButton,
  ElRadioGroup,
  ElTag,
} from 'element-plus';

import {
  confirmScanIssueApi,
  confirmScanReportApi,
  getScanIssuePreviewApi,
  getScanReportPreviewApi,
  matchScanMaterialApi,
  resolveBarcodeApi,
} from '#/api/core/erp-barcode';

defineOptions({ name: 'ErpManufactureMobile' });

const mode = ref<'lookup' | 'issue' | 'report'>('lookup');
const scanCode = ref('');
const scanInputRef = ref<InstanceType<typeof ElInput>>();
const info = ref<Record<string, any> | null>(null);
const woId = ref('');
const issueLines = ref<any[]>([]);
const reportOps = ref<any[]>([]);
const busy = ref(false);

const title = computed(() => {
  if (mode.value === 'issue') return '移动领料';
  if (mode.value === 'report') return '移动报工';
  return '查工单';
});

async function focusScan() {
  await nextTick();
  scanInputRef.value?.focus?.();
}

async function onScan() {
  const code = scanCode.value.trim();
  if (!code) return;
  busy.value = true;
  try {
    if (mode.value === 'issue' && woId.value) {
      try {
        const maybe = await resolveBarcodeApi(code);
        if (maybe.kind === 'work_order' || maybe.kind === 'work_order_op') {
          await loadWorkOrder(maybe);
          return;
        }
      } catch {
        // fall through to material match
      }
      const line = await matchScanMaterialApi(woId.value, code);
      const target = issueLines.value.find(
        (l) => l.material_id === line.material_id,
      );
      if (target) {
        target.quantity = Number(target.remain_qty || 0);
        ElMessage.success(`已填 ${target.material_name}`);
      }
      scanCode.value = '';
      return;
    }

    const resolved = await resolveBarcodeApi(code);
    await loadWorkOrder(resolved);
  } catch (error: any) {
    ElMessage.error(error?.message || '扫码失败');
  } finally {
    busy.value = false;
    scanCode.value = '';
    await focusScan();
  }
}

async function loadWorkOrder(resolved: Record<string, any>) {
  if (resolved.kind !== 'work_order' && resolved.kind !== 'work_order_op') {
    ElMessage.warning('请扫工单/工序码');
    return;
  }
  woId.value = resolved.work_order_id;
  info.value = resolved;
  if (mode.value === 'issue') {
    const preview = await getScanIssuePreviewApi(woId.value);
    issueLines.value = (preview.lines || []).map((l) => ({
      ...l,
      quantity: 0,
    }));
  } else if (mode.value === 'report') {
    const preview = await getScanReportPreviewApi(woId.value, resolved.op_id);
    reportOps.value = (preview.ops || []).map((op) => ({
      ...op,
      good_qty: Number(op.suggest_good_qty || 0),
      scrap_qty: 0,
      labor_hours: 0,
    }));
  }
}

async function submitIssue() {
  if (!woId.value) return;
  const lines = issueLines.value
    .filter((l) => Number(l.quantity) > 0)
    .map((l) => ({ material_id: l.material_id, quantity: Number(l.quantity) }));
  if (!lines.length) {
    ElMessage.warning('请先扫物料填数量');
    return;
  }
  busy.value = true;
  try {
    await confirmScanIssueApi(woId.value, { lines, remark: '移动端领料' });
    ElMessage.success('领料成功');
    const preview = await getScanIssuePreviewApi(woId.value);
    issueLines.value = (preview.lines || []).map((l) => ({
      ...l,
      quantity: 0,
    }));
  } catch (error: any) {
    ElMessage.error(error?.message || '领料失败');
  } finally {
    busy.value = false;
  }
}

async function submitReport(op: any) {
  if (!woId.value) return;
  busy.value = true;
  try {
    await confirmScanReportApi(woId.value, {
      op_id: op.op_id,
      good_qty: Number(op.good_qty || 0),
      scrap_qty: Number(op.scrap_qty || 0),
      labor_hours: Number(op.labor_hours || 0),
      remark: '移动端报工',
    });
    ElMessage.success('报工成功');
    const preview = await getScanReportPreviewApi(woId.value);
    reportOps.value = (preview.ops || []).map((row) => ({
      ...row,
      good_qty: Number(row.suggest_good_qty || 0),
      scrap_qty: 0,
      labor_hours: 0,
    }));
  } catch (error: any) {
    ElMessage.error(error?.message || '报工失败');
  } finally {
    busy.value = false;
  }
}

onMounted(focusScan);
</script>

<template>
  <Page auto-content-height>
    <div class="mx-auto flex max-w-lg flex-col gap-3 p-3">
      <div>
        <h1 class="text-lg font-semibold">{{ title }}</h1>
        <p class="text-muted-foreground mt-1 text-xs">
          窄屏适配：查工单 / 扫码领料 / 扫码报工
        </p>
      </div>

      <ElRadioGroup
        v-model="mode"
        size="large"
        class="w-full"
        @change="focusScan"
      >
        <ElRadioButton value="lookup">查工单</ElRadioButton>
        <ElRadioButton value="issue">领料</ElRadioButton>
        <ElRadioButton value="report">报工</ElRadioButton>
      </ElRadioGroup>

      <ElInput
        ref="scanInputRef"
        v-model="scanCode"
        size="large"
        clearable
        :placeholder="mode === 'issue' && woId ? '扫物料条码' : '扫工单/工序码'"
        @keyup.enter="onScan"
      />

      <div v-if="info" class="border-border rounded border p-3 text-sm">
        <div class="flex flex-wrap items-center gap-2">
          <span class="font-medium">{{ info.work_order_number }}</span>
          <ElTag size="small">{{ info.work_order_status }}</ElTag>
        </div>
        <div class="text-muted-foreground mt-1">
          {{ info.product_number }} {{ info.product_name }}
        </div>
        <div v-if="info.op_seq" class="mt-1">
          工序 {{ info.op_seq }} {{ info.op_name }}
        </div>
      </div>

      <template v-if="mode === 'issue'">
        <div
          v-for="line in issueLines"
          :key="line.material_id"
          class="border-border rounded border p-3"
        >
          <div class="text-sm font-medium">
            {{ line.material_number }} {{ line.material_name }}
          </div>
          <div class="text-muted-foreground mt-1 text-xs">
            应领 {{ line.remain_qty }} / 已领 {{ line.issued_qty }}
          </div>
          <ElInputNumber
            v-model="line.quantity"
            class="mt-2 w-full"
            :min="0"
            :max="Number(line.remain_qty)"
            :precision="4"
          />
        </div>
        <ElButton
          type="primary"
          size="large"
          :loading="busy"
          class="w-full"
          @click="submitIssue"
        >
          确认领料
        </ElButton>
      </template>

      <template v-else-if="mode === 'report'">
        <div
          v-for="op in reportOps"
          :key="op.op_id"
          class="border-border rounded border p-3"
        >
          <div class="text-sm font-medium">
            {{ op.op_seq }} {{ op.op_name }}
          </div>
          <div class="text-muted-foreground mt-1 text-xs">
            可报 {{ op.remain_qty }}
          </div>
          <div class="mt-2 grid grid-cols-3 gap-2">
            <div>
              <div class="mb-1 text-xs">合格</div>
              <ElInputNumber
                v-model="op.good_qty"
                :min="0"
                :precision="4"
                class="w-full"
              />
            </div>
            <div>
              <div class="mb-1 text-xs">不良</div>
              <ElInputNumber
                v-model="op.scrap_qty"
                :min="0"
                :precision="4"
                class="w-full"
              />
            </div>
            <div>
              <div class="mb-1 text-xs">工时</div>
              <ElInputNumber
                v-model="op.labor_hours"
                :min="0"
                :precision="2"
                class="w-full"
              />
            </div>
          </div>
          <ElButton
            class="mt-2 w-full"
            type="primary"
            size="large"
            :disabled="!op.can_report"
            :loading="busy"
            @click="submitReport(op)"
          >
            报工
          </ElButton>
        </div>
      </template>
    </div>
  </Page>
</template>

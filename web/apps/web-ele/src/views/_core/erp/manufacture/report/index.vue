<script lang="ts" setup>
import type {
  OpTransfer,
  ShopReport,
  WorkOrder,
  WorkOrderOp,
} from '#/api/core/erp-manufacture';

import { computed, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElButton,
  ElDatePicker,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  getWorkOrderDetailApi,
  getWorkOrderListApi,
  getWorkOrderReportsApi,
  getWorkOrderTransfersApi,
  reportWorkOrderOpApi,
  skipWorkOrderOpApi,
  transferWorkOrderOpApi,
  voidWorkOrderReportApi,
  voidWorkOrderTransferApi,
} from '#/api/core/erp-manufacture';

defineOptions({ name: 'ErpShopReport' });

const loading = ref(false);
const workOrders = ref<WorkOrder[]>([]);
const selectedWoId = ref('');
const detail = ref<WorkOrder | null>(null);
const reports = ref<ShopReport[]>([]);
const transfers = ref<OpTransfer[]>([]);

const reportVisible = ref(false);
const transferVisible = ref(false);
const submitting = ref(false);

const reportForm = reactive({
  op_id: '',
  good_qty: 0,
  scrap_qty: 0,
  labor_hours: 0,
  operator_name: '',
  report_date: new Date() as Date | null,
  remark: '',
});

const transferForm = reactive({
  from_op_id: '',
  to_op_id: '',
  quantity: 0,
  transfer_date: new Date() as Date | null,
  remark: '',
});

const canOperate = computed(() => {
  const s = detail.value?.status;
  return s === 'released' || s === 'processing';
});

const reportableOps = computed(() =>
  (detail.value?.ops || []).filter(
    (op) => op.status !== 'skipped' && op.status !== 'done',
  ),
);

const transferableOps = computed(() =>
  (detail.value?.ops || []).filter(
    (op) => Number(op.transferable_qty || 0) > 0,
  ),
);

function formatDate(d: Date | null | undefined) {
  if (!d) return undefined;
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

async function loadWorkOrders() {
  loading.value = true;
  try {
    const rows = await getWorkOrderListApi({ page: 1, size: 200 });
    workOrders.value = (rows || []).filter(
      (w) => w.status === 'released' || w.status === 'processing',
    );
  } catch (error) {
    console.error(error);
    ElMessage.error('加载工单失败');
  } finally {
    loading.value = false;
  }
}

async function loadDetail(woId: string) {
  if (!woId) {
    detail.value = null;
    reports.value = [];
    transfers.value = [];
    return;
  }
  loading.value = true;
  try {
    const [wo, rs, ts] = await Promise.all([
      getWorkOrderDetailApi(woId),
      getWorkOrderReportsApi(woId),
      getWorkOrderTransfersApi(woId),
    ]);
    detail.value = wo;
    reports.value = rs || [];
    transfers.value = ts || [];
  } catch (error) {
    console.error(error);
    ElMessage.error('加载报工数据失败');
  } finally {
    loading.value = false;
  }
}

async function onSelectWo(woId: string) {
  selectedWoId.value = woId;
  await loadDetail(woId);
}

function openReport(op?: WorkOrderOp) {
  if (!canOperate.value) {
    ElMessage.warning('当前工单状态不可报工');
    return;
  }
  reportForm.op_id = op?.id || reportableOps.value[0]?.id || '';
  reportForm.good_qty = Number(op?.wip_qty || 0) || 0;
  reportForm.scrap_qty = 0;
  reportForm.labor_hours = Number(op?.std_hours || 0) || 0;
  reportForm.operator_name = '';
  reportForm.report_date = new Date();
  reportForm.remark = '';
  reportVisible.value = true;
}

function openTransfer(op?: WorkOrderOp) {
  if (!canOperate.value) {
    ElMessage.warning('当前工单状态不可移转');
    return;
  }
  const from = op || transferableOps.value[0];
  transferForm.from_op_id = from?.id || '';
  transferForm.quantity = Number(from?.transferable_qty || 0) || 0;
  const ops = detail.value?.ops || [];
  const fromSeq = from?.seq ?? 0;
  const next = ops.find((o) => o.seq > fromSeq && o.status !== 'skipped');
  transferForm.to_op_id = next?.id || '';
  transferForm.transfer_date = new Date();
  transferForm.remark = '';
  transferVisible.value = true;
}

async function submitReport() {
  if (!selectedWoId.value || !reportForm.op_id) {
    ElMessage.warning('请选择工序');
    return;
  }
  submitting.value = true;
  try {
    await reportWorkOrderOpApi(selectedWoId.value, {
      op_id: reportForm.op_id,
      good_qty: reportForm.good_qty,
      scrap_qty: reportForm.scrap_qty,
      labor_hours: reportForm.labor_hours,
      operator_name: reportForm.operator_name || undefined,
      report_date: formatDate(reportForm.report_date),
      remark: reportForm.remark || undefined,
    });
    ElMessage.success('报工成功');
    reportVisible.value = false;
    await loadDetail(selectedWoId.value);
  } catch (error: any) {
    console.error(error);
    ElMessage.error(error?.message || '报工失败');
  } finally {
    submitting.value = false;
  }
}

async function submitTransfer() {
  if (!selectedWoId.value || !transferForm.from_op_id) {
    ElMessage.warning('请选择转出工序');
    return;
  }
  submitting.value = true;
  try {
    await transferWorkOrderOpApi(selectedWoId.value, {
      from_op_id: transferForm.from_op_id,
      to_op_id: transferForm.to_op_id || undefined,
      quantity: transferForm.quantity,
      transfer_date: formatDate(transferForm.transfer_date),
      remark: transferForm.remark || undefined,
    });
    ElMessage.success('移转成功');
    transferVisible.value = false;
    await loadDetail(selectedWoId.value);
  } catch (error: any) {
    console.error(error);
    ElMessage.error(error?.message || '移转失败');
  } finally {
    submitting.value = false;
  }
}

async function voidReport(row: ShopReport) {
  if (row.status === 'voided') return;
  try {
    await ElMessageBox.confirm(`确认作废报工单 ${row.number}？`, '作废报工', {
      type: 'warning',
    });
    await voidWorkOrderReportApi(selectedWoId.value, row.id);
    ElMessage.success('已作废');
    await loadDetail(selectedWoId.value);
  } catch (error: any) {
    if (error === 'cancel' || error === 'close') return;
    console.error(error);
    ElMessage.error(error?.message || '作废失败');
  }
}

async function voidTransfer(row: OpTransfer) {
  if (row.status === 'voided') return;
  try {
    await ElMessageBox.confirm(`确认作废移转单 ${row.number}？`, '作废移转', {
      type: 'warning',
    });
    await voidWorkOrderTransferApi(selectedWoId.value, row.id);
    ElMessage.success('已作废');
    await loadDetail(selectedWoId.value);
  } catch (error: any) {
    if (error === 'cancel' || error === 'close') return;
    console.error(error);
    ElMessage.error(error?.message || '作废失败');
  }
}

async function skipOp(op: WorkOrderOp) {
  if (!op.id || !selectedWoId.value) return;
  try {
    await ElMessageBox.confirm(`确认跳过工序「${op.name}」？`, '跳过工序', {
      type: 'warning',
    });
    await skipWorkOrderOpApi(selectedWoId.value, op.id);
    ElMessage.success('已跳过');
    await loadDetail(selectedWoId.value);
  } catch (error: any) {
    if (error === 'cancel' || error === 'close') return;
    console.error(error);
    ElMessage.error(error?.message || '跳过失败');
  }
}

onMounted(async () => {
  await loadWorkOrders();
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
          placeholder="选择已下达/生产中工单"
          class="w-80"
          @change="onSelectWo"
        >
          <ElOption
            v-for="wo in workOrders"
            :key="wo.id"
            :label="`${wo.number} / ${wo.product_number || ''} ${wo.product_name || ''}`"
            :value="wo.id"
          />
        </ElSelect>
        <ElButton
          :icon="Refresh"
          @click="loadWorkOrders().then(() => loadDetail(selectedWoId))"
        >
          刷新
        </ElButton>
        <ElButton type="primary" :disabled="!canOperate" @click="openReport()"
          >报工</ElButton
        >
        <ElButton
          :disabled="!canOperate || !transferableOps.length"
          @click="openTransfer()"
        >
          移转
        </ElButton>
      </div>

      <div v-if="detail" class="grid grid-cols-2 gap-2 text-sm md:grid-cols-4">
        <div>工单：{{ detail.number }}</div>
        <div>状态：{{ detail.status_display || detail.status }}</div>
        <div>计划量：{{ detail.plan_qty }}</div>
        <div>
          工艺：{{ detail.routing_number || '—' }}
          <span v-if="detail.routing_version">
            v{{ detail.routing_version }}</span
          >
        </div>
      </div>

      <div class="text-sm font-medium">工序进度</div>
      <ElTable
        v-loading="loading"
        :data="detail?.ops || []"
        border
        stripe
        empty-text="请选择带工艺的工单"
      >
        <ElTableColumn prop="seq" label="序" width="60" />
        <ElTableColumn prop="name" label="工序" min-width="120" />
        <ElTableColumn prop="work_center_name" label="工作中心" width="110" />
        <ElTableColumn prop="input_qty" label="投入" width="90" align="right" />
        <ElTableColumn prop="good_qty" label="合格" width="90" align="right" />
        <ElTableColumn prop="scrap_qty" label="不良" width="90" align="right" />
        <ElTableColumn prop="wip_qty" label="在制" width="90" align="right" />
        <ElTableColumn
          prop="transferable_qty"
          label="可移转"
          width="90"
          align="right"
        />
        <ElTableColumn
          prop="actual_hours"
          label="工时"
          width="90"
          align="right"
        />
        <ElTableColumn label="状态" width="90">
          <template #default="{ row }">
            <ElTag size="small">{{ row.status_display || row.status }}</ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <ElButton
              link
              type="primary"
              :disabled="
                !canOperate || row.status === 'done' || row.status === 'skipped'
              "
              @click="openReport(row)"
            >
              报工
            </ElButton>
            <ElButton
              link
              type="primary"
              :disabled="!canOperate || Number(row.transferable_qty || 0) <= 0"
              @click="openTransfer(row)"
            >
              移转
            </ElButton>
            <ElButton
              link
              type="warning"
              :disabled="
                !canOperate ||
                row.status === 'skipped' ||
                Number(row.good_qty || 0) +
                  Number(row.scrap_qty || 0) +
                  Number(row.transferred_qty || 0) >
                  0
              "
              @click="skipOp(row)"
            >
              跳过
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="text-sm font-medium">报工记录</div>
      <ElTable :data="reports" border stripe empty-text="暂无报工">
        <ElTableColumn prop="number" label="单号" width="130" />
        <ElTableColumn label="工序" min-width="120">
          <template #default="{ row }"
            >{{ row.op_seq }} {{ row.op_name }}</template
          >
        </ElTableColumn>
        <ElTableColumn prop="report_date" label="日期" width="110" />
        <ElTableColumn prop="good_qty" label="合格" width="90" align="right" />
        <ElTableColumn prop="scrap_qty" label="不良" width="90" align="right" />
        <ElTableColumn
          prop="labor_hours"
          label="工时"
          width="90"
          align="right"
        />
        <ElTableColumn prop="operator_name" label="操作工" width="100" />
        <ElTableColumn label="状态" width="90">
          <template #default="{ row }">
            <ElTag
              :type="row.status === 'voided' ? 'info' : 'success'"
              size="small"
            >
              {{ row.status_display || row.status }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="90">
          <template #default="{ row }">
            <ElButton
              link
              type="danger"
              :disabled="row.status === 'voided' || !canOperate"
              @click="voidReport(row)"
            >
              作废
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="text-sm font-medium">移转记录</div>
      <ElTable :data="transfers" border stripe empty-text="暂无移转">
        <ElTableColumn prop="number" label="单号" width="130" />
        <ElTableColumn label="从" min-width="120">
          <template #default="{ row }"
            >{{ row.from_op_seq }} {{ row.from_op_name }}</template
          >
        </ElTableColumn>
        <ElTableColumn label="至" min-width="120">
          <template #default="{ row }"
            >{{ row.to_op_seq }} {{ row.to_op_name }}</template
          >
        </ElTableColumn>
        <ElTableColumn prop="quantity" label="数量" width="90" align="right" />
        <ElTableColumn prop="transfer_date" label="日期" width="110" />
        <ElTableColumn label="状态" width="90">
          <template #default="{ row }">
            <ElTag
              :type="row.status === 'voided' ? 'info' : 'success'"
              size="small"
            >
              {{ row.status_display || row.status }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="90">
          <template #default="{ row }">
            <ElButton
              link
              type="danger"
              :disabled="row.status === 'voided' || !canOperate"
              @click="voidTransfer(row)"
            >
              作废
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </div>

    <ElDialog
      v-model="reportVisible"
      title="工序报工"
      width="480px"
      destroy-on-close
    >
      <ElForm label-width="90px">
        <ElFormItem label="工序">
          <ElSelect v-model="reportForm.op_id" class="w-full">
            <ElOption
              v-for="op in reportableOps"
              :key="op.id"
              :label="`${op.seq} ${op.name}（在制 ${op.wip_qty ?? 0}）`"
              :value="op.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="合格数量">
          <ElInputNumber
            v-model="reportForm.good_qty"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="不良数量">
          <ElInputNumber
            v-model="reportForm.scrap_qty"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="工时">
          <ElInputNumber
            v-model="reportForm.labor_hours"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="操作工">
          <ElInput v-model="reportForm.operator_name" />
        </ElFormItem>
        <ElFormItem label="报工日期">
          <ElDatePicker
            v-model="reportForm.report_date"
            type="date"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="reportForm.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="reportVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="submitting" @click="submitReport"
          >确认</ElButton
        >
      </template>
    </ElDialog>

    <ElDialog
      v-model="transferVisible"
      title="工序移转"
      width="480px"
      destroy-on-close
    >
      <ElForm label-width="90px">
        <ElFormItem label="转出工序">
          <ElSelect v-model="transferForm.from_op_id" class="w-full">
            <ElOption
              v-for="op in transferableOps"
              :key="op.id"
              :label="`${op.seq} ${op.name}（可移转 ${op.transferable_qty ?? 0}）`"
              :value="op.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="转入工序">
          <ElSelect
            v-model="transferForm.to_op_id"
            clearable
            class="w-full"
            placeholder="默认下一道"
          >
            <ElOption
              v-for="op in (detail?.ops || []).filter(
                (o) => o.status !== 'skipped',
              )"
              :key="op.id"
              :label="`${op.seq} ${op.name}`"
              :value="op.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="数量">
          <ElInputNumber
            v-model="transferForm.quantity"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="移转日期">
          <ElDatePicker
            v-model="transferForm.transfer_date"
            type="date"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="transferForm.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="transferVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="submitting" @click="submitTransfer"
          >确认</ElButton
        >
      </template>
    </ElDialog>
  </Page>
</template>

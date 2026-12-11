<script lang="ts" setup>
import type { DefectStatRow, QcGateConfig, QcOrder } from '#/api/core/erp-qc';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTabPane,
  ElTabs,
  ElTag,
} from 'element-plus';

import {
  cancelQcApi,
  createQcApi,
  getDefectStatsApi,
  getQcGateApi,
  getQcListApi,
  judgeQcApi,
  traceQcApi,
  updateQcGateApi,
} from '#/api/core/erp-qc';
import { getSupplierOptionsApi } from '#/api/core/erp-base';
import { getAllGoodsApi } from '#/api/core/goods';
import { getWorkOrderListApi } from '#/api/core/erp-manufacture';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpQc' });

const stats = ref<DefectStatRow[]>([]);
const gate = reactive<QcGateConfig>({
  id: '',
  block_complete_on_fail: false,
  require_ipqc_before_report: false,
  require_fqc_before_complete: false,
  remark: '',
});
const activeTab = ref('orders');
const createVisible = ref(false);
const judgeVisible = ref(false);
const current = ref<QcOrder | null>(null);

const productOptions = ref<{ label: string; value: string }[]>([]);
const supplierOptions = ref<{ label: string; value: string }[]>([]);
const workOrderOptions = ref<
  { label: string; value: string; product_id: string }[]
>([]);
const traceResult = ref<any>(null);
const traceForm = reactive({ work_order_number: '', batch_no: '' });

const form = reactive({
  qc_type: 'fqc',
  product_id: '',
  inspect_qty: 1,
  scheme: 'full',
  sample_qty: 0,
  supplier_id: '',
  work_order_id: '',
  batch_no: '',
  remark: '',
});

const judgeForm = reactive({
  judgment: 'pass',
  pass_qty: 0,
  fail_qty: 0,
  defect_code: '',
  defect_reason: '',
});

async function fetchQcList(params: any) {
  const list = (await getQcListApi()) || [];
  const number = (params.form?.number || '').trim().toLowerCase();
  const qcType = params.form?.qc_type || '';
  const rows = list.filter((r) => {
    if (number && !String(r.number || '').toLowerCase().includes(number)) {
      return false;
    }
    if (qcType && r.qc_type !== qcType) return false;
    return true;
  });
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '单号', width: 110 },
      {
        key: 'qc_type',
        title: '类型',
        width: 90,
        slots: { default: 'cell-qc_type' },
      },
      {
        key: 'product',
        title: '产品',
        minWidth: 140,
        slots: { default: 'cell-product' },
      },
      { key: 'inspect_qty', title: '送检', width: 80, align: 'right' },
      { key: 'fail_qty', title: '不良', width: 80, align: 'right' },
      { key: 'work_order_number', title: '工单', width: 110 },
      { key: 'batch_no', title: '批次', width: 100 },
      {
        key: 'judgment',
        title: '判定',
        width: 100,
        align: 'center',
        slots: { default: 'cell-judgment' },
      },
      {
        key: 'status',
        title: '状态',
        width: 90,
        slots: { default: 'cell-status' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 160,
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
      ajax: { query: fetchQcList },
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
        label: '单号',
        component: 'Input',
        componentProps: { placeholder: '单号', clearable: true },
      },
      {
        fieldName: 'qc_type',
        label: '类型',
        component: 'Select',
        componentProps: {
          placeholder: '类型',
          clearable: true,
          options: [
            { label: 'IQC', value: 'iqc' },
            { label: 'IPQC', value: 'ipqc' },
            { label: 'FQC', value: 'fqc' },
          ],
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

async function loadSecondary() {
  try {
    const [st, g] = await Promise.all([
      getDefectStatsApi({ group_by: 'product' }),
      getQcGateApi(),
    ]);
    stats.value = st || [];
    Object.assign(gate, g || {});
  } catch (error) {
    console.error(error);
  }
}

function openCreate() {
  Object.assign(form, {
    qc_type: 'fqc',
    product_id: '',
    inspect_qty: 1,
    scheme: 'full',
    sample_qty: 0,
    supplier_id: '',
    work_order_id: '',
    batch_no: '',
    remark: '',
  });
  createVisible.value = true;
}

function onWoChange(id: string) {
  const wo = workOrderOptions.value.find((w) => w.value === id);
  if (wo) form.product_id = wo.product_id;
}

async function submitCreate() {
  if (!form.product_id) {
    ElMessage.warning('请选择产品');
    return;
  }
  try {
    await createQcApi({
      qc_type: form.qc_type,
      product_id: form.product_id,
      inspect_qty: form.inspect_qty,
      scheme: form.scheme,
      sample_qty: form.scheme === 'sample' ? form.sample_qty : undefined,
      supplier_id: form.supplier_id || undefined,
      work_order_id: form.work_order_id || undefined,
      batch_no: form.batch_no || undefined,
      remark: form.remark || undefined,
    });
    ElMessage.success('已创建');
    createVisible.value = false;
    gridApi.reload();
    await loadSecondary();
  } catch (error: any) {
    ElMessage.error(error?.message || '创建失败');
  }
}

function openJudge(row: QcOrder) {
  current.value = row;
  judgeForm.judgment = 'pass';
  judgeForm.pass_qty = Number(row.inspect_qty);
  judgeForm.fail_qty = 0;
  judgeForm.defect_code = '';
  judgeForm.defect_reason = '';
  judgeVisible.value = true;
}

async function submitJudge() {
  if (!current.value) return;
  try {
    await judgeQcApi(current.value.id, {
      judgment: judgeForm.judgment,
      pass_qty: judgeForm.pass_qty,
      fail_qty: judgeForm.fail_qty,
      defect_code: judgeForm.defect_code || undefined,
      defect_reason: judgeForm.defect_reason || undefined,
    });
    ElMessage.success('已判定');
    judgeVisible.value = false;
    gridApi.reload();
    await loadSecondary();
  } catch (error: any) {
    ElMessage.error(error?.message || '判定失败');
  }
}

async function doCancel(row: QcOrder) {
  try {
    await cancelQcApi(row.id);
    ElMessage.success('已取消');
    gridApi.reload();
  } catch (error: any) {
    ElMessage.error(error?.message || '取消失败');
  }
}

async function saveGate() {
  try {
    const g = await updateQcGateApi({
      block_complete_on_fail: gate.block_complete_on_fail,
      require_ipqc_before_report: gate.require_ipqc_before_report,
      require_fqc_before_complete: gate.require_fqc_before_complete,
      remark: gate.remark || undefined,
    });
    Object.assign(gate, g);
    ElMessage.success('门禁已保存');
  } catch (error: any) {
    ElMessage.error(error?.message || '保存失败');
  }
}

async function doTrace() {
  try {
    traceResult.value = await traceQcApi({
      work_order_number: traceForm.work_order_number || undefined,
      batch_no: traceForm.batch_no || undefined,
    });
  } catch (error: any) {
    ElMessage.error(error?.message || '追溯失败');
  }
}

onMounted(async () => {
  const [products, suppliers, wos] = await Promise.all([
    getAllGoodsApi().catch(() => []),
    getSupplierOptionsApi().catch(() => []),
    getWorkOrderListApi({ page: 1, size: 100 }).catch(() => []),
  ]);
  productOptions.value = (products || []).map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
  supplierOptions.value = (suppliers || []).map((s: any) => ({
    label: s.name,
    value: s.id,
  }));
  workOrderOptions.value = ((wos as any) || []).map((w: any) => ({
    label: `${w.number} ${w.product_name || ''}`,
    value: w.id,
    product_id: w.product_id,
  }));
  await loadSecondary();
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex h-full min-h-0 flex-col">
      <ElTabs v-model="activeTab">
        <ElTabPane label="检验单" name="orders" />
        <ElTabPane label="不良率" name="stats" />
        <ElTabPane label="追溯" name="trace" />
        <ElTabPane label="门禁" name="gate" />
      </ElTabs>

      <div class="min-h-0 flex-1">
        <Grid v-show="activeTab === 'orders'">
          <template #toolbar-actions>
            <ElButton type="primary" :icon="Plus" @click="openCreate"
              >新建</ElButton
            >
          </template>
          <template #cell-qc_type="{ row }">
            {{ row.qc_type_display || row.qc_type }}
          </template>
          <template #cell-product="{ row }">
            {{ row.product_number }} {{ row.product_name }}
          </template>
          <template #cell-judgment="{ row }">
            <ElTag size="small">{{
              row.judgment_display || row.judgment
            }}</ElTag>
          </template>
          <template #cell-status="{ row }">
            {{ row.status_display || row.status }}
          </template>
          <template #cell-actions="{ row }">
            <ElButton
              v-if="row.status === 'inspecting' || row.judgment === 'pending'"
              link
              type="primary"
              @click="openJudge(row)"
            >
              判定
            </ElButton>
            <ElButton
              v-if="row.status !== 'judged' && row.status !== 'cancelled'"
              link
              type="danger"
              @click="doCancel(row)"
            >
              取消
            </ElButton>
          </template>
        </Grid>

        <div v-show="activeTab === 'stats'" class="p-2">
          <ElTable :data="stats" border stripe>
            <ElTableColumn prop="group_number" label="编号" width="120" />
            <ElTableColumn prop="group_name" label="名称" min-width="140" />
            <ElTableColumn
              prop="order_count"
              label="单数"
              width="80"
              align="right"
            />
            <ElTableColumn
              prop="inspect_qty"
              label="送检"
              width="90"
              align="right"
            />
            <ElTableColumn
              prop="fail_qty"
              label="不良"
              width="90"
              align="right"
            />
            <ElTableColumn label="不良率" width="100" align="right">
              <template #default="{ row }">
                {{ (Number(row.defect_rate) * 100).toFixed(2) }}%
              </template>
            </ElTableColumn>
          </ElTable>
        </div>

        <div v-show="activeTab === 'trace'" class="p-2">
          <div class="mb-3 flex flex-wrap items-center gap-2">
            <ElInput
              v-model="traceForm.work_order_number"
              placeholder="工单号"
              style="width: 160px"
            />
            <ElInput
              v-model="traceForm.batch_no"
              placeholder="批次号"
              style="width: 160px"
            />
            <ElButton type="primary" @click="doTrace">查询</ElButton>
          </div>
          <ElTable
            v-if="traceResult?.qc_orders"
            :data="traceResult.qc_orders"
            border
            stripe
          >
            <ElTableColumn prop="number" label="检验单" width="110" />
            <ElTableColumn prop="qc_type_display" label="类型" width="90" />
            <ElTableColumn label="产品" min-width="140">
              <template #default="{ row }">
                {{ row.product_number }} {{ row.product_name }}
              </template>
            </ElTableColumn>
            <ElTableColumn prop="work_order_number" label="工单" width="110" />
            <ElTableColumn prop="supplier_name" label="供应商" width="120" />
            <ElTableColumn prop="batch_no" label="批次" width="100" />
            <ElTableColumn prop="judgment_display" label="判定" width="100" />
            <ElTableColumn
              prop="defect_reason"
              label="不良原因"
              min-width="120"
            />
          </ElTable>
        </div>

        <div v-show="activeTab === 'gate'" class="p-2">
          <ElForm label-width="200px" class="max-w-xl">
            <ElFormItem label="FQC不合格阻断缴库">
              <ElSwitch v-model="gate.block_complete_on_fail" />
            </ElFormItem>
            <ElFormItem label="完工前须FQC判定">
              <ElSwitch v-model="gate.require_fqc_before_complete" />
            </ElFormItem>
            <ElFormItem label="工序报工前须IPQC合格">
              <ElSwitch v-model="gate.require_ipqc_before_report" />
            </ElFormItem>
            <ElFormItem label="备注">
              <ElInput v-model="gate.remark" />
            </ElFormItem>
            <ElFormItem>
              <ElButton type="primary" @click="saveGate">保存</ElButton>
            </ElFormItem>
          </ElForm>
        </div>
      </div>
    </div>

    <ElDialog
      v-model="createVisible"
      title="新建报检"
      width="520px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="类型">
          <ElSelect v-model="form.qc_type" class="w-full">
            <ElOption label="来料 IQC" value="iqc" />
            <ElOption label="过程 IPQC" value="ipqc" />
            <ElOption label="完工 FQC" value="fqc" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="工单">
          <ElSelect
            v-model="form.work_order_id"
            clearable
            filterable
            class="w-full"
            @change="onWoChange"
          >
            <ElOption
              v-for="w in workOrderOptions"
              :key="w.value"
              :label="w.label"
              :value="w.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="产品" required>
          <ElSelect v-model="form.product_id" filterable class="w-full">
            <ElOption
              v-for="g in productOptions"
              :key="g.value"
              :label="g.label"
              :value="g.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="form.qc_type === 'iqc'" label="供应商">
          <ElSelect
            v-model="form.supplier_id"
            clearable
            filterable
            class="w-full"
          >
            <ElOption
              v-for="s in supplierOptions"
              :key="s.value"
              :label="s.label"
              :value="s.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="方案">
          <ElSelect v-model="form.scheme" class="w-full">
            <ElOption label="全检" value="full" />
            <ElOption label="抽检" value="sample" />
            <ElOption label="免检" value="exempt" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="送检数量">
          <ElInputNumber
            v-model="form.inspect_qty"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem v-if="form.scheme === 'sample'" label="抽样数">
          <ElInputNumber
            v-model="form.sample_qty"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="批次号"
          ><ElInput v-model="form.batch_no"
        /></ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="form.remark" /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="judgeVisible" title="判定" width="440px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="判定">
          <ElSelect v-model="judgeForm.judgment" class="w-full">
            <ElOption label="合格" value="pass" />
            <ElOption label="让步接收" value="concession" />
            <ElOption label="退货/拒收" value="reject" />
            <ElOption label="返工" value="rework" />
            <ElOption label="报废" value="scrap" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="合格数">
          <ElInputNumber
            v-model="judgeForm.pass_qty"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="不良数">
          <ElInputNumber
            v-model="judgeForm.fail_qty"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="不良代码"
          ><ElInput v-model="judgeForm.defect_code"
        /></ElFormItem>
        <ElFormItem label="不良原因"
          ><ElInput v-model="judgeForm.defect_reason"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="judgeVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitJudge">确定</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

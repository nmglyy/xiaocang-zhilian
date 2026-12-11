<script lang="ts" setup>
import type {
  PayableStatementRow,
  SubcontractOrder,
} from '#/api/core/erp-subcontract';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElDatePicker,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTabPane,
  ElTabs,
  ElTag,
} from 'element-plus';

import {
  cancelSubcontractApi,
  closeSubcontractApi,
  confirmSubcontractApi,
  convertSubcontractToPurchaseApi,
  createSubcontractApi,
  getPayableStatementApi,
  getSubcontractListApi,
  issueSubcontractApi,
  receiveSubcontractApi,
  registerSubcontractLossApi,
} from '#/api/core/erp-subcontract';
import { createOpSubcontractApi } from '#/api/core/erp-mfg-ext';
import {
  getSupplierOptionsApi,
  getWarehouseOptionsApi,
} from '#/api/core/erp-base';
import { getAllGoodsApi } from '#/api/core/goods';
import {
  getWorkOrderDetailApi,
  getWorkOrderListApi,
} from '#/api/core/erp-manufacture';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpSubcontract' });

const statement = ref<PayableStatementRow[]>([]);
const activeTab = ref('orders');

const supplierOptions = ref<{ label: string; value: string }[]>([]);
const warehouseOptions = ref<{ label: string; value: string }[]>([]);
const productOptions = ref<{ label: string; value: string }[]>([]);
const materialOptions = ref<
  { label: string; value: string; unit_id?: string }[]
>([]);
const workOrderOptions = ref<
  { label: string; value: string; product_id: string; warehouse_id: string }[]
>([]);
const opOptions = ref<{ label: string; value: string }[]>([]);

const createVisible = ref(false);
const opVisible = ref(false);
const issueVisible = ref(false);
const receiveVisible = ref(false);
const lossVisible = ref(false);
const current = ref<SubcontractOrder | null>(null);

const form = reactive({
  supplier_id: '',
  product_id: '',
  warehouse_id: '',
  plan_qty: 1,
  process_unit_price: 0,
  due_date: null as Date | null,
  work_order_id: '' as string,
  remark: '',
});

const opForm = reactive({
  work_order_id: '',
  work_order_op_id: '',
  supplier_id: '',
  process_unit_price: 0,
  due_date: null as Date | null,
  remark: '',
});

const issueForm = reactive({
  material_id: '',
  quantity: 1,
  remark: '',
});

const receiveForm = reactive({
  good_qty: 1,
  scrap_qty: 0,
  process_unit_price: 0,
  remark: '',
});

const lossForm = reactive({
  loss_qty: 1,
  threshold_rate: 5,
  remark: '',
});

function formatDate(d: Date | null | undefined) {
  if (!d) return undefined;
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

async function fetchList(params: any) {
  const list = (await getSubcontractListApi()) || [];
  const number = (params.form?.number || '').trim().toLowerCase();
  const status = params.form?.status || '';
  const rows = list.filter((r) => {
    if (number && !String(r.number || '').toLowerCase().includes(number)) {
      return false;
    }
    if (status && r.status !== status) return false;
    return true;
  });
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '单号', width: 110 },
      { key: 'supplier_name', title: '加工商', minWidth: 120 },
      {
        key: 'product',
        title: '产品',
        minWidth: 140,
        slots: { default: 'cell-product' },
      },
      { key: 'plan_qty', title: '计划', width: 80, align: 'right' },
      { key: 'received_qty', title: '合格', width: 80, align: 'right' },
      { key: 'scrap_qty', title: '不合格', width: 80, align: 'right' },
      {
        key: 'process_unit_price',
        title: '加工单价',
        width: 90,
        align: 'right',
      },
      { key: 'payable_amount', title: '应付', width: 90, align: 'right' },
      { key: 'work_order_number', title: '工单', width: 110 },
      { key: 'purchase_order_number', title: '采购单', width: 110 },
      {
        key: 'status',
        title: '状态',
        width: 100,
        align: 'center',
        slots: { default: 'cell-status' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 320,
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
        label: '单号',
        component: 'Input',
        componentProps: { placeholder: '单号', clearable: true },
      },
      {
        fieldName: 'status',
        label: '状态',
        component: 'Select',
        componentProps: {
          placeholder: '状态',
          clearable: true,
          options: [
            { label: '草稿', value: 'draft' },
            { label: '已确认', value: 'confirmed' },
            { label: '已发料', value: 'issued' },
            { label: '部分收货', value: 'partial_received' },
            { label: '已收货', value: 'received' },
            { label: '已关闭', value: 'closed' },
            { label: '已取消', value: 'cancelled' },
          ],
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

async function loadStatement() {
  try {
    statement.value = (await getPayableStatementApi()) || [];
  } catch (error) {
    console.error(error);
  }
}

async function reloadAll() {
  gridApi.reload();
  await loadStatement();
}

function openCreate() {
  Object.assign(form, {
    supplier_id: '',
    product_id: '',
    warehouse_id: warehouseOptions.value[0]?.value || '',
    plan_qty: 1,
    process_unit_price: 0,
    due_date: new Date(),
    work_order_id: '',
    remark: '',
  });
  createVisible.value = true;
}

function openOpCreate() {
  Object.assign(opForm, {
    work_order_id: '',
    work_order_op_id: '',
    supplier_id: '',
    process_unit_price: 0,
    due_date: new Date(),
    remark: '',
  });
  opOptions.value = [];
  opVisible.value = true;
}

async function onOpWorkOrderChange(id: string) {
  opForm.work_order_op_id = '';
  opOptions.value = [];
  if (!id) return;
  try {
    const detail = await getWorkOrderDetailApi(id);
    const ops = (detail.ops || []).filter((op) => op.id);
    const preferred = ops.filter((op) => op.is_outsource);
    const list = preferred.length ? preferred : ops;
    opOptions.value = list.map((op) => ({
      label: `${op.seq} ${op.name}${op.is_outsource ? '（外协）' : ''}`,
      value: String(op.id),
    }));
  } catch (error) {
    console.error(error);
    ElMessage.error('加载工单工序失败');
  }
}

async function submitOpCreate() {
  if (
    !opForm.work_order_id ||
    !opForm.work_order_op_id ||
    !opForm.supplier_id
  ) {
    ElMessage.warning('请选择工单、工序与加工商');
    return;
  }
  try {
    await createOpSubcontractApi({
      work_order_id: opForm.work_order_id,
      work_order_op_id: opForm.work_order_op_id,
      supplier_id: opForm.supplier_id,
      process_unit_price: opForm.process_unit_price,
      due_date: formatDate(opForm.due_date),
      remark: opForm.remark || undefined,
    });
    ElMessage.success('工序委外单已创建，厂内工序已跳过');
    opVisible.value = false;
    await reloadAll();
  } catch (error: any) {
    ElMessage.error(error?.message || '创建失败');
  }
}

function onWorkOrderChange(id: string) {
  const wo = workOrderOptions.value.find((w) => w.value === id);
  if (!wo) return;
  form.product_id = wo.product_id;
  form.warehouse_id = wo.warehouse_id;
}

async function submitCreate() {
  if (!form.supplier_id || !form.product_id || !form.warehouse_id) {
    ElMessage.warning('请填写加工商、产品与仓库');
    return;
  }
  try {
    await createSubcontractApi({
      supplier_id: form.supplier_id,
      product_id: form.product_id,
      warehouse_id: form.warehouse_id,
      plan_qty: form.plan_qty,
      process_unit_price: form.process_unit_price,
      due_date: formatDate(form.due_date),
      work_order_id: form.work_order_id || undefined,
      remark: form.remark || undefined,
    });
    ElMessage.success('已创建');
    createVisible.value = false;
    await reloadAll();
  } catch (error: any) {
    ElMessage.error(error?.message || '创建失败');
  }
}

async function doConfirm(row: SubcontractOrder) {
  try {
    await confirmSubcontractApi(row.id);
    ElMessage.success('已确认');
    await reloadAll();
  } catch (error: any) {
    ElMessage.error(error?.message || '确认失败');
  }
}

async function doToPurchase(row: SubcontractOrder) {
  try {
    const res = await convertSubcontractToPurchaseApi(row.id);
    ElMessage.success(
      `已转采购 ${res.purchase_order_number || (res as any).purchase_order?.number || ''}`,
    );
    await reloadAll();
  } catch (error: any) {
    ElMessage.error(error?.message || '转采购失败');
  }
}

async function doCancel(row: SubcontractOrder) {
  try {
    await cancelSubcontractApi(row.id);
    ElMessage.success('已取消');
    await reloadAll();
  } catch (error: any) {
    ElMessage.error(error?.message || '取消失败');
  }
}

function openIssue(row: SubcontractOrder) {
  current.value = row;
  issueForm.material_id = '';
  issueForm.quantity = 1;
  issueForm.remark = '';
  issueVisible.value = true;
}

async function submitIssue() {
  if (!current.value || !issueForm.material_id) {
    ElMessage.warning('请选择物料');
    return;
  }
  const mat = materialOptions.value.find(
    (m) => m.value === issueForm.material_id,
  );
  try {
    await issueSubcontractApi(current.value.id, {
      lines: [
        {
          material_id: issueForm.material_id,
          unit_id: mat?.unit_id,
          quantity: issueForm.quantity,
        },
      ],
      remark: issueForm.remark || undefined,
    });
    ElMessage.success('发料成功');
    issueVisible.value = false;
    await reloadAll();
  } catch (error: any) {
    ElMessage.error(error?.message || '发料失败');
  }
}

function openReceive(row: SubcontractOrder) {
  current.value = row;
  const remain =
    Number(row.plan_qty) - Number(row.received_qty) - Number(row.scrap_qty);
  receiveForm.good_qty = Math.max(remain, 0);
  receiveForm.scrap_qty = 0;
  receiveForm.process_unit_price = Number(row.process_unit_price) || 0;
  receiveForm.remark = '';
  receiveVisible.value = true;
}

async function submitReceive() {
  if (!current.value) return;
  try {
    await receiveSubcontractApi(current.value.id, {
      good_qty: receiveForm.good_qty,
      scrap_qty: receiveForm.scrap_qty,
      process_unit_price: receiveForm.process_unit_price,
      remark: receiveForm.remark || undefined,
    });
    ElMessage.success('收货成功');
    receiveVisible.value = false;
    await reloadAll();
  } catch (error: any) {
    ElMessage.error(error?.message || '收货失败');
  }
}

function openLoss(row: SubcontractOrder) {
  current.value = row;
  lossForm.loss_qty = 1;
  lossForm.threshold_rate = 5;
  lossForm.remark = '';
  lossVisible.value = true;
}

async function submitLoss() {
  if (!current.value) return;
  try {
    const res = await registerSubcontractLossApi(current.value.id, {
      loss_qty: lossForm.loss_qty,
      threshold_rate: lossForm.threshold_rate,
      remark: lossForm.remark || undefined,
    });
    if (res?.over_threshold) {
      ElMessage.warning(
        `损耗已登记，且超阈值 ${res.loss_rate}% > ${res.threshold_rate}%`,
      );
    } else {
      ElMessage.success('损耗已登记');
    }
    lossVisible.value = false;
    await reloadAll();
  } catch (error: any) {
    ElMessage.error(error?.message || '损耗登记失败');
  }
}

async function doClose(row: SubcontractOrder) {
  try {
    await closeSubcontractApi(row.id);
    ElMessage.success('已关闭');
    await reloadAll();
  } catch (error: any) {
    ElMessage.error(error?.message || '关闭失败');
  }
}

onMounted(async () => {
  const [suppliers, warehouses, products, materials, wos] = await Promise.all([
    getSupplierOptionsApi().catch(() => []),
    getWarehouseOptionsApi().catch(() => []),
    getAllGoodsApi({ can_produce: true }).catch(() => []),
    getAllGoodsApi().catch(() => []),
    getWorkOrderListApi({ page: 1, size: 100 }).catch(() => []),
  ]);
  supplierOptions.value = (suppliers || []).map((s: any) => ({
    label: `${s.number || ''} ${s.name}`.trim(),
    value: s.id,
  }));
  warehouseOptions.value = (warehouses || []).map((w: any) => ({
    label: w.name,
    value: w.id,
  }));
  productOptions.value = (products || []).map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
  materialOptions.value = (materials || []).map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
    unit_id: g.unit_id || g.unit?.id,
  }));
  workOrderOptions.value = ((wos as any) || [])
    .filter((w: any) => ['draft', 'released', 'processing'].includes(w.status))
    .map((w: any) => ({
      label: `${w.number} ${w.product_name || ''}`,
      value: w.id,
      product_id: w.product_id,
      warehouse_id: w.warehouse_id,
    }));
  await loadStatement();
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex h-full min-h-0 flex-col">
      <ElTabs v-model="activeTab">
        <ElTabPane label="委外单" name="orders" />
        <ElTabPane label="加工费对账" name="payable" />
      </ElTabs>

      <div class="min-h-0 flex-1">
        <Grid v-show="activeTab === 'orders'">
          <template #toolbar-actions>
            <ElButton type="primary" :icon="Plus" @click="openCreate"
              >新建</ElButton
            >
            <ElButton :icon="Plus" @click="openOpCreate">工序委外</ElButton>
          </template>
          <template #cell-product="{ row }">
            {{ row.product_number }} {{ row.product_name }}
          </template>
          <template #cell-status="{ row }">
            <ElTag size="small">{{ row.status_display || row.status }}</ElTag>
          </template>
          <template #cell-actions="{ row }">
            <ElButton
              v-if="row.status === 'draft'"
              link
              type="primary"
              @click="doConfirm(row)"
            >
              确认
            </ElButton>
            <ElButton
              v-if="row.status !== 'cancelled' && !row.purchase_order_id"
              link
              type="warning"
              @click="doToPurchase(row)"
            >
              转采购
            </ElButton>
            <ElButton
              v-if="
                ['confirmed', 'issued', 'partial_received'].includes(row.status)
              "
              link
              type="primary"
              @click="openIssue(row)"
            >
              发料
            </ElButton>
            <ElButton
              v-if="
                ['confirmed', 'issued', 'partial_received'].includes(row.status)
              "
              link
              type="success"
              @click="openReceive(row)"
            >
              收货
            </ElButton>
            <ElButton
              v-if="
                [
                  'confirmed',
                  'issued',
                  'partial_received',
                  'received',
                ].includes(row.status)
              "
              link
              @click="openLoss(row)"
            >
              损耗
            </ElButton>
            <ElButton
              v-if="
                ['issued', 'partial_received', 'received'].includes(row.status)
              "
              link
              @click="doClose(row)"
            >
              关闭
            </ElButton>
            <ElButton
              v-if="['draft', 'confirmed'].includes(row.status)"
              link
              type="danger"
              @click="doCancel(row)"
            >
              取消
            </ElButton>
          </template>
        </Grid>

        <div v-show="activeTab === 'payable'" class="p-2">
          <ElTable :data="statement" border stripe>
            <ElTableColumn prop="receipt_number" label="收货单" width="110" />
            <ElTableColumn prop="receipt_date" label="日期" width="110" />
            <ElTableColumn prop="order_number" label="委外单" width="110" />
            <ElTableColumn
              prop="supplier_name"
              label="加工商"
              min-width="120"
            />
            <ElTableColumn label="产品" min-width="140">
              <template #default="{ row }">
                {{ row.product_number }} {{ row.product_name }}
              </template>
            </ElTableColumn>
            <ElTableColumn
              prop="good_qty"
              label="合格数"
              width="90"
              align="right"
            />
            <ElTableColumn
              prop="process_amount"
              label="加工费"
              width="100"
              align="right"
            />
            <ElTableColumn
              prop="open_amount"
              label="未结"
              width="100"
              align="right"
            />
          </ElTable>
        </div>
      </div>
    </div>

    <ElDialog v-model="opVisible" title="工序委外" width="520px" destroy-on-close>
      <ElForm label-width="110px">
        <ElFormItem label="工单" required>
          <ElSelect
            v-model="opForm.work_order_id"
            filterable
            clearable
            class="w-full"
            placeholder="选择已下达/在制工单"
            @change="onOpWorkOrderChange"
          >
            <ElOption
              v-for="w in workOrderOptions"
              :key="w.value"
              :label="w.label"
              :value="w.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="工序" required>
          <ElSelect
            v-model="opForm.work_order_op_id"
            filterable
            clearable
            class="w-full"
            placeholder="先选工单后选工序"
            :disabled="!opForm.work_order_id"
          >
            <ElOption
              v-for="op in opOptions"
              :key="op.value"
              :label="op.label"
              :value="op.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="加工商" required>
          <ElSelect v-model="opForm.supplier_id" filterable class="w-full">
            <ElOption
              v-for="s in supplierOptions"
              :key="s.value"
              :label="s.label"
              :value="s.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="加工单价">
          <ElInputNumber v-model="opForm.process_unit_price" :min="0" />
        </ElFormItem>
        <ElFormItem label="交期">
          <ElDatePicker v-model="opForm.due_date" type="date" />
        </ElFormItem>
        <ElFormItem label="备注"
          ><ElInput v-model="opForm.remark"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="opVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitOpCreate"
          >创建并跳过厂内报工</ElButton
        >
      </template>
    </ElDialog>

    <ElDialog
      v-model="createVisible"
      title="新建委外单"
      width="520px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="关联工单">
          <ElSelect
            v-model="form.work_order_id"
            clearable
            filterable
            class="w-full"
            @change="onWorkOrderChange"
          >
            <ElOption
              v-for="w in workOrderOptions"
              :key="w.value"
              :label="w.label"
              :value="w.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="加工商" required>
          <ElSelect v-model="form.supplier_id" filterable class="w-full">
            <ElOption
              v-for="s in supplierOptions"
              :key="s.value"
              :label="s.label"
              :value="s.value"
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
        <ElFormItem label="仓库" required>
          <ElSelect v-model="form.warehouse_id" filterable class="w-full">
            <ElOption
              v-for="w in warehouseOptions"
              :key="w.value"
              :label="w.label"
              :value="w.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="计划数量">
          <ElInputNumber
            v-model="form.plan_qty"
            :min="0.0001"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="加工单价">
          <ElInputNumber
            v-model="form.process_unit_price"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="交期">
          <ElDatePicker v-model="form.due_date" type="date" class="w-full" />
        </ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="form.remark" /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="issueVisible"
      title="委外发料"
      width="440px"
      destroy-on-close
    >
      <ElForm label-width="90px">
        <ElFormItem label="物料" required>
          <ElSelect v-model="issueForm.material_id" filterable class="w-full">
            <ElOption
              v-for="m in materialOptions"
              :key="m.value"
              :label="m.label"
              :value="m.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="数量">
          <ElInputNumber
            v-model="issueForm.quantity"
            :min="0.0001"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="备注"
          ><ElInput v-model="issueForm.remark"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="issueVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitIssue">发料</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="receiveVisible"
      title="委外收货"
      width="440px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="合格数量">
          <ElInputNumber
            v-model="receiveForm.good_qty"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="不合格数量">
          <ElInputNumber
            v-model="receiveForm.scrap_qty"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="加工单价">
          <ElInputNumber
            v-model="receiveForm.process_unit_price"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="备注"
          ><ElInput v-model="receiveForm.remark"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="receiveVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitReceive">收货</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="lossVisible"
      title="委外损耗登记"
      width="440px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="损耗数量">
          <ElInputNumber
            v-model="lossForm.loss_qty"
            :min="0.0001"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="阈值%">
          <ElInputNumber
            v-model="lossForm.threshold_rate"
            :min="0"
            :precision="2"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="备注"
          ><ElInput v-model="lossForm.remark"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="lossVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitLoss">登记</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

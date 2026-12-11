<script lang="ts" setup>
import type { RfqDetail } from '#/api/core/erp-srm';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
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
  closeRfqApi,
  compareRfqQuotesApi,
  convertRfqApi,
  createRfqApi,
  getRfqDetailApi,
  getRfqListApi,
  recordRfqQuoteApi,
  sendRfqApi,
  voidRfqApi,
} from '#/api/core/erp-srm';
import { getAllGoodsApi, getAllSupplierApi, getAllWarehouseApi } from '#/api/core/erp-base';
import type { Goods, Supplier, Warehouse } from '#/api/core/erp-base';

defineOptions({ name: 'ErpSrmRfq' });

const STATUS_TAG: Record<string, string> = {
  draft: 'info',
  sent: 'primary',
  quoted: 'warning',
  closed: 'success',
  void: 'danger',
};
const STATUS_TEXT: Record<string, string> = {
  draft: '草稿',
  sent: '已发出',
  quoted: '已报价',
  closed: '已关闭',
  void: '已作废',
};

const rows = ref<RfqDetail[]>([]);
const total = ref(0);
const loading = ref(false);
const query = reactive({ page: 1, size: 20, status: '' });

const goodsList = ref<Goods[]>([]);
const warehouseList = ref<Warehouse[]>([]);
const supplierList = ref<Supplier[]>([]);

// 录报价
const quoteVisible = ref(false);
const quoteRfq = ref<RfqDetail | null>(null);
const quoteForm = reactive({
  line_id: '',
  supplier_id: '',
  price: 0,
  lead_time_days: null as null | number,
});

// 创建
const createVisible = ref(false);
const createForm = reactive({
  name: '',
  lines: [{ goods_id: '', quantity: 1 }] as { goods_id: string; quantity: number }[],
});

// 比价
const compareVisible = ref(false);
const compareRfq = ref<RfqDetail | null>(null);
const compareLines = ref<
  { line_id: string; goods_id: string; quantity: string; quotes: any[] }[]
>([]);
const selections = reactive<Record<string, string>>({});
const convertWarehouseId = ref('');

async function fetchRows() {
  loading.value = true;
  try {
    const res = await getRfqListApi({
      page: query.page,
      size: query.size,
      status: query.status || undefined,
    });
    rows.value = (res.items || []) as any;
    total.value = res.total || 0;
  } finally {
    loading.value = false;
  }
}

async function loadOptions() {
  try {
    goodsList.value = (await getAllGoodsApi()) || [];
  } catch {
    goodsList.value = [];
  }
  try {
    warehouseList.value = (await getAllWarehouseApi()) || [];
  } catch {
    warehouseList.value = [];
  }
  try {
    supplierList.value = (await getAllSupplierApi()) || [];
  } catch {
    supplierList.value = [];
  }
}

async function openQuote(row: RfqDetail) {
  const detail = await getRfqDetailApi(row.id);
  quoteRfq.value = detail;
  quoteForm.line_id = detail.lines[0]?.id || '';
  quoteForm.supplier_id = '';
  quoteForm.price = 0;
  quoteForm.lead_time_days = null;
  quoteVisible.value = true;
}

async function submitQuote() {
  const rfq = quoteRfq.value;
  if (!rfq || !quoteForm.line_id || !quoteForm.supplier_id || quoteForm.price <= 0) {
    ElMessage.warning('请完整填写行、供应商与单价');
    return;
  }
  await recordRfqQuoteApi(rfq.id, {
    line_id: quoteForm.line_id,
    supplier_id: quoteForm.supplier_id,
    price: String(quoteForm.price),
    lead_time_days: quoteForm.lead_time_days,
  });
  ElMessage.success('报价已登记（同供应商重复登记将覆盖）');
  quoteVisible.value = false;
  await fetchRows();
}

function openCreate() {
  createForm.name = '';
  createForm.lines = [{ goods_id: '', quantity: 1 }];
  createVisible.value = true;
}

function addLine() {
  createForm.lines.push({ goods_id: '', quantity: 1 });
}

async function submitCreate() {
  const lines = createForm.lines
    .filter((l) => l.goods_id)
    .map((l) => {
      const g = goodsList.value.find((x) => x.id === l.goods_id);
      return {
        goods_id: l.goods_id,
        unit_id: g?.unit_id || '',
        quantity: l.quantity,
      };
    });
  if (!lines.length) {
    ElMessage.warning('请至少选择一个物料');
    return;
  }
  await createRfqApi({ name: createForm.name || undefined, lines });
  ElMessage.success('询价单已创建');
  createVisible.value = false;
  await fetchRows();
}

async function onSend(row: RfqDetail) {
  await ElMessageBox.confirm(`发出询价单 ${row.number}？`, '确认');
  await sendRfqApi(row.id);
  ElMessage.success('已发出');
  await fetchRows();
}

async function onClose(row: RfqDetail) {
  await ElMessageBox.confirm(`关闭询价单 ${row.number}？关闭后不可再报价。`, '确认');
  await closeRfqApi(row.id);
  ElMessage.success('已关闭');
  await fetchRows();
}

async function onVoid(row: RfqDetail) {
  await ElMessageBox.confirm(`作废询价单 ${row.number}？`, '确认');
  await voidRfqApi(row.id);
  ElMessage.success('已作废');
  await fetchRows();
}

async function onCompare(row: RfqDetail) {
  compareRfq.value = row;
  const res = await compareRfqQuotesApi(row.id);
  compareLines.value = res.lines || [];
  selections.value = {};
  convertWarehouseId.value = warehouseList.value[0]?.id || '';
  compareVisible.value = true;
}

async function submitConvert() {
  const rfq = compareRfq.value;
  if (!rfq) return;
  const sel = Object.entries(selections.value).map(([line_id, supplier_id]) => ({
    line_id,
    supplier_id,
  }));
  if (!sel.length) {
    ElMessage.warning('请为询价行选中标供应商');
    return;
  }
  const res = await convertRfqApi(rfq.id, {
    warehouse_id: convertWarehouseId.value,
    selections: sel,
  });
  ElMessage.success(`已生成采购订单：${res.po_numbers.join('、')}`);
  compareVisible.value = false;
  await fetchRows();
}

onMounted(async () => {
  await loadOptions();
  await fetchRows();
});
</script>

<template>
  <Page title="询比价" description="RFQ 多供应商报价与加权比价（价格 60% / 交期 20% / 等级 20%），中选后一键转采购订单。">
    <div class="mb-3 flex items-center gap-2">
      <ElSelect v-model="query.status" clearable placeholder="状态" class="w-32" @change="fetchRows">
        <ElOption v-for="(t, k) in STATUS_TEXT" :key="k" :label="t" :value="k" />
      </ElSelect>
      <ElButton type="primary" @click="openCreate">新建询价</ElButton>
    </div>
    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="number" label="询价单号" width="150" />
      <ElTableColumn prop="name" label="主题" min-width="160" />
      <ElTableColumn label="状态" width="100">
        <template #default="{ row }">
          <ElTag :type="STATUS_TAG[row.status] || 'info'">{{ STATUS_TEXT[row.status] || row.status }}</ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="order_date" label="询价日期" width="120" />
      <ElTableColumn prop="converted_po_number" label="转单采购单号" min-width="160" />
      <ElTableColumn label="操作" width="260" fixed="right">
        <template #default="{ row }">
          <ElButton v-if="row.status === 'draft'" size="small" type="primary" @click="onSend(row)">发出</ElButton>
          <ElButton v-if="['sent', 'quoted'].includes(row.status)" size="small" @click="openQuote(row)">报价</ElButton>
          <ElButton v-if="['sent', 'quoted'].includes(row.status)" size="small" @click="onCompare(row)">比价/转单</ElButton>
          <ElButton v-if="['sent', 'quoted'].includes(row.status)" size="small" @click="onClose(row)">关闭</ElButton>
          <ElButton v-if="row.status !== 'closed'" size="small" type="danger" plain @click="onVoid(row)">作废</ElButton>
        </template>
      </ElTableColumn>
    </ElTable>
    <div class="mt-3 flex justify-end">
      <ElPagination
        v-model:current-page="query.page"
        v-model:page-size="query.size"
        layout="total, prev, pager, next"
        :total="total"
        @current-change="fetchRows"
      />
    </div>

    <ElDialog v-model="createVisible" title="新建询价单" width="640">
      <ElForm label-width="90px">
        <ElFormItem label="主题">
          <ElInput v-model="createForm.name" placeholder="询价主题（选填）" />
        </ElFormItem>
        <ElFormItem v-for="(l, i) in createForm.lines" :key="i" :label="`物料 ${i + 1}`">
          <div class="flex w-full gap-2">
            <ElSelect v-model="l.goods_id" filterable placeholder="选择物料" class="flex-1">
              <ElOption
                v-for="g in goodsList"
                :key="g.id"
                :label="`${g.number} ${g.name}`"
                :value="g.id"
              />
            </ElSelect>
            <ElInputNumber v-model="l.quantity" :min="0.0001" :precision="4" />
            <ElButton @click="createForm.lines.splice(i, 1)">删</ElButton>
          </div>
        </ElFormItem>
        <ElFormItem label="">
          <ElButton @click="addLine">+ 加一行</ElButton>
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">创建</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="quoteVisible" :title="`录报价 · ${quoteRfq?.number || ''}`" width="520">
      <ElForm label-width="90px">
        <ElFormItem label="询价行">
          <ElSelect v-model="quoteForm.line_id" placeholder="选择物料行" class="w-full">
            <ElOption
              v-for="l in quoteRfq?.lines || []"
              :key="l.id"
              :label="`${l.goods_name} × ${l.quantity}`"
              :value="l.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="供应商">
          <ElSelect v-model="quoteForm.supplier_id" filterable placeholder="选择供应商" class="w-full">
            <ElOption
              v-for="s in supplierList"
              :key="s.id"
              :label="`${s.number} ${s.name}`"
              :value="s.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="含税单价">
          <ElInputNumber v-model="quoteForm.price" :min="0.01" :precision="2" />
        </ElFormItem>
        <ElFormItem label="交期(天)">
          <ElInputNumber v-model="quoteForm.lead_time_days" :min="1" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="quoteVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitQuote">登记</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="compareVisible" :title="`比价 · ${compareRfq?.number || ''}`" width="860">
      <ElTable :data="compareLines" border>
        <ElTableColumn label="物料数量" width="110">
          <template #default="{ row }">
            {{ goodsList.find((g) => g.id === row.goods_id)?.name }} × {{ row.quantity }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="中选供应商报价（按加权分排序）">
          <template #default="{ row }">
            <div v-for="q in row.quotes" :key="q.supplier_id" class="mb-1 flex items-center gap-2">
              <el-radio
                v-model="selections[row.line_id]"
                :value="q.supplier_id"
                :label="q.supplier_id"
              >
                {{ q.supplier_name }}（{{ q.supplier_grade || '未评级' }}）
              </el-radio>
              <span>￥{{ q.price }}</span>
              <span v-if="q.lead_time_days">交期 {{ q.lead_time_days }} 天</span>
              <ElTag size="small" type="success">分 {{ q.score }}</ElTag>
            </div>
            <div v-if="!row.quotes.length" class="text-gray-400">暂无报价</div>
          </template>
        </ElTableColumn>
      </ElTable>
      <div class="mt-3 flex items-center gap-2">
        <span>入库仓库：</span>
        <ElSelect v-model="convertWarehouseId" class="w-56">
          <ElOption v-for="w in warehouseList" :key="w.id" :label="w.name" :value="w.id" />
        </ElSelect>
        <ElButton type="primary" @click="submitConvert">转采购订单</ElButton>
      </div>
    </ElDialog>
  </Page>
</template>

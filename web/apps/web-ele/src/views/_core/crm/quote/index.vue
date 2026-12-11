<script lang="ts" setup>
import type { CrmQuote, CrmQuoteCreateInput, CrmQuoteLineInput } from '#/api/core/crm';
import type { GoodsListItem } from '#/api/core/goods';
import type { Warehouse } from '#/api/core/erp-base';

import { computed, onMounted, reactive, ref } from 'vue';
import { useRoute } from 'vue-router';

import { Page } from '@vben/common-ui';
import { Plus, Search } from '@vben/icons';

import {
  ElButton,
  ElCard,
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
  ElTag,
} from 'element-plus';

import {
  acceptCrmQuoteApi,
  cancelCrmQuoteApi,
  convertCrmQuoteApi,
  createCrmQuoteApi,
  getCrmOpportunityListApi,
  getCrmQuoteDetailApi,
  getCrmQuoteListApi,
  sendCrmQuoteApi,
  updateCrmQuoteApi,
  type CrmOpportunity,
} from '#/api/core/crm';
import { getAllWarehouseApi } from '#/api/core/erp-base';
import { getGoodsListApi } from '#/api/core/goods';

import CrmClientSelect from '../components/crm-client-select.vue';

defineOptions({ name: 'CrmQuote' });

const STATUS_LABELS: Record<string, string> = {
  draft: '草稿',
  sent: '已发出',
  accepted: '已接受',
  rejected: '已拒绝',
  expired: '已过期',
  cancelled: '已作废',
};

const route = useRoute();
const list = ref<CrmQuote[]>([]);
const loading = ref(false);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);
const keyword = ref('');
const statusFilter = ref<string>();

const dialogVisible = ref(false);
const saving = ref(false);
const editingId = ref<string | null>(null);
const goodsOptions = ref<GoodsListItem[]>([]);
const warehouses = ref<Warehouse[]>([]);
const opportunityOptions = ref<CrmOpportunity[]>([]);
const opportunityLoading = ref(false);

const form = reactive({
  name: '',
  client_id: '',
  opportunity_id: '',
  valid_until: '',
  contact_name: '',
  contact_phone: '',
  remark: '',
  lines: [] as CrmQuoteLineInput[],
});

const convertVisible = ref(false);
const converting = ref<CrmQuote | null>(null);
const warehouseId = ref('');
const convertingSave = ref(false);

const amountPreview = computed(() =>
  form.lines.reduce((sum, line) => {
    const qty = Number(line.quantity || 0);
    const price = Number(line.price || 0);
    const discount = Number(line.discount_rate || 0) / 100;
    const tax = Number(line.tax_rate || 0) / 100;
    const base = qty * price;
    const after = base * (1 - discount);
    return sum + after * (1 + tax);
  }, 0),
);

async function fetchList() {
  try {
    loading.value = true;
    const res = await getCrmQuoteListApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      keyword: keyword.value.trim() || undefined,
      status: statusFilter.value,
      opportunity_id: (route.query.opportunity_id as string) || undefined,
      client_id: (route.query.client_id as string) || undefined,
    });
    list.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载报价失败');
  } finally {
    loading.value = false;
  }
}

async function ensureOptions() {
  if (!goodsOptions.value.length) {
    const res = await getGoodsListApi({ page: 1, pageSize: 200, is_active: true });
    goodsOptions.value = res.items || [];
  }
  if (!warehouses.value.length) {
    warehouses.value = (await getAllWarehouseApi()) || [];
  }
}

async function loadOpportunities(clientId?: string) {
  try {
    opportunityLoading.value = true;
    const res = await getCrmOpportunityListApi({
      page: 1,
      pageSize: 200,
      status: 'open',
      client_id: clientId || undefined,
    });
    opportunityOptions.value = res.items || [];
  } catch {
    opportunityOptions.value = [];
  } finally {
    opportunityLoading.value = false;
  }
}

async function onClientChange(clientId: string) {
  form.client_id = clientId || '';
  // 换客户后清空不匹配的商机
  if (form.opportunity_id) {
    const current = opportunityOptions.value.find((o) => o.id === form.opportunity_id);
    if (current && clientId && current.client_id && String(current.client_id) !== String(clientId)) {
      form.opportunity_id = '';
    }
  }
  await loadOpportunities(clientId || undefined);
}

function onOpportunityChange(opportunityId: string) {
  form.opportunity_id = opportunityId || '';
  const opp = opportunityOptions.value.find((o) => o.id === opportunityId);
  if (!opp) return;
  if (opp.client_id && !form.client_id) {
    form.client_id = String(opp.client_id);
  }
  if (!form.name.trim() && opp.name) {
    form.name = `${opp.name} 报价`;
  }
}

function opportunityLabel(o: CrmOpportunity) {
  const amount = Number(o.amount || 0).toLocaleString('zh-CN', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  });
  const stage = o.stage_name || o.status || '';
  return `${o.name}${o.client_name ? ` · ${o.client_name}` : ''}${stage ? ` · ${stage}` : ''} · ¥${amount}`;
}

function blankLine(): CrmQuoteLineInput {
  return { goods_id: '', quantity: 1, price: 0, discount_rate: 0, tax_rate: 0 };
}

function openCreate() {
  editingId.value = null;
  Object.assign(form, {
    name: '',
    client_id: (route.query.client_id as string) || '',
    opportunity_id: (route.query.opportunity_id as string) || '',
    valid_until: '',
    contact_name: '',
    contact_phone: '',
    remark: '',
    lines: [blankLine()],
  });
  dialogVisible.value = true;
  void ensureOptions();
  void loadOpportunities(form.client_id || undefined);
}

async function openEdit(row: CrmQuote) {
  if (row.status !== 'draft') {
    ElMessage.warning('仅草稿可编辑');
    return;
  }
  const detail = await getCrmQuoteDetailApi(row.id);
  editingId.value = row.id;
  Object.assign(form, {
    name: detail.name,
    client_id: detail.client_id || '',
    opportunity_id: detail.opportunity_id || '',
    valid_until: detail.valid_until || '',
    contact_name: detail.contact_name || '',
    contact_phone: detail.contact_phone || '',
    remark: detail.remark || '',
    lines: (detail.lines || []).map((line) => ({
      goods_id: line.goods_id || '',
      unit_id: line.unit_id || undefined,
      goods_name: line.goods_name,
      quantity: Number(line.quantity || 0),
      price: Number(line.price || 0),
      discount_rate: Number(line.discount_rate || 0),
      tax_rate: Number(line.tax_rate || 0),
      remark: line.remark || undefined,
    })),
  });
  if (!form.lines.length) form.lines = [blankLine()];
  dialogVisible.value = true;
  void ensureOptions();
  void loadOpportunities(form.client_id || undefined);
}

function onGoodsChange(line: CrmQuoteLineInput, goodsId: string) {
  const goods = goodsOptions.value.find((g) => g.id === goodsId);
  if (!goods) return;
  line.goods_name = goods.name;
  line.unit_id = goods.unit_id || undefined;
  if (!line.price) line.price = Number(goods.retail_price || 0);
}

async function handleSave() {
  if (!form.client_id) {
    ElMessage.warning('请选择客户');
    return;
  }
  if (!form.name.trim()) {
    ElMessage.warning('请填写报价标题');
    return;
  }
  const lines = form.lines.filter((l) => l.goods_id && Number(l.quantity) > 0);
  if (!lines.length) {
    ElMessage.warning('至少一行有效明细');
    return;
  }
  const payload: CrmQuoteCreateInput = {
    name: form.name.trim(),
    client_id: form.client_id,
    opportunity_id: form.opportunity_id || undefined,
    valid_until: form.valid_until || undefined,
    contact_name: form.contact_name || undefined,
    contact_phone: form.contact_phone || undefined,
    remark: form.remark || undefined,
    lines,
  };
  try {
    saving.value = true;
    if (editingId.value) {
      await updateCrmQuoteApi(editingId.value, payload);
      ElMessage.success('已更新');
    } else {
      await createCrmQuoteApi(payload);
      ElMessage.success('已创建');
    }
    dialogVisible.value = false;
    await fetchList();
  } catch {
    ElMessage.error('保存失败');
  } finally {
    saving.value = false;
  }
}

async function handleSend(row: CrmQuote) {
  try {
    await sendCrmQuoteApi(row.id);
    ElMessage.success('已发出');
    await fetchList();
  } catch {
    ElMessage.error('发出失败');
  }
}

async function handleAccept(row: CrmQuote) {
  try {
    await acceptCrmQuoteApi(row.id);
    ElMessage.success('已接受');
    await fetchList();
  } catch {
    ElMessage.error('接受失败');
  }
}

async function handleCancel(row: CrmQuote) {
  try {
    await cancelCrmQuoteApi(row.id);
    ElMessage.success('已作废');
    await fetchList();
  } catch {
    ElMessage.error('作废失败');
  }
}

function openConvert(row: CrmQuote) {
  converting.value = row;
  warehouseId.value = warehouses.value[0]?.id || '';
  convertVisible.value = true;
  void ensureOptions();
}

async function handleConvert() {
  if (!converting.value || !warehouseId.value) {
    ElMessage.warning('请选择出库仓库');
    return;
  }
  try {
    convertingSave.value = true;
    const result = await convertCrmQuoteApi(converting.value.id, warehouseId.value);
    ElMessage.success(`已转销售单 ${result.sales_order_number || ''}`);
    convertVisible.value = false;
    await fetchList();
  } catch {
    ElMessage.error('转单失败');
  } finally {
    convertingSave.value = false;
  }
}

function money(v?: number | string | null) {
  const n = Number(v || 0);
  return n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

onMounted(fetchList);
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElSelect
          v-model="statusFilter"
          clearable
          placeholder="状态"
          style="width: 130px"
          @change="fetchList"
        >
          <ElOption
            v-for="(label, value) in STATUS_LABELS"
            :key="value"
            :label="label"
            :value="value"
          />
        </ElSelect>
        <ElInput
          v-model="keyword"
          clearable
          placeholder="单号 / 标题 / 客户"
          style="width: 220px"
          :prefix-icon="Search"
          @keyup.enter="fetchList"
        />
        <ElButton type="primary" @click="fetchList">查询</ElButton>
        <ElButton :icon="Plus" type="primary" @click="openCreate">新建报价</ElButton>
      </div>

      <ElTable v-loading="loading" :data="list" stripe>
        <ElTableColumn prop="quote_no" label="单号" width="120" />
        <ElTableColumn prop="name" label="标题" min-width="160" />
        <ElTableColumn prop="client_name" label="客户" min-width="120" />
        <ElTableColumn prop="opportunity_name" label="商机" min-width="140" />
        <ElTableColumn label="金额" width="120" align="right">
          <template #default="{ row }">¥{{ money(row.amount) }}</template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="90" align="center">
          <template #default="{ row }">
            <ElTag>{{ STATUS_LABELS[row.status] || row.status }}</ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="valid_until" label="有效期" width="110" />
        <ElTableColumn label="销售单" min-width="120">
          <template #default="{ row }">
            {{ row.sales_order_number || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="280" fixed="right">
          <template #default="{ row }">
            <ElButton v-if="row.status === 'draft'" link type="primary" @click="openEdit(row)">
              编辑
            </ElButton>
            <ElButton v-if="row.status === 'draft'" link type="primary" @click="handleSend(row)">
              发出
            </ElButton>
            <ElButton
              v-if="row.status === 'draft' || row.status === 'sent'"
              link
              type="success"
              @click="handleAccept(row)"
            >
              接受
            </ElButton>
            <ElButton
              v-if="!row.sales_order_id && ['draft', 'sent', 'accepted'].includes(row.status)"
              link
              type="warning"
              @click="openConvert(row)"
            >
              转销售单
            </ElButton>
            <ElButton
              v-if="!row.sales_order_id && !['cancelled', 'expired'].includes(row.status)"
              link
              type="danger"
              @click="handleCancel(row)"
            >
              作废
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="mt-4 flex justify-end">
        <el-pagination
          :current-page="currentPage"
          :page-size="pageSize"
          :total="total"
          background
          layout="total, prev, pager, next"
          @current-change="
            (p: number) => {
              currentPage = p;
              fetchList();
            }
          "
        />
      </div>
    </ElCard>

    <ElDialog
      v-model="dialogVisible"
      :title="editingId ? '编辑报价' : '新建报价'"
      width="860px"
      destroy-on-close
    >
      <ElForm label-width="90px">
        <div class="grid grid-cols-2 gap-x-4">
          <ElFormItem label="标题" required>
            <ElInput v-model="form.name" />
          </ElFormItem>
          <ElFormItem label="客户" required>
            <CrmClientSelect
              v-model="form.client_id"
              :disabled="!!editingId"
              @update:model-value="onClientChange"
            />
          </ElFormItem>
          <ElFormItem label="关联商机">
            <ElSelect
              v-model="form.opportunity_id"
              clearable
              filterable
              :loading="opportunityLoading"
              placeholder="请选择进行中的商机"
              style="width: 100%"
              @change="onOpportunityChange"
            >
              <ElOption
                v-for="o in opportunityOptions"
                :key="o.id"
                :label="opportunityLabel(o)"
                :value="o.id"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="有效期">
            <ElInput v-model="form.valid_until" placeholder="YYYY-MM-DD" />
          </ElFormItem>
          <ElFormItem label="联系人">
            <ElInput v-model="form.contact_name" />
          </ElFormItem>
          <ElFormItem label="电话">
            <ElInput v-model="form.contact_phone" />
          </ElFormItem>
        </div>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" :rows="2" />
        </ElFormItem>
        <div class="mb-2 flex items-center justify-between">
          <span class="font-medium">明细</span>
          <span class="text-sm text-gray-500">预估金额 ¥{{ money(amountPreview) }}</span>
          <ElButton link type="primary" @click="form.lines.push(blankLine())">加一行</ElButton>
        </div>
        <ElTable :data="form.lines" size="small">
          <ElTableColumn label="商品" min-width="180">
            <template #default="{ row }">
              <ElSelect
                v-model="row.goods_id"
                filterable
                style="width: 100%"
                @change="(id: string) => onGoodsChange(row, id)"
              >
                <ElOption
                  v-for="g in goodsOptions"
                  :key="g.id"
                  :label="`${g.number} ${g.name}`"
                  :value="g.id"
                />
              </ElSelect>
            </template>
          </ElTableColumn>
          <ElTableColumn label="数量" width="110">
            <template #default="{ row }">
              <ElInputNumber v-model="row.quantity" :min="0.0001" :precision="2" />
            </template>
          </ElTableColumn>
          <ElTableColumn label="单价" width="120">
            <template #default="{ row }">
              <ElInputNumber v-model="row.price" :min="0" :precision="2" />
            </template>
          </ElTableColumn>
          <ElTableColumn label="折扣%" width="100">
            <template #default="{ row }">
              <ElInputNumber v-model="row.discount_rate" :min="0" :max="100" :precision="2" />
            </template>
          </ElTableColumn>
          <ElTableColumn label="" width="70">
            <template #default="{ $index }">
              <ElButton link type="danger" @click="form.lines.splice($index, 1)">删</ElButton>
            </template>
          </ElTableColumn>
        </ElTable>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleSave">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="convertVisible" title="转销售单" width="420px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="出库仓库" required>
          <ElSelect v-model="warehouseId" style="width: 100%">
            <ElOption v-for="w in warehouses" :key="w.id" :label="w.name" :value="w.id" />
          </ElSelect>
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="convertVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="convertingSave" @click="handleConvert">确认转单</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

<script lang="ts" setup>
import type { OpenItem, ReceivablePayableItem } from '#/api/core/finance';
import type { WriteOffRecord } from '#/api/core/erp-writeoff';

import { computed, onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElDatePicker,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElTabPane,
  ElTable,
  ElTableColumn,
  ElTabs,
  ElTag,
} from 'element-plus';

import { getAllClientApi } from '#/api/core/erp-base';
import {
  applyAdvanceApi,
  downloadStatementApi,
  getAdvancesApi,
  getWriteOffsApi,
  triggerBlobDownload,
} from '#/api/core/erp-writeoff';
import {
  getClientReceivableApi,
  getOpenItemsApi,
} from '#/api/core/finance';
import { getReceivableAgingApi } from '#/api/core/report';
import {
  resolveReceiptRoute,
  setReceiptWriteOffPrefill,
} from '#/utils/erp-writeoff';

defineOptions({ name: 'ClientReceivableList' });

type OptionItem = { label: string; value: string };

const router = useRouter();
const loading = ref(false);
const clientId = ref('');
const clientOptions = ref<OptionItem[]>([]);
const rows = ref<ReceivablePayableItem[]>([]);
const openItems = ref<OpenItem[]>([]);
const writeOffs = ref<WriteOffRecord[]>([]);
const agingRows = ref<any[]>([]);
const tab = ref('partners');
const woLoading = ref(false);

const applyVisible = ref(false);
const applyForm = reactive({
  client_id: '',
  apply_date: new Date().toISOString().slice(0, 10),
  advance_id: '',
  target_type: 'sales_out',
  target_id: '',
  amount: 0,
});
const advanceOptions = ref<any[]>([]);
const applyTargets = ref<OpenItem[]>([]);

const summary = computed(() => {
  return rows.value.reduce(
    (acc, item) => {
      acc.arrears += Number(item.arrears_amount || 0);
      acc.advance += Number(item.advance_amount || 0);
      acc.docOpen += Number(item.document_open_amount || 0);
      acc.opening += Number(item.opening_open_amount || 0);
      acc.overdue += Number(item.overdue_count || 0);
      acc.count += item.has_arrears ? 1 : 0;
      return acc;
    },
    { arrears: 0, advance: 0, docOpen: 0, opening: 0, overdue: 0, count: 0 },
  );
});

function money(v?: number) {
  return Number(v || 0).toFixed(2);
}

function itemTypeLabel(t?: string) {
  return (
    {
      sales_out: '销售出库',
      opening: '期初往来',
      advance_receipt: '预收',
      purchase_in: '采购入库',
      advance_payment: '预付',
    } as Record<string, string>
  )[t || ''] || t || '-';
}

async function loadClientOptions() {
  const clients = await getAllClientApi();
  clientOptions.value = clients.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
}

async function loadData() {
  loading.value = true;
  try {
    rows.value = await getClientReceivableApi(clientId.value || undefined);
    openItems.value = await getOpenItemsApi({
      direction: 'receivable',
      client_id: clientId.value || undefined,
      include_advance: true,
    });
    await loadWriteOffs();
    if (tab.value === 'aging') {
      await loadAging();
    }
  } catch {
    ElMessage.error('加载客户应收数据失败');
  } finally {
    loading.value = false;
  }
}

async function loadWriteOffs() {
  woLoading.value = true;
  try {
    writeOffs.value = await getWriteOffsApi({
      direction: 'receivable',
      client_id: clientId.value || undefined,
      status: 'confirmed',
    });
  } catch {
    writeOffs.value = [];
  } finally {
    woLoading.value = false;
  }
}

async function loadAging() {
  try {
    agingRows.value = await getReceivableAgingApi({
      partner_id: clientId.value || undefined,
      only_with_balance: true,
    } as any);
  } catch {
    agingRows.value = [];
  }
}

function resetSearch() {
  clientId.value = '';
  loadData();
}

function gotoReceipt(row: ReceivablePayableItem | OpenItem, preferOut?: OpenItem) {
  const pid = (row as any).partner_id;
  if (!pid) {
    ElMessage.warning('请先选择客户');
    return;
  }
  const item = preferOut || (row as OpenItem);
  const settleType =
    item?.item_type === 'opening'
      ? 'opening'
      : item?.item_type === 'sales_out'
        ? 'sales_out'
        : undefined;
  setReceiptWriteOffPrefill({
    clientId: pid,
    amount: Number(
      (preferOut || (row as any)).open_amount || (row as any).arrears_amount || 0,
    ),
    remark: '客户应收核销',
    salesOutId: preferOut?.item_type === 'sales_out' ? preferOut.item_id : undefined,
    settleType: settleType as any,
  });
  void router.push(resolveReceiptRoute(router));
}

async function openApply(row?: ReceivablePayableItem) {
  applyForm.client_id = row?.partner_id || clientId.value || '';
  if (!applyForm.client_id) {
    ElMessage.warning('请先选择客户');
    return;
  }
  applyForm.apply_date = new Date().toISOString().slice(0, 10);
  applyForm.amount = 0;
  applyForm.target_id = '';
  applyForm.advance_id = '';
  advanceOptions.value = await getAdvancesApi({
    direction: 'receivable',
    client_id: applyForm.client_id,
  });
  applyTargets.value = (
    await getOpenItemsApi({
      direction: 'receivable',
      client_id: applyForm.client_id,
      include_advance: false,
    })
  ).filter((i) => i.item_type === 'sales_out' || i.item_type === 'opening');
  if (!advanceOptions.value.length) {
    ElMessage.warning('该客户无预收余额可冲抵');
    return;
  }
  applyVisible.value = true;
}

async function submitApply() {
  if (!applyForm.target_id || !applyForm.amount) {
    ElMessage.warning('请选择冲抵目标并填写金额');
    return;
  }
  try {
    await applyAdvanceApi({
      direction: 'receivable',
      apply_date: applyForm.apply_date,
      client_id: applyForm.client_id,
      advance_id: applyForm.advance_id || undefined,
      applications: [
        {
          target_type: applyForm.target_type,
          target_id: applyForm.target_id,
          amount: applyForm.amount,
        },
      ],
    });
    ElMessage.success('预收冲应收成功');
    applyVisible.value = false;
    await loadData();
  } catch (e) {
    console.error(e);
  }
}

async function exportStatement(row: ReceivablePayableItem) {
  try {
    const blob = await downloadStatementApi({
      direction: 'receivable',
      partner_id: row.partner_id,
    });
    triggerBlobDownload(
      blob,
      `应收对账-${row.partner_name || row.partner_id}.csv`,
    );
  } catch {
    ElMessage.error('对账单导出失败');
  }
}

async function onTabChange(name: string | number) {
  if (name === 'aging') await loadAging();
}

onMounted(async () => {
  await loadClientOptions();
  await loadData();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" class="mb-4">
      <ElForm inline>
        <ElFormItem label="客户">
          <ElSelect v-model="clientId" placeholder="全部客户" clearable filterable style="width: 220px">
            <ElOption
              v-for="item in clientOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem>
          <ElButton type="primary" @click="loadData">查询</ElButton>
          <ElButton @click="resetSearch">重置</ElButton>
        </ElFormItem>
      </ElForm>
    </ElCard>

    <div class="mb-4 grid grid-cols-2 gap-4 md:grid-cols-5">
      <ElCard shadow="never">
        <div class="text-sm text-gray-500">净应收</div>
        <div class="mt-2 text-2xl font-semibold">{{ money(summary.arrears) }}</div>
      </ElCard>
      <ElCard shadow="never">
        <div class="text-sm text-gray-500">出库未收</div>
        <div class="mt-2 text-2xl font-semibold">{{ money(summary.docOpen) }}</div>
      </ElCard>
      <ElCard shadow="never">
        <div class="text-sm text-gray-500">期初未核</div>
        <div class="mt-2 text-2xl font-semibold">{{ money(summary.opening) }}</div>
      </ElCard>
      <ElCard shadow="never">
        <div class="text-sm text-gray-500">预收余额</div>
        <div class="mt-2 text-2xl font-semibold">{{ money(summary.advance) }}</div>
      </ElCard>
      <ElCard shadow="never">
        <div class="text-sm text-gray-500">逾期笔数(>30天)</div>
        <div class="mt-2 text-2xl font-semibold">{{ summary.overdue }}</div>
      </ElCard>
    </div>

    <ElCard shadow="never">
      <ElTabs v-model="tab" @tab-change="onTabChange">
        <ElTabPane label="客商余额" name="partners">
          <ElTable :data="rows" v-loading="loading" border>
            <ElTableColumn prop="partner_number" label="客户编号" min-width="110" />
            <ElTableColumn prop="partner_name" label="客户名称" min-width="140" />
            <ElTableColumn label="出库未收" min-width="110" align="right">
              <template #default="{ row }">{{ money(row.document_open_amount) }}</template>
            </ElTableColumn>
            <ElTableColumn label="期初未核" min-width="110" align="right">
              <template #default="{ row }">{{ money(row.opening_open_amount) }}</template>
            </ElTableColumn>
            <ElTableColumn label="预收" min-width="100" align="right">
              <template #default="{ row }">{{ money(row.advance_amount) }}</template>
            </ElTableColumn>
            <ElTableColumn label="净应收" min-width="110" align="right">
              <template #default="{ row }">{{ money(row.arrears_amount) }}</template>
            </ElTableColumn>
            <ElTableColumn label="状态" width="90" align="center">
              <template #default="{ row }">
                <ElTag :type="row.has_arrears ? 'danger' : 'success'" size="small">
                  {{ row.has_arrears ? '有欠款' : '已结清' }}
                </ElTag>
              </template>
            </ElTableColumn>
            <ElTableColumn label="操作" width="260" fixed="right">
              <template #default="{ row }">
                <ElButton link type="primary" @click="gotoReceipt(row)">收款</ElButton>
                <ElButton
                  v-if="Number(row.advance_amount || 0) > 0"
                  link
                  type="warning"
                  @click="openApply(row)"
                >
                  预收冲抵
                </ElButton>
                <ElButton link @click="exportStatement(row)">对账单</ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="未结明细" name="open">
          <ElTable :data="openItems" v-loading="loading" border>
            <ElTableColumn label="类型" min-width="100">
              <template #default="{ row }">{{ itemTypeLabel(row.item_type) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="number" label="单号" min-width="140" />
            <ElTableColumn prop="partner_name" label="客户" min-width="120" />
            <ElTableColumn prop="biz_date" label="日期" min-width="110" />
            <ElTableColumn label="未结" min-width="100" align="right">
              <template #default="{ row }">{{ money(row.open_amount) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="age_days" label="账龄天" width="90" align="center" />
            <ElTableColumn label="操作" width="120" fixed="right">
              <template #default="{ row }">
                <ElButton
                  v-if="row.item_type === 'sales_out' || row.item_type === 'opening'"
                  link
                  type="primary"
                  @click="gotoReceipt(row, row)"
                >
                  收款
                </ElButton>
                <span v-else class="text-gray-400">预收池</span>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="账龄" name="aging">
          <ElTable :data="agingRows" border>
            <ElTableColumn prop="partner_name" label="客户" min-width="140" />
            <ElTableColumn label="期初" min-width="100" align="right">
              <template #default="{ row }">{{ money(row.opening_amount) }}</template>
            </ElTableColumn>
            <ElTableColumn label="0-30" min-width="90" align="right">
              <template #default="{ row }">{{ money(row.within_30) }}</template>
            </ElTableColumn>
            <ElTableColumn label="31-60" min-width="90" align="right">
              <template #default="{ row }">{{ money(row.within_60) }}</template>
            </ElTableColumn>
            <ElTableColumn label="61-90" min-width="90" align="right">
              <template #default="{ row }">{{ money(row.within_90) }}</template>
            </ElTableColumn>
            <ElTableColumn label="90+" min-width="90" align="right">
              <template #default="{ row }">{{ money(row.over_90) }}</template>
            </ElTableColumn>
            <ElTableColumn label="预收" min-width="90" align="right">
              <template #default="{ row }">{{ money(row.advance_amount) }}</template>
            </ElTableColumn>
            <ElTableColumn label="净额" min-width="100" align="right">
              <template #default="{ row }">{{ money(row.net_amount) }}</template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="核销记录" name="writeoff">
          <ElTable v-loading="woLoading" :data="writeOffs" border>
            <ElTableColumn prop="number" label="核销单号" min-width="130" />
            <ElTableColumn prop="writeoff_date" label="日期" min-width="110" />
            <ElTableColumn prop="target_type_display" label="类型" min-width="100" />
            <ElTableColumn prop="target_number" label="单号" min-width="140" />
            <ElTableColumn label="金额" min-width="100" align="right">
              <template #default="{ row }">{{ money(row.amount) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="remark" label="备注" min-width="140" />
          </ElTable>
        </ElTabPane>
      </ElTabs>
    </ElCard>

    <ElDialog v-model="applyVisible" title="预收冲应收" width="520px">
      <ElForm label-width="96px">
        <ElFormItem label="冲抵日期">
          <ElDatePicker v-model="applyForm.apply_date" value-format="YYYY-MM-DD" class="w-full" />
        </ElFormItem>
        <ElFormItem label="预收来源">
          <ElSelect v-model="applyForm.advance_id" clearable placeholder="默认按日期先进先出" class="w-full">
            <ElOption
              v-for="a in advanceOptions"
              :key="a.id"
              :label="`${a.number} / 余额 ${money(a.open_amount)}`"
              :value="a.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="冲抵目标">
          <ElSelect
            v-model="applyForm.target_id"
            class="w-full"
            filterable
            @change="(id: string) => {
              const hit = applyTargets.find((t) => t.item_id === id);
              applyForm.target_type = hit?.item_type || 'sales_out';
              applyForm.amount = Number(hit?.open_amount || 0);
            }"
          >
            <ElOption
              v-for="t in applyTargets"
              :key="t.item_id"
              :label="`${itemTypeLabel(t.item_type)} ${t.number} / 未结 ${money(t.open_amount)}`"
              :value="t.item_id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="冲抵金额">
          <ElInputNumber v-model="applyForm.amount" :min="0" :precision="2" class="w-full" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="applyVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitApply">确认冲抵</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

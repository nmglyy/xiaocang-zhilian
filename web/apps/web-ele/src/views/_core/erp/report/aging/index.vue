<script lang="ts" setup>
import type { AgingDocument, AgingPartner, AgingSummary } from '#/api/core/report';

import { computed, onMounted, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElDatePicker,
  ElDialog,
  ElMessage,
  ElOption,
  ElSelect,
  ElStatistic,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTabPane,
  ElTabs,
  ElTag,
} from 'element-plus';

import {
  type OverdueAlertPreview,
  exportAgingApi,
  getOverdueAlertPreviewApi,
  getPayableAgingApi,
  getPayableAgingDetailsApi,
  getPayableAgingSummaryApi,
  getReceivableAgingApi,
  getReceivableAgingDetailsApi,
  getReceivableAgingSummaryApi,
} from '#/api/core/report';
import { getAllClientApi, getAllSupplierApi } from '#/api/core/erp-base';
import { triggerBlobDownload } from '#/api/core/erp-writeoff';
import {
  resolvePaymentRoute,
  resolveReceiptRoute,
  setPaymentWriteOffPrefill,
  setReceiptWriteOffPrefill,
} from '#/utils/erp-writeoff';

defineOptions({ name: 'AgingReport' });

const router = useRouter();

type OptionItem = { label: string; value: string };
type AgingTab = 'receivable' | 'payable';

const BUCKET_OPTIONS = [
  { label: '全部区间', value: '' },
  { label: '期初欠款', value: 'opening' },
  { label: '0-30天', value: 'within_30' },
  { label: '31-60天', value: 'within_60' },
  { label: '61-90天', value: 'within_90' },
  { label: '90天以上', value: 'over_90' },
];

const activeTab = ref<AgingTab>('receivable');
const loading = ref(false);
const asOfDate = ref<Date>(new Date());
const partnerId = ref('');
const onlyWithBalance = ref(true);
const clientOptions = ref<OptionItem[]>([]);
const supplierOptions = ref<OptionItem[]>([]);
const rows = ref<AgingPartner[]>([]);
const summary = ref<AgingSummary>({
  partner_count: 0,
  opening_amount: 0,
  within_30: 0,
  within_60: 0,
  within_90: 0,
  over_90: 0,
  total_amount: 0,
  advance_amount: 0,
  net_amount: 0,
});

const detailVisible = ref(false);
const detailLoading = ref(false);
const detailRows = ref<AgingDocument[]>([]);
const detailPartner = ref<AgingPartner | null>(null);
const detailBucket = ref('');

// S43：逾期预警推送预览（只读，不实际发消息）
const overdueVisible = ref(false);
const overdueLoading = ref(false);
const overdueDays = ref(30);
const overduePreview = ref<null | OverdueAlertPreview>(null);

async function openOverduePreview() {
  overdueVisible.value = true;
  overdueLoading.value = true;
  try {
    overduePreview.value = await getOverdueAlertPreviewApi(overdueDays.value);
  } catch {
    ElMessage.error('获取预览失败');
  } finally {
    overdueLoading.value = false;
  }
}

const partnerOptions = computed(() =>
  activeTab.value === 'receivable' ? clientOptions.value : supplierOptions.value,
);

const partnerLabel = computed(() =>
  activeTab.value === 'receivable' ? '客户' : '供应商',
);

const detailTitle = computed(() => {
  const name = detailPartner.value?.partner_name || '';
  const kind = activeTab.value === 'receivable' ? '应收' : '应付';
  return `${name} · ${kind}账龄明细`;
});

function formatDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function money(value: number | string | undefined) {
  const n = Number(value || 0);
  return Number.isFinite(n) ? n.toFixed(2) : '0.00';
}

function statusText(status?: string) {
  const map: Record<string, string> = {
    draft: '草稿',
    pending: '待审核',
    approved: '已审核',
    processing: '进行中',
    completed: '已完成',
    cancelled: '已取消',
  };
  return status ? map[status] || status : '-';
}

async function loadPartnerOptions() {
  try {
    const [clients, suppliers] = await Promise.all([
      getAllClientApi(),
      getAllSupplierApi(),
    ]);
    clientOptions.value = clients.map((item: any) => ({
      label: item.name,
      value: item.id,
    }));
    supplierOptions.value = suppliers.map((item: any) => ({
      label: item.name,
      value: item.id,
    }));
  } catch (error) {
    console.error('加载往来单位失败', error);
  }
}

// 导出必须与列表同口径：同一个 params 构造器，避免两处各自拼参数后漂移
function buildQueryParams() {
  return {
    as_of_date: formatDate(asOfDate.value),
    partner_id: partnerId.value || undefined,
    only_with_balance: onlyWithBalance.value,
  };
}

const exporting = ref(false);

async function exportAging() {
  exporting.value = true;
  try {
    const blob = await exportAgingApi(
      activeTab.value === 'receivable' ? 'receivable' : 'payable',
      buildQueryParams(),
    );
    triggerBlobDownload(blob, `aging-${activeTab.value}.csv`);
  } catch {
    ElMessage.error('导出失败');
  } finally {
    exporting.value = false;
  }
}

async function loadData() {
  loading.value = true;
  try {
    const params = buildQueryParams();
    if (activeTab.value === 'receivable') {
      const [list, total] = await Promise.all([
        getReceivableAgingApi(params),
        getReceivableAgingSummaryApi(params),
      ]);
      rows.value = list || [];
      summary.value = total;
    } else {
      const [list, total] = await Promise.all([
        getPayableAgingApi(params),
        getPayableAgingSummaryApi(params),
      ]);
      rows.value = list || [];
      summary.value = total;
    }
  } catch (error) {
    console.error('加载账龄失败', error);
    ElMessage.error('加载账龄数据失败');
  } finally {
    loading.value = false;
  }
}

async function loadDetails() {
  if (!detailPartner.value?.partner_id) return;
  detailLoading.value = true;
  try {
    const params = {
      as_of_date: formatDate(asOfDate.value),
      partner_id: detailPartner.value.partner_id,
      bucket: detailBucket.value || undefined,
    };
    detailRows.value =
      activeTab.value === 'receivable'
        ? await getReceivableAgingDetailsApi(params)
        : await getPayableAgingDetailsApi(params);
  } catch (error) {
    console.error('加载账龄明细失败', error);
    ElMessage.error('加载账龄明细失败');
  } finally {
    detailLoading.value = false;
  }
}

function openDetails(row: AgingPartner, bucket = '') {
  detailPartner.value = row;
  detailBucket.value = bucket;
  detailVisible.value = true;
  void loadDetails();
}

function handleQuery() {
  void loadData();
}

function canWriteOff(row: AgingDocument) {
  if (Number(row.balance_amount || 0) <= 0) return false;
  if (row.doc_type === 'opening') return !!row.partner_id;
  return (
    !!row.doc_id &&
    (row.doc_type === 'sales_out' || row.doc_type === 'purchase_in')
  );
}

function gotoWriteOff(row: AgingDocument) {
  if (!canWriteOff(row)) {
    ElMessage.warning('当前行无法跳转核销');
    return;
  }

  if (activeTab.value === 'receivable') {
    setReceiptWriteOffPrefill({
      clientId: row.partner_id,
      salesOutId: row.doc_type === 'sales_out' ? row.doc_id : undefined,
      salesOutNumber: row.doc_type === 'sales_out' ? row.doc_number : undefined,
      amount: Number(row.balance_amount || 0),
      remark: row.doc_type === 'opening' ? '期初欠款' : undefined,
    });
    detailVisible.value = false;
    void router.push(resolveReceiptRoute(router));
    return;
  }

  if (activeTab.value === 'payable') {
    setPaymentWriteOffPrefill({
      supplierId: row.partner_id,
      purchaseInId: row.doc_type === 'purchase_in' ? row.doc_id : undefined,
      purchaseInNumber: row.doc_type === 'purchase_in' ? row.doc_number : undefined,
      amount: Number(row.balance_amount || 0),
      remark: row.doc_type === 'opening' ? '期初欠款' : undefined,
    });
    detailVisible.value = false;
    void router.push(resolvePaymentRoute(router));
    return;
  }

  ElMessage.warning('当前单据不支持直接跳转核销');
}

watch(activeTab, () => {
  partnerId.value = '';
  detailVisible.value = false;
  void loadData();
});

// S61：待办中心带参直达（?tab=receivable|payable），非法值忽略回落默认
const route = useRoute();

function applyRouteQuery(): boolean {
  const tab = route.query.tab;
  if ((tab === 'receivable' || tab === 'payable') && activeTab.value !== tab) {
    activeTab.value = tab;
    // watch(activeTab) 会触发 loadData，初始加载就不必再跑一次
    return true;
  }
  return false;
}

onMounted(() => {
  const tabApplied = applyRouteQuery();
  void loadPartnerOptions();
  if (!tabApplied) void loadData();
});
</script>

<template>
  <Page auto-content-height>
    <div class="p-4">
      <ElCard class="mb-4">
        <div class="flex flex-wrap items-center gap-4">
          <div class="flex items-center gap-2">
            <span class="text-sm text-gray-600">截止日期：</span>
            <ElDatePicker
              v-model="asOfDate"
              type="date"
              placeholder="选择日期"
              @change="handleQuery"
            />
          </div>
          <div class="flex items-center gap-2">
            <span class="text-sm text-gray-600">{{ partnerLabel }}：</span>
            <ElSelect
              v-model="partnerId"
              clearable
              filterable
              placeholder="全部"
              style="width: 200px"
              @change="handleQuery"
            >
              <ElOption
                v-for="item in partnerOptions"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </ElSelect>
          </div>
          <div class="flex items-center gap-2">
            <span class="text-sm text-gray-600">仅有余额：</span>
            <ElSwitch v-model="onlyWithBalance" @change="handleQuery" />
          </div>
          <ElButton type="primary" :icon="Refresh" :loading="loading" @click="handleQuery">
            查询
          </ElButton>
          <ElButton @click="openOverduePreview">推送预览</ElButton>
          <ElButton :loading="exporting" @click="exportAging">导出 CSV</ElButton>
        </div>
      </ElCard>

      <div class="mb-4 grid grid-cols-2 gap-4 lg:grid-cols-4 xl:grid-cols-8">
        <ElCard>
          <ElStatistic title="往来单位" :value="summary.partner_count" />
        </ElCard>
        <ElCard>
          <ElStatistic title="期初欠款" :value="summary.opening_amount" :precision="2" />
        </ElCard>
        <ElCard>
          <ElStatistic title="0-30天" :value="summary.within_30" :precision="2" />
        </ElCard>
        <ElCard>
          <ElStatistic title="31-60天" :value="summary.within_60" :precision="2" />
        </ElCard>
        <ElCard>
          <ElStatistic title="61-90天" :value="summary.within_90" :precision="2" />
        </ElCard>
        <ElCard>
          <ElStatistic title="90天以上" :value="summary.over_90" :precision="2" />
        </ElCard>
        <ElCard>
          <ElStatistic title="预收/预付" :value="summary.advance_amount || 0" :precision="2" />
        </ElCard>
        <ElCard>
          <ElStatistic title="净额" :value="summary.net_amount ?? summary.total_amount" :precision="2" />
        </ElCard>
      </div>

      <ElCard>
        <ElTabs v-model="activeTab">
          <ElTabPane label="应收账龄" name="receivable" />
          <ElTabPane label="应付账龄" name="payable" />
        </ElTabs>

        <ElTable
          v-loading="loading"
          :data="rows"
          stripe
          border
          empty-text="暂无账龄数据"
          class="cursor-pointer"
          @row-click="(row: AgingPartner) => openDetails(row)"
        >
          <ElTableColumn
            prop="partner_number"
            :label="`${partnerLabel}编号`"
            min-width="120"
          />
          <ElTableColumn
            prop="partner_name"
            :label="`${partnerLabel}名称`"
            min-width="160"
          />
          <ElTableColumn label="期初欠款" min-width="110" align="right">
            <template #default="{ row }">
              <ElButton
                link
                type="primary"
                @click.stop="openDetails(row, 'opening')"
              >
                {{ money(row.opening_amount) }}
              </ElButton>
            </template>
          </ElTableColumn>
          <ElTableColumn label="0-30天" min-width="110" align="right">
            <template #default="{ row }">
              <ElButton
                link
                type="primary"
                @click.stop="openDetails(row, 'within_30')"
              >
                {{ money(row.within_30) }}
              </ElButton>
            </template>
          </ElTableColumn>
          <ElTableColumn label="31-60天" min-width="110" align="right">
            <template #default="{ row }">
              <ElButton
                link
                type="primary"
                @click.stop="openDetails(row, 'within_60')"
              >
                {{ money(row.within_60) }}
              </ElButton>
            </template>
          </ElTableColumn>
          <ElTableColumn label="61-90天" min-width="110" align="right">
            <template #default="{ row }">
              <ElButton
                link
                type="primary"
                @click.stop="openDetails(row, 'within_90')"
              >
                {{ money(row.within_90) }}
              </ElButton>
            </template>
          </ElTableColumn>
          <ElTableColumn label="90天以上" min-width="110" align="right">
            <template #default="{ row }">
              <ElButton
                link
                type="primary"
                @click.stop="openDetails(row, 'over_90')"
              >
                {{ money(row.over_90) }}
              </ElButton>
            </template>
          </ElTableColumn>
          <ElTableColumn label="合计余额" min-width="110" align="right">
            <template #default="{ row }">
              <ElButton link type="primary" @click.stop="openDetails(row)">
                <span class="font-medium">{{ money(row.total_amount) }}</span>
              </ElButton>
            </template>
          </ElTableColumn>
          <ElTableColumn label="预收/预付" min-width="100" align="right">
            <template #default="{ row }">
              {{ money(row.advance_amount) }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="净额" min-width="110" align="right" fixed="right">
            <template #default="{ row }">
              <span class="font-medium">{{ money(row.net_amount ?? row.total_amount) }}</span>
            </template>
          </ElTableColumn>
        </ElTable>
      </ElCard>

      <ElDialog
        v-model="detailVisible"
        :title="detailTitle"
        width="960px"
        destroy-on-close
      >
        <div class="mb-3 flex flex-wrap items-center gap-3">
          <span class="text-sm text-gray-600">账龄区间：</span>
          <ElSelect
            v-model="detailBucket"
            style="width: 160px"
            @change="loadDetails"
          >
            <ElOption
              v-for="item in BUCKET_OPTIONS"
              :key="item.value || 'all'"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
          <span class="text-sm text-gray-500">
            截止日期 {{ formatDate(asOfDate) }} · 点击金额可按区间筛选
          </span>
        </div>

        <ElTable
          v-loading="detailLoading"
          :data="detailRows"
          stripe
          border
          max-height="480"
          empty-text="该区间暂无未结清单据"
        >
          <ElTableColumn prop="doc_number" label="单据号" min-width="140" />
          <ElTableColumn prop="doc_date" label="单据日期" width="120" />
          <ElTableColumn label="账龄区间" width="110" align="center">
            <template #default="{ row }">
              <ElTag size="small">{{ row.bucket_label }}</ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn label="账龄(天)" width="90" align="right">
            <template #default="{ row }">
              {{ row.doc_type === 'opening' ? '-' : row.age_days }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="单据金额" width="110" align="right">
            <template #default="{ row }">
              {{ money(row.total_amount) }}
            </template>
          </ElTableColumn>
          <ElTableColumn
            :label="activeTab === 'receivable' ? '已收' : '已付'"
            width="110"
            align="right"
          >
            <template #default="{ row }">
              {{ money(row.settled_amount) }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="未结余额" width="110" align="right">
            <template #default="{ row }">
              <span class="font-medium">{{ money(row.balance_amount) }}</span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="状态" width="90" align="center">
            <template #default="{ row }">
              {{ statusText(row.status) }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="操作" width="100" align="center" fixed="right">
            <template #default="{ row }">
              <ElButton
                v-if="canWriteOff(row)"
                link
                type="primary"
                @click="gotoWriteOff(row)"
              >
                {{ activeTab === 'receivable' ? '去收款' : '去付款' }}
              </ElButton>
              <span v-else class="text-gray-400">-</span>
            </template>
          </ElTableColumn>
        </ElTable>
      </ElDialog>

      <ElDialog v-model="overdueVisible" title="逾期预警推送预览" width="640px">
        <div class="mb-3 flex items-center gap-2">
          <span class="text-sm text-gray-600">逾期阈值：</span>
          <ElSelect v-model="overdueDays" style="width: 120px" @change="openOverduePreview">
            <ElOption :value="30" label="30 天" />
            <ElOption :value="60" label="60 天" />
            <ElOption :value="90" label="90 天" />
          </ElSelect>
          <span class="text-xs text-gray-400">
            仅预览，不会真的发送；定时任务每天按此口径推送
          </span>
        </div>

        <div v-loading="overdueLoading">
          <template v-if="overduePreview">
            <div class="mb-2 text-sm font-medium">{{ overduePreview.title }}</div>
            <div class="mb-3 whitespace-pre-wrap rounded bg-gray-50 p-3 text-xs text-gray-700">
              {{ overduePreview.content }}
            </div>
            <div class="text-xs text-gray-500">
              预计收件人：{{ overduePreview.recipient_count }} 人（有账龄菜单授权的启用用户）
            </div>
          </template>
        </div>
      </ElDialog>
    </div>
  </Page>
</template>

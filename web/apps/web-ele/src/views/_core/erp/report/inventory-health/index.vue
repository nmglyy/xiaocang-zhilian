<script lang="ts" setup>
import type {
  AgeBucket,
  DrilldownItem,
  ExpiryBand,
  ExpiryRiskItem,
  InventoryHealthAlertItem,
  InventoryHealthMetrics,
  ReplenishmentItem,
  SkuHealthRow,
} from '#/api/core/inventory-health';

import { computed, onMounted, ref, watch } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElDialog,
  ElMessage,
  ElOption,
  ElPagination,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTabPane,
  ElTabs,
  ElTag,
} from 'element-plus';

import { getAllSupplierApi, getAllWarehouseApi } from '#/api/core/erp-base';
import { getAllGoodsCategoryApi } from '#/api/core/goods';
import {
  getExpiryRiskOverviewApi,
  getInventoryHealthAlertsApi,
  getInventoryHealthDrilldownApi,
  getInventoryHealthOverviewApi,
  getInventoryHealthTopListsApi,
  getReplenishmentListApi,
  replenishmentToPurchaseApi,
  refreshInventoryHealthAlertsApi,
  updateInventoryHealthAlertApi,
} from '#/api/core/inventory-health';
import { exportRowsToCsv } from '#/utils/export-csv';

defineOptions({ name: 'ErpInventoryHealth' });

const router = useRouter();

const loading = ref(false);
const refreshing = ref(false);
const mainTab = ref('analysis');
const days = ref(30);
const staleDays = ref(90);
const warehouseId = ref('');
const categoryId = ref('');
const drillLevel = ref<'category' | 'sku' | 'warehouse'>('warehouse');
const topTab = ref('high_moving');

const warehouseOptions = ref<Array<{ label: string; value: string }>>([]);
const categoryOptions = ref<Array<{ label: string; value: string }>>([]);

const metrics = ref<InventoryHealthMetrics | null>(null);
const ageDist = ref<AgeBucket[]>([]);
const periodLabel = ref('');
const drillItems = ref<DrilldownItem[]>([]);
const drillNote = ref('');
const highMoving = ref<SkuHealthRow[]>([]);
const lowMoving = ref<SkuHealthRow[]>([]);
const lowHighStock = ref<SkuHealthRow[]>([]);

const alertLoading = ref(false);
const alertRows = ref<InventoryHealthAlertItem[]>([]);
const alertTotal = ref(0);
const alertPage = ref(1);
const alertPageSize = ref(20);
const alertFilter = ref('active');
const alertCards = ref({
  red: 0,
  yellow: 0,
  replenish: 0,
  clear: 0,
  open: 0,
  doing: 0,
});

const replenishLoading = ref(false);
const replenishConverting = ref(false);
const replenishRows = ref<ReplenishmentItem[]>([]);
const replenishSelected = ref<ReplenishmentItem[]>([]);
const replenishSummary = ref({
  need_purchase_count: 0,
  paused_count: 0,
  covered_by_transit_count: 0,
  total: 0,
  target_dos: 30,
  default_lead_time_days: 7,
  default_safety_days: 7,
});
const supplierOptions = ref<Array<{ label: string; value: string }>>([]);
const skipDialogVisible = ref(false);
const skippedRows = ref<
  Array<{
    goods_id: string;
    warehouse_id?: null | string;
    qty: number;
    goods_number?: null | string;
    goods_name?: null | string;
    reason: string;
  }>
>([]);
const skipSupplierId = ref('');

const expiryLoading = ref(false);
const expiryBands = ref<ExpiryBand[]>([]);
const expiryCritical = ref<ExpiryRiskItem[]>([]);
const expiryRisk = ref<ExpiryRiskItem[]>([]);
const expiryHint = ref('');
const expirySubTab = ref('critical');

const dayOptions = [
  { label: '近7天', value: 7 },
  { label: '近30天', value: 30 },
  { label: '近90天', value: 90 },
];

const metricCards = computed(() => {
  const m = metrics.value;
  if (!m) return [];
  return [
    {
      key: 'sell_through',
      title: '动销率',
      value: `${m.sell_through_rate.toFixed(1)}%`,
      desc: `${m.moving_sku}/${m.total_sku} SKU 有销售`,
    },
    {
      key: 'turnover',
      title: '库存周转天数',
      value: m.turnover_days == null ? '—' : `${m.turnover_days}`,
      desc: '库存金额 ÷ 日均销售成本',
    },
    {
      key: 'dos',
      title: '可售天数 DOS',
      value: m.avg_dos == null ? '—' : `${m.avg_dos}`,
      desc: '有销量 SKU 按金额加权',
    },
    {
      key: 'stale',
      title: '滞销金额占比',
      value: `${m.stale_amount_ratio.toFixed(1)}%`,
      desc: `滞销金额 ¥${formatMoney(m.stale_amount)}`,
    },
    {
      key: 'stock',
      title: '库存金额',
      value: `¥${formatMoney(m.stock_amount)}`,
      desc: `期间销售成本 ¥${formatMoney(m.sold_cost)}`,
    },
  ];
});

const alertCardList = computed(() => [
  { key: 'red', title: '红线', count: alertCards.value.red, desc: '需优先处理' },
  { key: 'yellow', title: '黄线', count: alertCards.value.yellow, desc: '需关注' },
  { key: 'replenish', title: '建议补货', count: alertCards.value.replenish, desc: '高动销低库存' },
  { key: 'clear', title: '建议清理', count: alertCards.value.clear, desc: '低动销高库存' },
]);

const currentTopRows = computed(() => {
  if (topTab.value === 'low_moving') return lowMoving.value;
  if (topTab.value === 'low_high') return lowHighStock.value;
  return highMoving.value;
});

function formatMoney(n: number) {
  return Number(n || 0).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function formatDos(v: null | number | undefined) {
  if (v == null) return '滞/无限';
  return String(v);
}

async function loadOptions() {
  const [warehouses, categories, suppliers] = await Promise.all([
    getAllWarehouseApi(),
    getAllGoodsCategoryApi(),
    getAllSupplierApi(),
  ]);
  warehouseOptions.value = (warehouses || []).map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  categoryOptions.value = (categories || []).map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  supplierOptions.value = (suppliers || []).map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
}

function queryParams() {
  return {
    days: days.value,
    stale_days: staleDays.value,
    warehouse_id: warehouseId.value || undefined,
    category_id: categoryId.value || undefined,
  };
}

async function loadAll() {
  loading.value = true;
  try {
    const [overview, drill, tops] = await Promise.all([
      getInventoryHealthOverviewApi(queryParams()),
      getInventoryHealthDrilldownApi({
        ...queryParams(),
        level: drillLevel.value,
      }),
      getInventoryHealthTopListsApi({ ...queryParams(), limit: 20 }),
    ]);
    metrics.value = overview.metrics;
    ageDist.value = overview.age_distribution || [];
    periodLabel.value = `${overview.start_date} ~ ${overview.end_date}`;
    drillItems.value = drill.items || [];
    drillNote.value = drill.note || '';
    highMoving.value = tops.high_moving || [];
    lowMoving.value = tops.low_moving || [];
    lowHighStock.value = tops.low_moving_high_stock || [];
  } finally {
    loading.value = false;
  }
}

async function loadAlerts() {
  alertLoading.value = true;
  try {
    const res = await getInventoryHealthAlertsApi({
      status: alertFilter.value,
      warehouse_id: warehouseId.value || undefined,
      page: alertPage.value,
      page_size: alertPageSize.value,
    });
    alertRows.value = res.items || [];
    alertTotal.value = res.total || 0;
    alertCards.value = {
      red: res.cards?.red || 0,
      yellow: res.cards?.yellow || 0,
      replenish: res.cards?.replenish || 0,
      clear: res.cards?.clear || 0,
      open: res.cards?.open || 0,
      doing: res.cards?.doing || 0,
    };
  } finally {
    alertLoading.value = false;
  }
}

async function handleRefreshAlerts() {
  refreshing.value = true;
  try {
    const res = await refreshInventoryHealthAlertsApi({
      days: days.value,
      warehouse_id: warehouseId.value || undefined,
      category_id: categoryId.value || undefined,
    });
    ElMessage.success(
      `预警已刷新：新增 ${res.created}，更新 ${res.updated}，关闭 ${res.resolved}，当前活跃 ${res.active}`,
    );
    mainTab.value = 'alerts';
    await loadAlerts();
  } catch {
    ElMessage.error('刷新预警失败');
  } finally {
    refreshing.value = false;
  }
}

async function loadReplenishment() {
  replenishLoading.value = true;
  try {
    const res = await getReplenishmentListApi({
      ...queryParams(),
      limit: 100,
    });
    replenishRows.value = res.items || [];
    replenishSelected.value = [];
    replenishSummary.value = {
      need_purchase_count: res.need_purchase_count || 0,
      paused_count: res.paused_count || 0,
      covered_by_transit_count: res.covered_by_transit_count || 0,
      total: res.total || 0,
      target_dos: res.target_dos || 30,
      default_lead_time_days: res.default_lead_time_days || 7,
      default_safety_days: res.default_safety_days || 7,
    };
  } finally {
    replenishLoading.value = false;
  }
}

function onReplenishSelectionChange(rows: ReplenishmentItem[]) {
  replenishSelected.value = rows;
}

const SKIP_REASON_LABEL: Record<string, string> = {
  missing_supplier: '缺供应商',
  missing_warehouse: '缺仓库',
  missing_unit: '缺单位',
  not_purchasable: '不可采购',
  goods_not_found: '商品不存在',
  invalid_qty: '数量无效',
  already_covered: '已有采购覆盖',
};

async function convertToPurchase(
  rows: ReplenishmentItem[],
  defaultSupplierId?: string,
) {
  const items = rows
    .filter((r) => r.need_purchase && r.warehouse_id && r.net_gap > 0)
    .map((r) => ({
      goods_id: r.goods_id,
      warehouse_id: String(r.warehouse_id),
      qty: r.net_gap,
    }));
  if (!items.length) {
    ElMessage.warning('请勾选「需采购」且净缺口>0 的行');
    return;
  }
  replenishConverting.value = true;
  try {
    const res = await replenishmentToPurchaseApi({
      items,
      default_supplier_id: defaultSupplierId || undefined,
    });
    const created = res.created || [];
    const skipped = res.skipped || [];
    if (created.length) {
      const nums = created.map((c) => c.number).join('、');
      ElMessage.success(
        `已生成 ${created.length} 张采购草稿：${nums}`,
      );
    }
    if (skipped.length) {
      skippedRows.value = skipped;
      skipSupplierId.value = '';
      skipDialogVisible.value = true;
      if (!created.length) {
        ElMessage.warning(
          `${skipped.length} 条无法自动转采购，请指定供应商后重试`,
        );
      }
    } else if (!created.length) {
      ElMessage.warning('未生成采购单');
    } else {
      await loadReplenishment();
    }
  } catch {
    ElMessage.error('转采购失败');
  } finally {
    replenishConverting.value = false;
  }
}

async function handleConvertSelected() {
  const rows =
    replenishSelected.value.length > 0
      ? replenishSelected.value
      : replenishRows.value.filter((r) => r.need_purchase);
  await convertToPurchase(rows);
}

async function retrySkippedWithSupplier() {
  if (!skipSupplierId.value) {
    ElMessage.warning('请选择供应商');
    return;
  }
  const items = skippedRows.value
    .filter((r) => r.reason === 'missing_supplier' && r.warehouse_id && r.qty > 0)
    .map((r) => ({
      goods_id: r.goods_id,
      warehouse_id: String(r.warehouse_id),
      qty: r.qty,
      supplier_id: skipSupplierId.value,
    }));
  if (!items.length) {
    ElMessage.warning('没有可重试的缺供应商行');
    return;
  }
  replenishConverting.value = true;
  try {
    const res = await replenishmentToPurchaseApi({ items });
    const created = res.created || [];
    if (created.length) {
      ElMessage.success(
        `已补生成 ${created.length} 张采购草稿：${created.map((c) => c.number).join('、')}`,
      );
    }
    const still = (res.skipped || []).filter((s) => s.reason === 'missing_supplier');
    if (still.length) {
      skippedRows.value = res.skipped || [];
      ElMessage.warning(`仍有 ${still.length} 条未成功`);
    } else {
      skipDialogVisible.value = false;
      await loadReplenishment();
    }
  } catch {
    ElMessage.error('重试失败');
  } finally {
    replenishConverting.value = false;
  }
}

function goPurchaseOrders() {
  skipDialogVisible.value = false;
  void router.push({ path: '/erp/purchase/order' });
}

async function loadExpiryRisk() {
  expiryLoading.value = true;
  try {
    const res = await getExpiryRiskOverviewApi({
      warehouse_id: warehouseId.value || undefined,
      category_id: categoryId.value || undefined,
      limit: 80,
    });
    expiryBands.value = res.bands || [];
    expiryCritical.value = res.critical_items || [];
    expiryRisk.value = res.risk_items || [];
    expiryHint.value = res.pause_replenish_hint || '';
  } finally {
    expiryLoading.value = false;
  }
}

const currentExpiryRows = computed(() =>
  expirySubTab.value === 'risk' ? expiryRisk.value : expiryCritical.value,
);

function jumpAction(row: InventoryHealthAlertItem | ReplenishmentItem) {
  const jump = row.jump;
  if (!jump?.path) return;
  const query: Record<string, string> = {};
  Object.entries(jump.query || {}).forEach(([k, v]) => {
    if (v) query[k] = String(v);
  });
  void router.push({ path: jump.path, query });
  const qty =
    'net_gap' in row
      ? row.net_gap
      : 'suggest_qty' in row
        ? row.suggest_qty
        : 0;
  ElMessage.info(
    `${jump.label}：${row.goods_name || ''}${qty ? `，建议数量 ${qty}` : ''}`,
  );
}

async function setAlertStatus(row: InventoryHealthAlertItem, status: string) {
  try {
    await updateInventoryHealthAlertApi(row.id, { status });
    ElMessage.success('已更新');
    await loadAlerts();
  } catch {
    ElMessage.error('更新失败');
  }
}

function drillIntoWarehouse(row: DrilldownItem) {
  if (!row.id) return;
  warehouseId.value = row.id;
  drillLevel.value = 'category';
}

function drillIntoCategory(row: DrilldownItem) {
  if (row.id) categoryId.value = row.id;
  drillLevel.value = 'sku';
}

function onDrillRowClick(row: DrilldownItem) {
  if (drillLevel.value === 'warehouse') drillIntoWarehouse(row);
  else if (drillLevel.value === 'category') drillIntoCategory(row);
}

function resetFilters() {
  warehouseId.value = '';
  categoryId.value = '';
  drillLevel.value = 'warehouse';
}

function exportTop() {
  const map: Record<string, string> = {
    high_moving: '高动销TOP',
    low_moving: '低动销TOP',
    low_high: '低动销高库存TOP',
  };
  const rows = currentTopRows.value;
  exportRowsToCsv(
    `${map[topTab.value] || '清单'}_${days.value}d`,
    [
      { title: '商品编号', value: (r) => r.goods_number },
      { title: '商品名称', value: (r) => r.goods_name },
      { title: '规格', value: (r) => r.goods_spec || '' },
      { title: '品类', value: (r) => r.category_name || '' },
      { title: '库存数量', value: (r) => r.stock_qty },
      { title: '库存金额', value: (r) => r.stock_amount },
      { title: '销量', value: (r) => r.sold_qty },
      { title: '销售额', value: (r) => r.sold_amount },
      { title: 'DOS', value: (r) => (r.dos == null ? '滞/无限' : r.dos) },
      { title: '库龄天', value: (r) => r.age_days ?? '' },
      { title: '末次流水', value: (r) => r.last_flow_date || '' },
    ],
    rows,
  );
}

watch([days, staleDays, warehouseId, categoryId, drillLevel], () => {
  void loadAll();
  if (mainTab.value === 'alerts') void loadAlerts();
  if (mainTab.value === 'replenish') void loadReplenishment();
  if (mainTab.value === 'expiry') void loadExpiryRisk();
});

watch(mainTab, (tab) => {
  if (tab === 'alerts') void loadAlerts();
  if (tab === 'replenish') void loadReplenishment();
  if (tab === 'expiry') void loadExpiryRisk();
});

watch([alertFilter, alertPage, alertPageSize], () => {
  void loadAlerts();
});

onMounted(async () => {
  await loadOptions();
  await loadAll();
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-4 p-4" v-loading="loading">
      <ElCard shadow="never">
        <div class="flex flex-wrap items-center gap-3">
          <ElSelect v-model="days" class="!w-28">
            <ElOption
              v-for="opt in dayOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
          <ElSelect
            v-model="warehouseId"
            clearable
            filterable
            placeholder="全部仓库"
            class="!w-44"
          >
            <ElOption
              v-for="opt in warehouseOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
          <ElSelect
            v-model="categoryId"
            clearable
            filterable
            placeholder="全部品类"
            class="!w-44"
          >
            <ElOption
              v-for="opt in categoryOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
          <ElButton type="primary" :loading="refreshing" @click="handleRefreshAlerts">
            刷新预警
          </ElButton>
          <span class="text-xs text-[var(--el-text-color-secondary)]">
            分析窗口：{{ periodLabel }} · 滞销阈值 {{ staleDays }} 天
          </span>
        </div>
        <p class="mt-2 text-xs text-[var(--el-text-color-secondary)]">
          五指标看健康度；补货清单扣减采购在途；效期四档联动停补；出库默认
          FEFO。
        </p>
      </ElCard>

      <ElTabs v-model="mainTab">
        <ElTabPane label="健康度分析" name="analysis" />
        <ElTabPane label="动销预警" name="alerts" />
        <ElTabPane label="补货清单" name="replenish" />
        <ElTabPane label="效期风险" name="expiry" />
      </ElTabs>

      <template v-if="mainTab === 'replenish'">
        <div class="mb-3 grid grid-cols-2 gap-3 md:grid-cols-4">
          <ElCard shadow="never" class="border border-[var(--el-border-color)]">
            <div class="text-sm text-[var(--el-text-color-secondary)]">需采购</div>
            <div class="mt-2 text-2xl font-semibold">
              {{ replenishSummary.need_purchase_count }}
            </div>
          </ElCard>
          <ElCard shadow="never" class="border border-[var(--el-border-color)]">
            <div class="text-sm text-[var(--el-text-color-secondary)]">在途已覆盖</div>
            <div class="mt-2 text-2xl font-semibold">
              {{ replenishSummary.covered_by_transit_count }}
            </div>
          </ElCard>
          <ElCard shadow="never" class="border border-[var(--el-border-color)]">
            <div class="text-sm text-[var(--el-text-color-secondary)]">临期停补</div>
            <div class="mt-2 text-2xl font-semibold">
              {{ replenishSummary.paused_count }}
            </div>
          </ElCard>
          <ElCard shadow="never" class="border border-[var(--el-border-color)]">
            <div class="text-sm text-[var(--el-text-color-secondary)]">
              默认覆盖(L+S)
            </div>
            <div class="mt-2 text-2xl font-semibold">
              {{
                replenishSummary.default_lead_time_days +
                replenishSummary.default_safety_days
              }}天
            </div>
            <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">
              L{{ replenishSummary.default_lead_time_days }} + S{{
                replenishSummary.default_safety_days
              }}
            </div>
          </ElCard>
        </div>
        <ElCard shadow="never" v-loading="replenishLoading">
          <template #header>
            <div class="flex flex-wrap items-center justify-between gap-2">
              <span class="text-sm font-medium">
                净缺口 = ROP − 库存 − 在途；ROP = 日均 × (提前期+安全天数)
              </span>
              <div class="flex items-center gap-2">
                <ElButton size="small" @click="loadReplenishment">刷新</ElButton>
                <ElButton
                  type="primary"
                  size="small"
                  :loading="replenishConverting"
                  @click="handleConvertSelected"
                >
                  一键转采购
                  {{
                    replenishSelected.filter((r) => r.need_purchase).length
                      ? `(${replenishSelected.filter((r) => r.need_purchase).length})`
                      : ''
                  }}
                </ElButton>
              </div>
            </div>
          </template>
          <p class="mb-2 text-xs text-[var(--el-text-color-secondary)]">
            勾选「需采购」行后点一键转采购；未勾选则转换全部需采购行。提前期可在商品/供应商维护，0
            用系统默认。
          </p>
          <ElTable
            :data="replenishRows"
            size="small"
            border
            max-height="520"
            :row-key="(row: ReplenishmentItem) => `${row.warehouse_id || ''}:${row.goods_id}`"
            @selection-change="onReplenishSelectionChange"
          >
            <ElTableColumn
              type="selection"
              width="44"
              :selectable="(row: ReplenishmentItem) => row.need_purchase"
            />
            <ElTableColumn prop="goods_number" label="编号" width="110" />
            <ElTableColumn prop="goods_name" label="商品" min-width="140" />
            <ElTableColumn prop="warehouse_name" label="仓库" width="110" />
            <ElTableColumn label="库存" width="80" align="right">
              <template #default="{ row }">{{ row.stock_qty }}</template>
            </ElTableColumn>
            <ElTableColumn label="DOS" width="70" align="right">
              <template #default="{ row }">{{ formatDos(row.dos) }}</template>
            </ElTableColumn>
            <ElTableColumn label="覆盖天" width="80" align="right">
              <template #default="{ row }">{{ row.cover_days ?? '—' }}</template>
            </ElTableColumn>
            <ElTableColumn label="ROP" width="90" align="right">
              <template #default="{ row }">{{ row.rop ?? '—' }}</template>
            </ElTableColumn>
            <ElTableColumn label="在途" width="80" align="right">
              <template #default="{ row }">{{ row.in_transit_qty }}</template>
            </ElTableColumn>
            <ElTableColumn label="净缺口" width="90" align="right">
              <template #default="{ row }">
                <span
                  :class="
                    row.need_purchase
                      ? 'font-semibold text-[var(--el-color-danger)]'
                      : ''
                  "
                >
                  {{ row.net_gap }}
                </span>
              </template>
            </ElTableColumn>
            <ElTableColumn label="状态" width="100" align="center">
              <template #default="{ row }">
                <ElTag
                  v-if="row.pause_replenish"
                  size="small"
                  type="warning"
                >
                  停补
                </ElTag>
                <ElTag
                  v-else-if="row.need_purchase"
                  size="small"
                  type="danger"
                >
                  需采购
                </ElTag>
                <ElTag v-else size="small" type="success">在途覆盖</ElTag>
              </template>
            </ElTableColumn>
            <ElTableColumn label="原因" min-width="160">
              <template #default="{ row }">
                <ElTag
                  v-for="tag in row.reason_tags || []"
                  :key="tag"
                  size="small"
                  class="mb-1 mr-1"
                >
                  {{ tag }}
                </ElTag>
              </template>
            </ElTableColumn>
            <ElTableColumn label="操作" width="100" fixed="right">
              <template #default="{ row }">
                <ElButton
                  link
                  type="primary"
                  size="small"
                  :disabled="!row.need_purchase"
                  @click="jumpAction(row)"
                >
                  去采购
                </ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElCard>

        <ElDialog
          v-model="skipDialogVisible"
          title="以下行未生成新采购"
          width="640px"
        >
          <ElTable :data="skippedRows" size="small" border max-height="320">
            <ElTableColumn prop="goods_number" label="编号" width="110" />
            <ElTableColumn prop="goods_name" label="商品" min-width="140" />
            <ElTableColumn label="数量" width="90" align="right">
              <template #default="{ row }">{{ row.qty }}</template>
            </ElTableColumn>
            <ElTableColumn label="原因" width="120">
              <template #default="{ row }">
                {{ SKIP_REASON_LABEL[row.reason] || row.reason }}
              </template>
            </ElTableColumn>
          </ElTable>
          <div class="mt-3 flex items-center gap-2">
            <span class="text-sm">统一供应商</span>
            <ElSelect
              v-model="skipSupplierId"
              filterable
              clearable
              placeholder="选择供应商"
              class="!w-56"
            >
              <ElOption
                v-for="opt in supplierOptions"
                :key="opt.value"
                :label="opt.label"
                :value="opt.value"
              />
            </ElSelect>
          </div>
          <template #footer>
            <ElButton @click="goPurchaseOrders">去采购单列表</ElButton>
            <ElButton
              type="primary"
              :loading="replenishConverting"
              @click="retrySkippedWithSupplier"
            >
              指定供应商并生成
            </ElButton>
          </template>
        </ElDialog>
      </template>

      <template v-else-if="mainTab === 'expiry'">
        <div class="mb-3 grid grid-cols-2 gap-3 md:grid-cols-5">
          <ElCard
            v-for="band in expiryBands"
            :key="band.key"
            shadow="never"
            class="border border-[var(--el-border-color)]"
          >
            <div class="text-sm text-[var(--el-text-color-secondary)]">
              {{ band.label }}
            </div>
            <div class="mt-2 text-xl font-semibold">{{ band.sku_count }} SKU</div>
            <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">
              {{ band.batch_count }} 批次 · 数量 {{ band.qty }}
            </div>
          </ElCard>
        </div>
        <p
          v-if="expiryHint"
          class="mb-2 text-xs text-[var(--el-text-color-secondary)]"
        >
          {{ expiryHint }}
        </p>
        <ElCard shadow="never" v-loading="expiryLoading">
          <ElTabs v-model="expirySubTab">
            <ElTabPane label="≤30天（紧急）" name="critical" />
            <ElTabPane label="31–60天（风险）" name="risk" />
          </ElTabs>
          <ElTable :data="currentExpiryRows" size="small" border max-height="480">
            <ElTableColumn prop="goods_number" label="编号" width="110" />
            <ElTableColumn prop="goods_name" label="商品" min-width="140" />
            <ElTableColumn prop="batch_number" label="批次" width="120" />
            <ElTableColumn prop="warehouse_name" label="仓库" width="110" />
            <ElTableColumn label="剩余数量" width="100" align="right">
              <template #default="{ row }">{{ row.remain_quantity }}</template>
            </ElTableColumn>
            <ElTableColumn prop="expiration_date" label="到期日" width="110" />
            <ElTableColumn label="剩余天" width="80" align="right">
              <template #default="{ row }">
                <span
                  :class="
                    row.remain_days <= 30
                      ? 'font-semibold text-[var(--el-color-danger)]'
                      : ''
                  "
                >
                  {{ row.remain_days }}
                </span>
              </template>
            </ElTableColumn>
            <ElTableColumn label="停补" width="70" align="center">
              <template #default="{ row }">
                <ElTag v-if="row.pause_replenish" size="small" type="warning">
                  是
                </ElTag>
                <span v-else>—</span>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElCard>
      </template>

      <template v-else-if="mainTab === 'analysis'">
        <div class="mb-1 flex flex-wrap items-center gap-3">
          <ElSelect v-model="drillLevel" class="!w-36">
            <ElOption label="按下钻：仓库" value="warehouse" />
            <ElOption label="按下钻：品类" value="category" />
            <ElOption label="按下钻：SKU" value="sku" />
          </ElSelect>
          <ElButton @click="resetFilters">重置下钻</ElButton>
        </div>

        <div class="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-5">
          <ElCard
            v-for="card in metricCards"
            :key="card.key"
            shadow="never"
            class="border border-[var(--el-border-color)]"
          >
            <div class="text-sm text-[var(--el-text-color-secondary)]">
              {{ card.title }}
            </div>
            <div class="mt-2 text-2xl font-semibold">{{ card.value }}</div>
            <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">
              {{ card.desc }}
            </div>
          </ElCard>
        </div>

        <div class="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-2">
          <ElCard shadow="never">
            <template #header>
              <span class="text-sm font-medium">库龄分布（按末次流水）</span>
            </template>
            <ElTable :data="ageDist" size="small" border>
              <ElTableColumn prop="label" label="库龄" min-width="100" />
              <ElTableColumn prop="sku_count" label="SKU数" width="90" align="right" />
              <ElTableColumn label="金额" min-width="120" align="right">
                <template #default="{ row }">
                  ¥{{ formatMoney(row.amount) }}
                </template>
              </ElTableColumn>
              <ElTableColumn label="占比" width="90" align="right">
                <template #default="{ row }">
                  {{ Number(row.amount_ratio || 0).toFixed(1) }}%
                </template>
              </ElTableColumn>
            </ElTable>
          </ElCard>

          <ElCard shadow="never">
            <template #header>
              <div class="flex items-center justify-between">
                <span class="text-sm font-medium">层级下钻</span>
                <span
                  v-if="drillNote"
                  class="text-xs text-[var(--el-text-color-secondary)]"
                >
                  {{ drillNote }}
                </span>
              </div>
            </template>
            <ElTable
              :data="drillItems"
              size="small"
              border
              max-height="320"
              highlight-current-row
              @row-click="onDrillRowClick"
            >
              <template v-if="drillLevel === 'sku'">
                <ElTableColumn prop="goods_number" label="编号" width="110" />
                <ElTableColumn prop="goods_name" label="商品" min-width="140" />
                <ElTableColumn label="库存金额" width="110" align="right">
                  <template #default="{ row }">
                    ¥{{ formatMoney(row.stock_amount) }}
                  </template>
                </ElTableColumn>
                <ElTableColumn label="销量" width="90" align="right">
                  <template #default="{ row }">
                    {{ row.sold_qty ?? 0 }}
                  </template>
                </ElTableColumn>
                <ElTableColumn label="DOS" width="80" align="right">
                  <template #default="{ row }">
                    {{ formatDos(row.dos) }}
                  </template>
                </ElTableColumn>
                <ElTableColumn label="状态" width="80" align="center">
                  <template #default="{ row }">
                    <ElTag
                      size="small"
                      :type="row.is_moving ? 'success' : 'danger'"
                    >
                      {{ row.is_moving ? '动销' : '滞销' }}
                    </ElTag>
                  </template>
                </ElTableColumn>
              </template>
              <template v-else>
                <ElTableColumn prop="name" label="名称" min-width="140" />
                <ElTableColumn prop="sku_count" label="SKU" width="70" align="right" />
                <ElTableColumn label="动销率" width="90" align="right">
                  <template #default="{ row }">
                    {{ Number(row.sell_through_rate || 0).toFixed(1) }}%
                  </template>
                </ElTableColumn>
                <ElTableColumn label="库存金额" width="110" align="right">
                  <template #default="{ row }">
                    ¥{{ formatMoney(row.stock_amount) }}
                  </template>
                </ElTableColumn>
                <ElTableColumn label="滞销占比" width="90" align="right">
                  <template #default="{ row }">
                    {{ Number(row.stale_amount_ratio || 0).toFixed(1) }}%
                  </template>
                </ElTableColumn>
              </template>
            </ElTable>
            <p
              v-if="drillLevel !== 'sku'"
              class="mt-2 text-xs text-[var(--el-text-color-secondary)]"
            >
              点击行继续下钻
            </p>
          </ElCard>
        </div>

        <ElCard class="mt-4" shadow="never">
          <template #header>
            <div class="flex items-center justify-between">
              <span class="text-sm font-medium">三清单</span>
              <ElButton size="small" @click="exportTop">导出当前清单</ElButton>
            </div>
          </template>
          <ElTabs v-model="topTab">
            <ElTabPane label="高动销 TOP" name="high_moving" />
            <ElTabPane label="低动销 TOP" name="low_moving" />
            <ElTabPane label="低动销+高库存 TOP" name="low_high" />
          </ElTabs>
          <ElTable :data="currentTopRows" size="small" border max-height="420">
            <ElTableColumn prop="goods_number" label="编号" width="110" />
            <ElTableColumn prop="goods_name" label="商品" min-width="150" />
            <ElTableColumn prop="category_name" label="品类" width="100" />
            <ElTableColumn label="库存数量" width="100" align="right">
              <template #default="{ row }">{{ row.stock_qty }}</template>
            </ElTableColumn>
            <ElTableColumn label="库存金额" width="110" align="right">
              <template #default="{ row }">
                ¥{{ formatMoney(row.stock_amount) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="销量" width="90" align="right">
              <template #default="{ row }">{{ row.sold_qty }}</template>
            </ElTableColumn>
            <ElTableColumn label="销售额" width="110" align="right">
              <template #default="{ row }">
                ¥{{ formatMoney(row.sold_amount) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="DOS" width="90" align="right">
              <template #default="{ row }">
                {{ formatDos(row.dos) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="库龄(天)" width="90" align="right">
              <template #default="{ row }">
                {{ row.age_days ?? '—' }}
              </template>
            </ElTableColumn>
            <ElTableColumn prop="last_flow_date" label="末次流水" width="110" />
          </ElTable>
        </ElCard>
      </template>

      <template v-else-if="mainTab === 'alerts'">
        <div class="grid grid-cols-2 gap-3 md:grid-cols-4">
          <ElCard
            v-for="card in alertCardList"
            :key="card.key"
            shadow="never"
            class="border border-[var(--el-border-color)]"
          >
            <div class="text-sm text-[var(--el-text-color-secondary)]">
              {{ card.title }}
            </div>
            <div class="mt-2 text-2xl font-semibold">{{ card.count }}</div>
            <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">
              {{ card.desc }}
            </div>
          </ElCard>
        </div>

        <ElCard class="mt-4" shadow="never" v-loading="alertLoading">
          <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
            <ElSelect v-model="alertFilter" class="!w-36">
              <ElOption label="待处理+处理中" value="active" />
              <ElOption label="待处理" value="open" />
              <ElOption label="处理中" value="doing" />
              <ElOption label="已完成" value="done" />
              <ElOption label="已忽略" value="ignored" />
              <ElOption label="全部" value="all" />
            </ElSelect>
            <ElButton type="primary" :loading="refreshing" @click="handleRefreshAlerts">
              重新扫描
            </ElButton>
          </div>

          <ElTable :data="alertRows" size="small" border max-height="520">
            <ElTableColumn label="等级" width="80" align="center">
              <template #default="{ row }">
                <ElTag size="small" :type="row.level === 'red' ? 'danger' : 'warning'">
                  {{ row.level === 'red' ? '红线' : '黄线' }}
                </ElTag>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="goods_number" label="编号" width="110" />
            <ElTableColumn prop="goods_name" label="商品" min-width="140" />
            <ElTableColumn prop="warehouse_name" label="仓库" width="110" />
            <ElTableColumn label="原因" min-width="160">
              <template #default="{ row }">
                <ElTag
                  v-for="tag in row.reason_tags || []"
                  :key="tag"
                  size="small"
                  class="mb-1 mr-1"
                >
                  {{ tag }}
                </ElTag>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="action_label" label="建议动作" width="120" />
            <ElTableColumn label="建议数量" width="90" align="right">
              <template #default="{ row }">{{ row.suggest_qty }}</template>
            </ElTableColumn>
            <ElTableColumn label="DOS" width="80" align="right">
              <template #default="{ row }">{{ formatDos(row.dos) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="owner_name" label="责任人" width="100" />
            <ElTableColumn prop="due_date" label="期限" width="110" />
            <ElTableColumn label="状态" width="90" align="center">
              <template #default="{ row }">
                <ElTag size="small" type="info">{{ row.status }}</ElTag>
              </template>
            </ElTableColumn>
            <ElTableColumn label="操作" width="220" fixed="right">
              <template #default="{ row }">
                <ElButton link type="primary" size="small" @click="jumpAction(row)">
                  {{ row.jump?.label || '去处理' }}
                </ElButton>
                <ElButton
                  v-if="row.status === 'open'"
                  link
                  size="small"
                  @click="setAlertStatus(row, 'doing')"
                >
                  处理中
                </ElButton>
                <ElButton
                  v-if="row.status === 'open' || row.status === 'doing'"
                  link
                  size="small"
                  @click="setAlertStatus(row, 'done')"
                >
                  完成
                </ElButton>
                <ElButton
                  v-if="row.status === 'open'"
                  link
                  size="small"
                  @click="setAlertStatus(row, 'ignored')"
                >
                  忽略
                </ElButton>
              </template>
            </ElTableColumn>
          </ElTable>

          <div class="mt-3 flex justify-end">
            <ElPagination
              v-model:current-page="alertPage"
              v-model:page-size="alertPageSize"
              :total="alertTotal"
              :page-sizes="[10, 20, 50]"
              layout="total, sizes, prev, pager, next"
              background
            />
          </div>
        </ElCard>
      </template>
    </div>
  </Page>
</template>

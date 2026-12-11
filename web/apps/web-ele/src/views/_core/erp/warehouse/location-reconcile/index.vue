<script lang="ts" setup>
import { computed, onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';

import {
  ElAlert,
  ElButton,
  ElDrawer,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElPagination,
  ElSelect,
  ElSwitch,
  ElTabPane,
  ElTable,
  ElTableColumn,
  ElTabs,
  ElTag,
} from 'element-plus';

import { getAllWarehouseApi } from '#/api/core/erp-base';
import {
  type BatchReconcileResult,
  type BatchReconcileRow,
  type NegativeStockResult,
  type ReconcileResult,
  type ReconcileRow,
  type ReconcileSnapshot,
  type ReconcileTrace,
  captureReconcileSnapshotApi,
  createCheckDraftFromReconcileApi,
  exportBatchReconcileApi,
  exportLocationReconcileApi,
  exportNegativeStockApi,
  getReconcileTrendApi,
  listNegativeStockApi,
  reconcileBatchStockApi,
  reconcileLocationStockApi,
  traceLocationReconcileApi,
} from '#/api/core/erp-wms';
import { triggerBlobDownload } from '#/api/core/erp-writeoff';

import ReconcileTrendChart from './components/ReconcileTrendChart.vue';

interface WarehouseOption {
  id: string;
  name: string;
}

const LOCATION_STATUS_TEXT: Record<string, string> = {
  over: '超分位',
  unassigned: '未分位',
};

// ElTag 的 type 是字面量联合，先标成 any 才能按下表动态取
const LOCATION_STATUS_TAG: Record<string, any> = {
  over: 'danger',
  unassigned: 'warning',
};

const BATCH_STATUS_TEXT: Record<string, string> = {
  extra: '批次多出',
  gap: '批次缺口',
};

const BATCH_STATUS_TAG: Record<string, any> = {
  extra: 'danger',
  gap: 'warning',
};

const activeTab = ref('location');
const warehouses = ref<WarehouseOption[]>([]);
const warehouseId = ref('');
const keyword = ref('');
const onlyDiff = ref(true);
const page = ref(1);
const pageSize = ref(50);

const locLoading = ref(false);
const locRows = ref<ReconcileRow[]>([]);
const locTotal = ref(0);
const locSummary = ref<ReconcileResult['summary']>({
  total_rows: 0,
  diff_rows: 0,
  unassigned_total: '0',
  over_total: '0',
  negative_location_count: 0,
});

const batchLoading = ref(false);
const batchRows = ref<BatchReconcileRow[]>([]);
const batchTotal = ref(0);
const batchSummary = ref<BatchReconcileResult['summary']>({
  total_rows: 0,
  diff_rows: 0,
  gap_total: '0',
  extra_total: '0',
});

const negLoading = ref(false);
const negData = ref<NegativeStockResult>({
  inventory: [],
  batches: [],
  summary: { inventory_count: 0, batch_count: 0 },
});

// ---------- S56：对账差异查因 ----------
// 只读：库位分布 + 最近流水；流水链断开处标红，指向「从哪一笔开始不可信」
const traceVisible = ref(false);
const traceLoading = ref(false);
const trace = ref<null | ReconcileTrace>(null);

async function openTrace(row: ReconcileRow) {
  traceVisible.value = true;
  traceLoading.value = true;
  trace.value = null;
  try {
    trace.value = await traceLocationReconcileApi({
      goods_id: row.goods_id,
      warehouse_id: row.warehouse_id,
      limit: 100,
    });
  } catch {
    ElMessage.error('加载查因数据失败');
  } finally {
    traceLoading.value = false;
  }
}

// ---------- S57：差异 → 盘点单草稿 ----------
// 差异只是线索，不是结论：这里只把差异行开成**草稿**，实盘数由人核对，
// 走既有盘点流程（审核/完成）才会动库存。
const locSelection = ref<ReconcileRow[]>([]);
const batchSelection = ref<BatchReconcileRow[]>([]);
const checkDrafting = ref(false);

const draftScope = computed<'batch' | 'location'>(() =>
  activeTab.value === 'batch' ? 'batch' : 'location',
);
const draftSelection = computed(() =>
  draftScope.value === 'batch' ? batchSelection.value : locSelection.value,
);

async function createCheckDraft() {
  const rows = draftSelection.value.filter((r) => Number(r.diff_quantity) !== 0);
  if (!rows.length) {
    ElMessage.warning('请先勾选有差异的行');
    return;
  }
  const warehouses = new Set(rows.map((r) => r.warehouse_id));
  if (warehouses.size > 1) {
    ElMessage.warning('一张盘点单只属于一个仓库，请只勾选同一仓库的行');
    return;
  }

  const basis = draftScope.value === 'batch' ? '批次余量合计' : '库位合计';
  const ok = await ElMessageBox.confirm(
    `将按「${basis}」预填 ${rows.length} 项的实盘数量，仅生成草稿，不会调整库存。` +
      '请在盘点单里逐项核对后走审核/完成。',
    '生成盘点单草稿',
    { confirmButtonText: '生成草稿', cancelButtonText: '取消', type: 'warning' },
  ).catch(() => null);
  if (!ok) return;

  checkDrafting.value = true;
  try {
    const res = await createCheckDraftFromReconcileApi({
      warehouse_id: rows[0]!.warehouse_id,
      goods_ids: rows.map((r) => r.goods_id),
      scope: draftScope.value,
    });
    ElMessage.success(
      `已生成盘点单 ${res.order_number}（${res.item_count} 项），请到「库存盘点」核对实盘数量`,
    );
    if (res.skipped.length) {
      ElMessage.warning(
        `${res.skipped.length} 个商品已在进行中的盘点单（如 ${res.skipped[0]!.sheet_number}），已跳过`,
      );
    }
    if (draftScope.value === 'batch') {
      await loadBatch();
    } else {
      await loadLocation();
    }
  } catch {
    ElMessage.error('生成盘点单失败');
  } finally {
    checkDrafting.value = false;
  }
}

function fmt(value: null | string | undefined) {
  const num = Number(value || 0);
  if (!num) return '0';
  return Number.isInteger(num)
    ? String(num)
    : num.toFixed(4).replace(/0+$/, '').replace(/\.$/, '');
}

async function loadWarehouses() {
  try {
    warehouses.value = (await getAllWarehouseApi()) || [];
  } catch (error) {
    console.error(error);
  }
}

async function loadLocation(resetPage = false) {
  if (resetPage) page.value = 1;
  locLoading.value = true;
  try {
    const res = await reconcileLocationStockApi({
      keyword: keyword.value || undefined,
      only_diff: onlyDiff.value,
      page: page.value,
      page_size: pageSize.value,
      warehouse_id: warehouseId.value || undefined,
    });
    locRows.value = res.items || [];
    locTotal.value = res.total || 0;
    if (res.summary) locSummary.value = res.summary;
  } catch (error) {
    console.error(error);
  } finally {
    locLoading.value = false;
  }
}

async function loadBatch(resetPage = false) {
  if (resetPage) page.value = 1;
  batchLoading.value = true;
  try {
    const res = await reconcileBatchStockApi({
      keyword: keyword.value || undefined,
      only_diff: onlyDiff.value,
      page: page.value,
      page_size: pageSize.value,
      warehouse_id: warehouseId.value || undefined,
    });
    batchRows.value = res.items || [];
    batchTotal.value = res.total || 0;
    if (res.summary) batchSummary.value = res.summary;
  } catch (error) {
    console.error(error);
  } finally {
    batchLoading.value = false;
  }
}

async function loadNegative() {
  negLoading.value = true;
  try {
    negData.value = await listNegativeStockApi({
      warehouse_id: warehouseId.value || undefined,
    });
  } catch (error) {
    console.error(error);
  } finally {
    negLoading.value = false;
  }
}

function reload(resetPage = false) {
  if (activeTab.value === 'location') return loadLocation(resetPage);
  if (activeTab.value === 'batch') return loadBatch(resetPage);
  if (activeTab.value === 'history') return loadHistory();
  return loadNegative();
}

const histScope = ref<'batch' | 'location'>('location');
const histLoading = ref(false);
const histCapturing = ref(false);
const histItems = ref<ReconcileSnapshot[]>([]);
/** 图表要时间升序，表格要时间降序，同一份数据两种顺序 */
const trendItems = ref<ReconcileSnapshot[]>([]);

async function loadHistory() {
  histLoading.value = true;
  try {
    const res = await getReconcileTrendApi({
      limit: 20,
      scope: histScope.value,
      warehouse_id: warehouseId.value || undefined,
    });
    const items = res.items || [];
    trendItems.value = items;
    histItems.value = items.slice().reverse();
  } catch (error) {
    console.error(error);
  } finally {
    histLoading.value = false;
  }
}

async function captureSnapshot() {
  if (histCapturing.value) return;
  histCapturing.value = true;
  try {
    await captureReconcileSnapshotApi({
      scope: histScope.value,
      warehouse_id: warehouseId.value || undefined,
    });
    ElMessage.success('已采集快照');
    await loadHistory();
  } catch {
    ElMessage.error('采集失败');
  } finally {
    histCapturing.value = false;
  }
}

const exporting = ref(false);

async function exportCurrent() {
  if (exporting.value) return;
  exporting.value = true;
  try {
    const filename = {
      location: '库位对账',
      batch: '批次对账',
      negative: '负库存',
    }[activeTab.value];
    let blob: Blob;
    if (activeTab.value === 'location') {
      blob = await exportLocationReconcileApi({
        keyword: keyword.value || undefined,
        only_diff: onlyDiff.value,
        warehouse_id: warehouseId.value || undefined,
      });
    } else if (activeTab.value === 'batch') {
      blob = await exportBatchReconcileApi({
        keyword: keyword.value || undefined,
        only_diff: onlyDiff.value,
        warehouse_id: warehouseId.value || undefined,
      });
    } else {
      blob = await exportNegativeStockApi({
        warehouse_id: warehouseId.value || undefined,
      });
    }
    const stamp = new Date().toISOString().slice(0, 10);
    triggerBlobDownload(blob, `${filename}-${stamp}.csv`);
  } catch {
    ElMessage.error('导出失败');
  } finally {
    exporting.value = false;
  }
}

function onTabChange() {
  page.value = 1;
  reload();
}

// S60：待办中心带参直达（tab / only_diff / warehouse_id / keyword）
// 非法值一律忽略回落默认，页面永远可用
const route = useRoute();

function applyRouteQuery() {
  const q = route.query;
  const tabs = ['batch', 'history', 'location', 'negative'];
  if (typeof q.tab === 'string' && tabs.includes(q.tab)) {
    activeTab.value = q.tab;
  }
  if (q.only_diff != null) {
    onlyDiff.value = q.only_diff !== '0' && q.only_diff !== 'false';
  }
  if (typeof q.warehouse_id === 'string' && q.warehouse_id) {
    warehouseId.value = q.warehouse_id;
  }
  if (typeof q.keyword === 'string' && q.keyword) {
    keyword.value = q.keyword;
  }
}

onMounted(async () => {
  applyRouteQuery();
  await loadWarehouses();
  await reload(true);
});
</script>

<template>
  <Page
    title="库存对账"
    description="三条只读核对口径：库位合计 vs 账面、批次余量 vs 账面、负库存巡检。正数差异为「有货未细分」（未落位/未挂批次），负数差异为「明细多于账面」。页面上任何操作都不直接改库存：差异行可开成盘点单草稿，走完盘点的审核/完成才会调整。"
  >
    <div class="mb-3 flex flex-wrap items-center gap-2">
      <ElSelect
        v-model="warehouseId"
        placeholder="全部仓库"
        clearable
        class="w-52"
        size="small"
        @change="reload(true)"
      >
        <ElOption
          v-for="w in warehouses"
          :key="w.id"
          :label="w.name"
          :value="w.id"
        />
      </ElSelect>
      <template v-if="activeTab === 'location' || activeTab === 'batch'">
        <ElInput
          v-model="keyword"
          placeholder="商品编号 / 名称"
          clearable
          class="w-56"
          size="small"
          @keyup.enter="reload(true)"
          @clear="reload(true)"
        />
        <ElButton size="small" type="primary" @click="reload(true)">查询</ElButton>
        <div class="flex items-center gap-2 text-xs text-gray-500">
          <span>只看差异</span>
          <ElSwitch v-model="onlyDiff" size="small" @change="reload(true)" />
        </div>
      </template>
      <template v-else-if="activeTab === 'negative'">
        <ElButton size="small" type="primary" @click="loadNegative">
          刷新
        </ElButton>
      </template>
      <template v-else>
        <ElSelect
          v-model="histScope"
          class="w-36"
          size="small"
          @change="loadHistory"
        >
          <ElOption label="库位对账" value="location" />
          <ElOption label="批次对账" value="batch" />
        </ElSelect>
        <ElButton
          size="small"
          type="primary"
          :loading="histCapturing"
          @click="captureSnapshot"
        >
          采集快照
        </ElButton>
        <ElButton size="small" @click="loadHistory">刷新</ElButton>
      </template>
      <ElButton
        v-if="
          (activeTab === 'location' || activeTab === 'batch') &&
          draftSelection.length
        "
        size="small"
        type="warning"
        :loading="checkDrafting"
        @click="createCheckDraft"
      >
        生成盘点单草稿（{{ draftSelection.length }}）
      </ElButton>
      <ElButton
        v-if="activeTab !== 'history'"
        size="small"
        :loading="exporting"
        @click="exportCurrent"
      >
        导出 CSV
      </ElButton>
    </div>

    <ElTabs v-model="activeTab" @tab-change="onTabChange">
      <ElTabPane label="库位对账" name="location">
        <div
          class="mb-3 flex flex-wrap items-center gap-6 rounded bg-gray-50 px-3 py-2 text-xs"
        >
          <span>库存行 <b>{{ locSummary.total_rows }}</b></span>
          <span
            >差异行
            <b class="text-orange-600">{{ locSummary.diff_rows }}</b></span
          >
          <span
            >未分位合计
            <b class="text-orange-600">{{ fmt(locSummary.unassigned_total) }}</b></span
          >
          <span
            >超分位合计
            <b class="text-red-600">{{ fmt(locSummary.over_total) }}</b></span
          >
          <span
            >负库存库位
            <b class="text-red-600">{{ locSummary.negative_location_count }}</b></span
          >
        </div>

        <ElAlert
          v-if="locSummary.diff_rows > 0"
          type="warning"
          :closable="false"
          show-icon
          class="mb-3"
          title="存在未落位差异"
          :description="`共 ${locSummary.diff_rows} 个「仓库+商品」的库位合计与账面不一致。未分位通常来自未指定库位的入库；超分位通常来自未指定库位的出库。补录库位或下一次带库位作业可逐步收敛。`"
        />

        <ElTable
          :data="locRows"
          border
          size="small"
          v-loading="locLoading"
          @selection-change="locSelection = $event"
        >
          <ElTableColumn
            type="selection"
            width="42"
            :selectable="(row: ReconcileRow) => Number(row.diff_quantity) !== 0"
          />
          <ElTableColumn prop="warehouse_name" label="仓库" width="140" />
          <ElTableColumn prop="goods_number" label="商品编号" width="140" />
          <ElTableColumn prop="goods_name" label="商品名称" min-width="180" />
          <ElTableColumn label="账面库存" width="110" align="right">
            <template #default="{ row }">{{ fmt(row.inventory_quantity) }}</template>
          </ElTableColumn>
          <ElTableColumn label="库位合计" width="110" align="right">
            <template #default="{ row }">{{ fmt(row.location_quantity) }}</template>
          </ElTableColumn>
          <ElTableColumn label="差异" width="110" align="right">
            <template #default="{ row }">
              <span
                :class="
                  Number(row.diff_quantity) > 0 ? 'text-orange-600' : 'text-red-600'
                "
              >
                {{ fmt(row.diff_quantity) }}
              </span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="状态" width="100" align="center">
            <template #default="{ row }">
              <ElTag :type="LOCATION_STATUS_TAG[row.status] || 'success'" size="small">
                {{ LOCATION_STATUS_TEXT[row.status] || '一致' }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn label="负库存库位" min-width="200">
            <template #default="{ row }">
              <template v-if="row.negative_locations?.length">
                <ElTag
                  v-for="loc in row.negative_locations"
                  :key="loc"
                  type="danger"
                  size="small"
                  class="mr-1"
                >
                  {{ loc }}
                </ElTag>
              </template>
              <span v-else class="text-gray-400">-</span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="操作" width="80" align="center">
            <template #default="{ row }">
              <ElButton link type="primary" @click="openTrace(row)">查因</ElButton>
            </template>
          </ElTableColumn>
        </ElTable>

        <div class="mt-3 flex justify-end">
          <ElPagination
            v-model:current-page="page"
            v-model:page-size="pageSize"
            :page-sizes="[20, 50, 100, 200]"
            :total="locTotal"
            layout="total, sizes, prev, pager, next"
            small
            @current-change="loadLocation()"
            @size-change="loadLocation(true)"
          />
        </div>
      </ElTabPane>

      <ElTabPane label="批次对账" name="batch">
        <div
          class="mb-3 flex flex-wrap items-center gap-6 rounded bg-gray-50 px-3 py-2 text-xs"
        >
          <span>有批次商品行 <b>{{ batchSummary.total_rows }}</b></span>
          <span
            >差异行
            <b class="text-orange-600">{{ batchSummary.diff_rows }}</b></span
          >
          <span
            >批次缺口合计
            <b class="text-orange-600">{{ fmt(batchSummary.gap_total) }}</b></span
          >
          <span
            >批次多出合计
            <b class="text-red-600">{{ fmt(batchSummary.extra_total) }}</b></span
          >
        </div>

        <ElAlert
          v-if="batchSummary.diff_rows > 0"
          type="warning"
          :closable="false"
          show-icon
          class="mb-3"
          title="批次余量与账面不一致"
          :description="`共 ${batchSummary.diff_rows} 个「仓库+商品」的批次余量合计与账面不一致。常见原因：未带批次出库/调拨、手工调整主库存、历史批次初始化不全。`"
        />

        <ElTable
          :data="batchRows"
          border
          size="small"
          v-loading="batchLoading"
          @selection-change="batchSelection = $event"
        >
          <ElTableColumn
            type="selection"
            width="42"
            :selectable="(row: BatchReconcileRow) => Number(row.diff_quantity) !== 0"
          />
          <ElTableColumn prop="warehouse_name" label="仓库" width="140" />
          <ElTableColumn prop="goods_number" label="商品编号" width="140" />
          <ElTableColumn prop="goods_name" label="商品名称" min-width="180" />
          <ElTableColumn label="账面库存" width="110" align="right">
            <template #default="{ row }">{{ fmt(row.inventory_quantity) }}</template>
          </ElTableColumn>
          <ElTableColumn label="批次合计" width="110" align="right">
            <template #default="{ row }">{{ fmt(row.batch_quantity) }}</template>
          </ElTableColumn>
          <ElTableColumn label="差异" width="110" align="right">
            <template #default="{ row }">
              <span
                :class="
                  Number(row.diff_quantity) > 0 ? 'text-orange-600' : 'text-red-600'
                "
              >
                {{ fmt(row.diff_quantity) }}
              </span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="状态" width="100" align="center">
            <template #default="{ row }">
              <ElTag :type="BATCH_STATUS_TAG[row.status] || 'success'" size="small">
                {{ BATCH_STATUS_TEXT[row.status] || '一致' }}
              </ElTag>
            </template>
          </ElTableColumn>
        </ElTable>

        <div class="mt-3 flex justify-end">
          <ElPagination
            v-model:current-page="page"
            v-model:page-size="pageSize"
            :page-sizes="[20, 50, 100, 200]"
            :total="batchTotal"
            layout="total, sizes, prev, pager, next"
            small
            @current-change="loadBatch()"
            @size-change="loadBatch(true)"
          />
        </div>
      </ElTabPane>

      <ElTabPane label="负库存" name="negative">
        <div v-loading="negLoading">
          <div class="mb-3 flex flex-wrap items-center gap-6 rounded bg-gray-50 px-3 py-2 text-xs">
            <span
              >主库存为负
              <b class="text-red-600">{{ negData.summary.inventory_count }}</b></span
            >
            <span
              >批次余量为负
              <b class="text-red-600">{{ negData.summary.batch_count }}</b></span
            >
          </div>

          <template v-if="negData.summary.inventory_count || negData.summary.batch_count">
            <ElAlert
              type="error"
              :closable="false"
              show-icon
              class="mb-3"
              title="出现负库存"
              description="主库存有强校验，正常应为空；出现通常意味着有绕过校验的写入路径。批次负数多为批次扣减与主库存扣减顺序不一致。"
            />
          </template>

          <div class="mb-2 text-xs font-medium text-gray-500">
            主库存为负（{{ negData.summary.inventory_count }}）
          </div>
          <ElTable :data="negData.inventory" border size="small" class="mb-4">
            <ElTableColumn prop="warehouse_name" label="仓库" width="140" />
            <ElTableColumn prop="goods_number" label="商品编号" width="140" />
            <ElTableColumn prop="goods_name" label="商品名称" min-width="180" />
            <ElTableColumn label="数量" width="120" align="right">
              <template #default="{ row }">
                <span class="text-red-600">{{ fmt(row.quantity) }}</span>
              </template>
            </ElTableColumn>
            <template #empty>
              <span class="text-gray-400">无</span>
            </template>
          </ElTable>

          <div class="mb-2 text-xs font-medium text-gray-500">
            批次余量为负（{{ negData.summary.batch_count }}）
          </div>
          <ElTable :data="negData.batches" border size="small">
            <ElTableColumn prop="warehouse_name" label="仓库" width="140" />
            <ElTableColumn prop="goods_number" label="商品编号" width="140" />
            <ElTableColumn prop="goods_name" label="商品名称" min-width="180" />
            <ElTableColumn prop="batch_number" label="批次" width="140" />
            <ElTableColumn label="余量" width="120" align="right">
              <template #default="{ row }">
                <span class="text-red-600">{{ fmt(row.quantity) }}</span>
              </template>
            </ElTableColumn>
            <template #empty>
              <span class="text-gray-400">无</span>
            </template>
          </ElTable>
        </div>
      </ElTabPane>

      <ElTabPane label="历史趋势" name="history">
        <ElAlert
          type="info"
          :closable="false"
          show-icon
          class="mb-3"
          title="快照只存汇总，不存明细"
          :description="`每次采集记录当时的核对行数、差异行数与差异合计，用于判断差异在收敛还是扩大。需要明细时回上面的 Tab 查实时数据。`"
        />

        <div class="mb-3 rounded border border-gray-200 p-2">
          <ReconcileTrendChart :items="trendItems" :loading="histLoading" />
        </div>

        <ElTable :data="histItems" border size="small" v-loading="histLoading">
          <ElTableColumn prop="captured_at" label="采集时间" width="140" />
          <ElTableColumn prop="warehouse_name" label="仓库" width="130" />
          <ElTableColumn prop="total_rows" label="核对行数" width="100" align="right" />
          <ElTableColumn label="差异行数" width="100" align="right">
            <template #default="{ row }">
              <span :class="row.diff_rows > 0 ? 'font-medium text-orange-600' : ''">
                {{ row.diff_rows }}
              </span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="较上次" width="120" align="center">
            <template #default="{ row }">
              <span v-if="row.diff_rows_delta === null || row.diff_rows_delta === undefined" class="text-gray-400">
                -
              </span>
              <ElTag
                v-else-if="row.diff_rows_delta < 0"
                type="success"
                size="small"
              >
                收敛 {{ row.diff_rows_delta }}
              </ElTag>
              <ElTag
                v-else-if="row.diff_rows_delta > 0"
                type="danger"
                size="small"
              >
                扩大 +{{ row.diff_rows_delta }}
              </ElTag>
              <span v-else class="text-gray-400">持平</span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="正向差异" width="120" align="right">
            <template #default="{ row }">{{ fmt(row.positive_total) }}</template>
          </ElTableColumn>
          <ElTableColumn label="负向差异" width="120" align="right">
            <template #default="{ row }">{{ fmt(row.negative_total) }}</template>
          </ElTableColumn>
          <ElTableColumn prop="captured_by" label="采集人" width="110" />
          <template #empty>
            <span class="text-gray-400">尚无快照，点「采集快照」记录当前差异</span>
          </template>
        </ElTable>
      </ElTabPane>
    </ElTabs>

    <ElDrawer
      v-model="traceVisible"
      size="760px"
      :title="`差异查因 · ${trace?.goods_name || ''}`"
    >
      <div v-loading="traceLoading">
        <template v-if="trace">
          <div class="mb-3 rounded border border-gray-100 bg-gray-50 px-3 py-2 text-xs">
            <div class="mb-1 text-sm font-medium text-gray-800">
              {{ trace.goods_number }} {{ trace.goods_name }} ·
              {{ trace.warehouse_name }}
            </div>
            <div class="flex flex-wrap gap-4 text-gray-600">
              <span>账面 {{ fmt(trace.book_quantity) }}</span>
              <span>库位合计 {{ fmt(trace.location_quantity) }}</span>
              <span
                :class="
                  Number(trace.diff_quantity) === 0
                    ? 'text-green-600'
                    : 'font-medium text-red-600'
                "
              >
                差异 {{ fmt(trace.diff_quantity) }}
              </span>
              <span class="text-gray-400">
                近 {{ trace.summary.flow_count }} 笔：入 {{ fmt(trace.summary.in_qty) }} /
                出 {{ fmt(trace.summary.out_qty) }} / 红冲 {{ trace.summary.reversed_count }}
              </span>
            </div>
          </div>

          <ElAlert
            v-if="trace.summary.broken_count > 0"
            type="error"
            :closable="false"
            show-icon
            class="mb-3"
            :title="`流水链断开 ${trace.summary.broken_count} 处`"
            description="标红行的「变动前」与上一笔「变动后」不符：从这一笔起，账面已无法由流水还原，最可能的原因是漏记或被改过。"
          />

          <div class="mb-2 text-sm font-medium">库位分布</div>
          <ElTable :data="trace.locations" border size="small" max-height="180" class="mb-4">
            <ElTableColumn label="库位" min-width="180">
              <template #default="{ row }">
                {{ row.location_code || '未分位' }}
                <span class="text-xs text-gray-400">{{ row.location_name }}</span>
              </template>
            </ElTableColumn>
            <ElTableColumn label="数量" width="120" align="right">
              <template #default="{ row }">
                <span :class="Number(row.quantity) < 0 ? 'text-red-600' : ''">
                  {{ fmt(row.quantity) }}
                </span>
              </template>
            </ElTableColumn>
            <template #empty>
              <span class="text-xs text-gray-400">
                没有任何库位记录：库位合计为 0，差异等于全部账面库存
              </span>
            </template>
          </ElTable>

          <div class="mb-2 text-sm font-medium">最近流水（时间倒序）</div>
          <ElTable :data="trace.flows" border size="small" max-height="360">
            <ElTableColumn prop="flow_date" label="时间" width="130" />
            <ElTableColumn prop="order_number" label="单据" width="140" />
            <ElTableColumn prop="business_type_display" label="业务" width="100" />
            <ElTableColumn label="变动" width="90" align="right">
              <template #default="{ row }">
                <span :class="Number(row.change_quantity) > 0 ? 'text-green-600' : 'text-red-600'">
                  {{ Number(row.change_quantity) > 0 ? '+' : '' }}{{ fmt(row.change_quantity) }}
                </span>
              </template>
            </ElTableColumn>
            <ElTableColumn label="变动前" width="90" align="right">
              <template #default="{ row }">{{ fmt(row.before_quantity) }}</template>
            </ElTableColumn>
            <ElTableColumn label="变动后" width="90" align="right">
              <template #default="{ row }">{{ fmt(row.after_quantity) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="location_code" label="库位" width="90" />
            <ElTableColumn label="标记" width="100">
              <template #default="{ row }">
                <ElTag v-if="row.broken" type="danger" size="small">断链</ElTag>
                <ElTag v-if="row.is_reversed" type="warning" size="small">已红冲</ElTag>
                <span
                  v-if="!row.broken && !row.is_reversed"
                  class="text-xs text-gray-300"
                >
                  -
                </span>
              </template>
            </ElTableColumn>
            <template #empty>
              <span class="text-xs text-gray-400">该仓库没有此商品的流水记录</span>
            </template>
          </ElTable>

          <div class="mt-3 text-xs text-gray-400">
            查因只读，不生成调整单。若确认是漏记，请在来源单据补录；若确认是实盘差异，待调整单规则确定后走审批。
          </div>
        </template>
        <div v-else-if="!traceLoading" class="text-sm text-gray-400">暂无数据</div>
      </div>
    </ElDrawer>
  </Page>
</template>

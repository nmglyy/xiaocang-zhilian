<script lang="ts" setup>
import type {
  DashboardOverview,
  DashboardWarningDetail,
  DashboardRankingItem,
  DashboardTodoItem,
  DashboardWarningCard,
} from '#/api/core/dashboard';
import type { AnalysisOverviewItem } from '@vben/common-ui';
import type { TabOption } from '@vben/types';

import { computed, onMounted, ref } from 'vue';

import {
  AnalysisChartCard,
  AnalysisChartsTabs,
  AnalysisOverview,
} from '@vben/common-ui';
import {
  SvgBellIcon,
  SvgCakeIcon,
  SvgCardIcon,
  SvgDownloadIcon,
} from '@vben/icons';

import { ElEmpty, ElTag } from 'element-plus';

import {
  getDashboardWarningDetailsApi,
  getDashboardOverviewApi,
  getDashboardRankingsApi,
  getDashboardTodosApi,
  getDashboardTrendsApi,
  getDashboardWarningsApi,
} from '#/api/core/dashboard';

import WorkspaceTrends from './workspace-trends.vue';
import WorkspaceWarnings from './workspace-warnings.vue';

const overview = ref<DashboardOverview>({
  today_sales_amount: 0,
  today_purchase_amount: 0,
  today_receipt_amount: 0,
  today_payment_amount: 0,
  inventory_amount: 0,
  inventory_quantity: 0,
  receivable_amount: 0,
  payable_amount: 0,
  todo_count: 0,
  sales_order_count: 0,
  purchase_order_count: 0,
});

const warningCards = ref<DashboardWarningCard[]>([]);
const warningItems = ref<DashboardWarningDetail[]>([]);
const todos = ref<DashboardTodoItem[]>([]);
const topGoods = ref<DashboardRankingItem[]>([]);
const topClients = ref<DashboardRankingItem[]>([]);
const topSuppliers = ref<DashboardRankingItem[]>([]);
const trendDays = ref(30);
const trendPoints = ref<any[]>([]);
const loading = ref(false);
const warningLoading = ref(false);
const warningCurrentPage = ref(1);
const warningPageSize = ref(10);
const warningTotal = ref(0);

const safeWarningCards = computed(() =>
  Array.isArray(warningCards.value) ? warningCards.value : [],
);
const safeWarningItems = computed(() =>
  Array.isArray(warningItems.value) ? warningItems.value : [],
);
const safeTodos = computed(() => (Array.isArray(todos.value) ? todos.value : []));
const safeTrendPoints = computed(() =>
  Array.isArray(trendPoints.value) ? trendPoints.value : [],
);
const safeTopGoods = computed(() =>
  Array.isArray(topGoods.value) ? topGoods.value : [],
);
const safeTopClients = computed(() =>
  Array.isArray(topClients.value) ? topClients.value : [],
);
const safeTopSuppliers = computed(() =>
  Array.isArray(topSuppliers.value) ? topSuppliers.value : [],
);

function toNumber(value: unknown) {
  const num = Number(value ?? 0);
  return Number.isFinite(num) ? num : 0;
}

const overviewItems = computed<AnalysisOverviewItem[]>(() => [
  {
    icon: SvgCardIcon,
    title: '今日销售额',
    totalTitle: '销售订单数',
    totalValue: toNumber(overview.value.sales_order_count),
    value: toNumber(overview.value.today_sales_amount),
  },
  {
    icon: SvgCakeIcon,
    title: '今日采购额',
    totalTitle: '采购订单数',
    totalValue: toNumber(overview.value.purchase_order_count),
    value: toNumber(overview.value.today_purchase_amount),
  },
  {
    icon: SvgDownloadIcon,
    title: '待收金额',
    totalTitle: '今日收款',
    totalValue: toNumber(overview.value.today_receipt_amount),
    value: toNumber(overview.value.receivable_amount),
  },
  {
    icon: SvgBellIcon,
    title: '待付金额',
    totalTitle: '待审批单据',
    totalValue: toNumber(overview.value.todo_count),
    value: toNumber(overview.value.payable_amount),
  },
]);

const chartTabs: TabOption[] = [
  {
    label: '经营趋势',
    value: 'trends',
  },
  {
    label: '风险预警',
    value: 'warnings',
  },
];

function formatMoney(value?: number) {
  return Number(value || 0).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

async function loadOverview() {
  loading.value = true;
  try {
    overview.value = await getDashboardOverviewApi();
  } finally {
    loading.value = false;
  }
}

async function loadSecondaryDashboard() {
  const [warningRes, todoRes, trendRes, rankingRes] = await Promise.all([
    getDashboardWarningsApi(),
    getDashboardTodosApi({ limit: 8 }),
    getDashboardTrendsApi({ days: trendDays.value }),
    getDashboardRankingsApi({ limit: 5 }),
  ]);
  warningCards.value = Array.isArray(warningRes?.cards) ? warningRes.cards : [];
  todos.value = Array.isArray(todoRes?.items) ? todoRes.items : [];
  trendPoints.value = Array.isArray(trendRes?.points) ? trendRes.points : [];
  topGoods.value = Array.isArray(rankingRes?.top_goods) ? rankingRes.top_goods : [];
  topClients.value = Array.isArray(rankingRes?.top_clients) ? rankingRes.top_clients : [];
  topSuppliers.value = Array.isArray(rankingRes?.top_suppliers)
    ? rankingRes.top_suppliers
    : [];
}

async function loadDashboard() {
  await loadOverview();
  await loadSecondaryDashboard();
}

function scheduleIdle(task: () => void) {
  if (typeof requestIdleCallback !== 'undefined') {
    requestIdleCallback(() => task(), { timeout: 2500 });
  } else {
    setTimeout(task, 100);
  }
}

async function loadWarningDetails() {
  warningLoading.value = true;
  try {
    const res = await getDashboardWarningDetailsApi({
      key: 'all',
      page: warningCurrentPage.value,
      pageSize: warningPageSize.value,
    });
    warningItems.value = Array.isArray(res?.items) ? res.items : [];
    warningTotal.value = Number(res?.total || 0);
  } finally {
    warningLoading.value = false;
  }
}

function handleWarningPageChange(page: number) {
  warningCurrentPage.value = page;
  void loadWarningDetails();
}

function handleWarningPageSizeChange(size: number) {
  warningPageSize.value = size;
  warningCurrentPage.value = 1;
  void loadWarningDetails();
}

async function handleChangeTrendDays(days: number) {
  if (trendDays.value === days) {
    return;
  }
  trendDays.value = days;
  await loadDashboard();
}

onMounted(async () => {
  // 首屏只拉概览卡片；趋势/预警/待办等空闲后再加载
  await loadOverview();
  scheduleIdle(() => {
    void loadSecondaryDashboard();
    void loadWarningDetails();
  });
});
</script>

<template>
  <div class="p-3">
    <AnalysisOverview :items="overviewItems" />

    <AnalysisChartsTabs :tabs="chartTabs" class="mt-5">
      <template #trends>
        <WorkspaceTrends
          :overview="overview"
          :points="safeTrendPoints"
          :trend-days="trendDays"
          @change-days="handleChangeTrendDays"
        />
      </template>

      <template #warnings>
        <WorkspaceWarnings
          :cards="safeWarningCards"
          :items="safeWarningItems"
          :loading="warningLoading"
          :current-page="warningCurrentPage"
          :page-size="warningPageSize"
          :total="warningTotal"
          @page-change="handleWarningPageChange"
          @page-size-change="handleWarningPageSizeChange"
        />
      </template>
    </AnalysisChartsTabs>

    <div class="mt-5 w-full md:flex">
      <AnalysisChartCard class="mt-5 md:mr-4 md:mt-0 md:w-1/3" title="待办单据">
        <div v-if="safeTodos.length" class="list-block">
          <div v-for="item in safeTodos" :key="item.ticket_id" class="list-item">
            <div class="list-title">{{ item.title }}</div>
            <div class="list-subtitle">
              {{ item.workflow_name }} / {{ item.state_name }}
            </div>
            <div class="list-meta">
              <span>{{ item.business_number || item.business_id || '未绑定编号' }}</span>
              <ElTag size="small" type="warning">
                {{ item.business_status || 'pending' }}
              </ElTag>
            </div>
          </div>
        </div>
        <ElEmpty v-else description="当前没有待审批单据" />
      </AnalysisChartCard>

      <AnalysisChartCard class="mt-5 md:mr-4 md:mt-0 md:w-1/3" title="热销商品">
        <div v-if="safeTopGoods.length" class="rank-block">
          <div v-for="item in safeTopGoods" :key="item.label" class="rank-item">
            <span>{{ item.label }}</span>
            <strong>{{ formatMoney(item.amount) }}</strong>
          </div>
        </div>
        <ElEmpty v-else description="暂无排行数据" />
      </AnalysisChartCard>

      <AnalysisChartCard class="mt-5 md:mt-0 md:w-1/3" title="往来排行">
        <div class="rank-section">
          <div class="rank-section-title">重点客户</div>
          <div v-if="safeTopClients.length" class="rank-block compact">
            <div v-for="item in safeTopClients" :key="item.label" class="rank-item">
              <span>{{ item.label }}</span>
              <strong>{{ formatMoney(item.amount) }}</strong>
            </div>
          </div>
          <ElEmpty v-else description="暂无客户排行" :image-size="50" />
        </div>

        <div class="rank-section">
          <div class="rank-section-title">重点供应商</div>
          <div v-if="safeTopSuppliers.length" class="rank-block compact">
            <div v-for="item in safeTopSuppliers" :key="item.label" class="rank-item">
              <span>{{ item.label }}</span>
              <strong>{{ formatMoney(item.amount) }}</strong>
            </div>
          </div>
          <ElEmpty v-else description="暂无供应商排行" :image-size="50" />
        </div>
      </AnalysisChartCard>
    </div>
  </div>
</template>

<style scoped>
.list-block,
.rank-block {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.list-item {
  border-bottom: 1px solid var(--el-border-color-lighter);
  padding-bottom: 12px;
}

.list-item:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.list-title {
  color: var(--el-text-color-primary);
  font-weight: 600;
  line-height: 1.5;
}

.list-subtitle {
  margin-top: 4px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.list-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 8px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.rank-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--el-border-color-lighter);
  color: var(--el-text-color-regular);
}

.rank-item:last-child {
  padding-bottom: 0;
  border-bottom: none;
}

.rank-item strong {
  color: var(--el-text-color-primary);
}

.rank-section + .rank-section {
  margin-top: 18px;
}

.rank-section-title {
  margin-bottom: 10px;
  color: var(--el-text-color-primary);
  font-size: 13px;
  font-weight: 600;
}

.compact {
  gap: 10px;
}
</style>

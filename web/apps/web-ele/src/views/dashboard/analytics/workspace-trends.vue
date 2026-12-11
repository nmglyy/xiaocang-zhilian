<script lang="ts" setup>
import type { DashboardOverview, DashboardTrendPoint } from '#/api/core/dashboard';
import type { EchartsUIType } from '@vben/plugins/echarts';

import { nextTick, onMounted, onUpdated, ref } from 'vue';

import { EchartsUI, useEcharts } from '@vben/plugins/echarts';

import { ElButton } from 'element-plus';

interface Props {
  overview: DashboardOverview;
  points: DashboardTrendPoint[];
  trendDays: number;
}

const props = defineProps<Props>();

const emit = defineEmits<{
  changeDays: [days: number];
}>();

const chartRef = ref<EchartsUIType>();
const { renderEcharts } = useEcharts(chartRef);

function formatMoney(value?: number) {
  return Number(value || 0).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function formatDateLabel(value?: string) {
  if (!value) return '-';
  return value.slice(5, 10);
}

function renderChart() {
  if (!chartRef.value || props.points.length === 0) return;
  renderEcharts({
    color: ['#1677ff', '#13c2c2', '#faad14', '#f5222d'],
    grid: {
      bottom: 24,
      containLabel: true,
      left: 12,
      right: 12,
      top: 36,
    },
    legend: {
      top: 0,
    },
    tooltip: {
      trigger: 'axis',
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: props.points.map((item) => formatDateLabel(item.date)),
    },
    yAxis: {
      type: 'value',
    },
    series: [
      {
        name: '销售',
        type: 'line',
        smooth: true,
        data: props.points.map((item) => item.sales_amount),
      },
      {
        name: '采购',
        type: 'line',
        smooth: true,
        data: props.points.map((item) => item.purchase_amount),
      },
      {
        name: '收款',
        type: 'line',
        smooth: true,
        data: props.points.map((item) => item.receipt_amount),
      },
      {
        name: '付款',
        type: 'line',
        smooth: true,
        data: props.points.map((item) => item.payment_amount),
      },
    ],
  });
}

onMounted(async () => {
  await nextTick();
  renderChart();
});

onUpdated(async () => {
  await nextTick();
  renderChart();
});
</script>

<template>
  <div class="dashboard-tab-panel">
    <div class="panel-toolbar">
      <div class="panel-meta">
        <div class="panel-title">近 {{ trendDays }} 天采购、销售与收付款走势</div>
        <div class="panel-subtitle">
          库存金额 {{ formatMoney(overview.inventory_amount) }}，库存数量
          {{ overview.inventory_quantity.toFixed(2) }}
        </div>
      </div>
      <div class="panel-actions">
        <ElButton :type="trendDays === 7 ? 'primary' : 'default'" text @click="emit('changeDays', 7)">
          近7天
        </ElButton>
        <ElButton :type="trendDays === 30 ? 'primary' : 'default'" text @click="emit('changeDays', 30)">
          近30天
        </ElButton>
        <ElButton :type="trendDays === 60 ? 'primary' : 'default'" text @click="emit('changeDays', 60)">
          近60天
        </ElButton>
      </div>
    </div>
    <EchartsUI ref="chartRef" class="chart-area" />
  </div>
</template>

<style scoped>
.dashboard-tab-panel {
  min-height: 360px;
}

.panel-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.panel-title {
  color: var(--el-text-color-primary);
  font-size: 16px;
  font-weight: 600;
}

.panel-subtitle {
  margin-top: 4px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.panel-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.chart-area {
  height: 320px;
}

@media (max-width: 768px) {
  .panel-toolbar {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>

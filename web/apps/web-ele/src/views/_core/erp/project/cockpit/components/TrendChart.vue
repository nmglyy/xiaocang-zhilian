<script lang="ts" setup>
import type { ProjectPortfolioTrend } from '#/api/core/erp-project';

import { computed, nextTick, onMounted, watch } from 'vue';

import { EchartsUI } from '@vben/plugins/echarts';

import {
  CHART_HEIGHT,
  formatMoney,
  tooltipStyle,
  useChartPalette,
  useThemedChart,
} from '../use-cockpit-charts';

const props = defineProps<{
  loading?: boolean;
  trend?: ProjectPortfolioTrend | null;
}>();

const palette = useChartPalette();

const months = computed(() => props.trend?.months || []);
const hasData = computed(() =>
  months.value.some(
    (row) => row.revenue !== 0 || row.cost !== 0 || row.expense !== 0,
  ),
);

/** 预算只有年度粒度，折成月均是唯一不失真的参考线口径，标签里明确写「月均」。 */
const monthlyBudget = computed(() => {
  const total = Number(props.trend?.budget_expenditure_total || 0);
  return total > 0 ? total / 12 : 0;
});

const { chartRef, draw } = useThemedChart(() => {
  const colors = palette.value;
  const labels = months.value.map((row) => row.month.slice(2));
  const revenue = months.value.map((row) => Number(row.revenue.toFixed(2)));
  const cost = months.value.map((row) => Number(row.cost.toFixed(2)));
  const expense = months.value.map((row) => Number(row.expense.toFixed(2)));

  const series: any[] = [
    {
      name: '收入',
      type: 'line',
      smooth: true,
      symbol: 'circle',
      symbolSize: 6,
      showSymbol: false,
      data: revenue,
      lineStyle: { width: 2.5, color: colors.revenue },
      itemStyle: { color: colors.revenue },
      areaStyle: {
        opacity: 0.22,
        color: {
          type: 'linear',
          x: 0,
          y: 0,
          x2: 0,
          y2: 1,
          colorStops: [
            { offset: 0, color: colors.revenue },
            { offset: 1, color: 'rgba(34,211,238,0)' },
          ],
        },
      },
    },
    {
      name: '成本',
      type: 'line',
      smooth: true,
      showSymbol: false,
      data: cost,
      lineStyle: { width: 2, color: colors.cost },
      itemStyle: { color: colors.cost },
    },
    {
      name: '费用',
      type: 'line',
      smooth: true,
      showSymbol: false,
      data: expense,
      lineStyle: { width: 2, color: colors.expense, type: 'dashed' },
      itemStyle: { color: colors.expense },
    },
  ];

  if (monthlyBudget.value > 0) {
    series[0].markLine = {
      silent: true,
      symbol: 'none',
      label: {
        formatter: `月均预算 ${formatMoney(monthlyBudget.value)}`,
        color: colors.budget,
        fontSize: 11,
        position: 'insideEndTop',
      },
      lineStyle: { color: colors.budget, type: 'dotted', width: 1.5 },
      data: [{ yAxis: Number(monthlyBudget.value.toFixed(2)) }],
    };
  }

  return {
    grid: { left: 8, right: 16, top: 32, bottom: 8, containLabel: true },
    tooltip: {
      trigger: 'axis',
      ...tooltipStyle(colors),
      axisPointer: { type: 'line', lineStyle: { color: colors.axis } },
      valueFormatter: (value: any) => formatMoney(Number(value || 0)),
    },
    legend: {
      top: 0,
      right: 0,
      icon: 'roundRect',
      itemWidth: 10,
      itemHeight: 4,
      textStyle: { color: colors.text, fontSize: 12 },
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: labels,
      axisLine: { lineStyle: { color: colors.axis } },
      axisTick: { show: false },
      axisLabel: { color: colors.text, fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: colors.split, type: 'dashed' } },
      axisLabel: {
        color: colors.text,
        fontSize: 11,
        formatter: (value: number) => formatMoney(value),
      },
    },
    series,
  };
});

function renderIfReady() {
  // 图表用 v-if 挂载：没有数据时不渲染，避免对隐藏容器做无意义的重试
  if (hasData.value) draw();
}

onMounted(renderIfReady);
watch([months, hasData], () => nextTick(renderIfReady), { deep: true });
</script>

<template>
  <div class="relative h-full">
    <EchartsUI
      v-if="hasData"
      ref="chartRef"
      :height="CHART_HEIGHT"
      class="w-full"
      aria-label="近十二个月收入、成本、费用趋势"
    />
    <div
      v-if="!hasData"
      class="flex h-[300px] flex-col items-center justify-center gap-1 text-xs text-muted-foreground"
    >
      <span class="text-sm font-medium text-slate-400">暂无项目损益数据</span>
      <span>项目凭证过账后，这里会按月汇总收入与成本</span>
    </div>
  </div>
</template>

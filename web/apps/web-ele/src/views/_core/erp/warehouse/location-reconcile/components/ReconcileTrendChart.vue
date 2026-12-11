<script lang="ts" setup>
import type { EChartsOption } from 'echarts';
import type { EchartsUIType } from '@vben/plugins/echarts';

import type { ReconcileSnapshot } from '#/api/core/erp-wms';

import { computed, nextTick, onMounted, ref, watch } from 'vue';

import { usePreferences } from '@vben/preferences';
import { useEcharts } from '@vben/plugins/echarts';

const props = defineProps<{
  items: ReconcileSnapshot[];
  loading?: boolean;
}>();

const chartRef = ref<EchartsUIType>();
const { renderEcharts } = useEcharts(chartRef);
const { isDark } = usePreferences();

/** 至少两条快照才能看出「变化」，单条只画柱子没有趋势意义。 */
const hasTrend = computed(() => props.items.length >= 2);

function draw() {
  if (!hasTrend.value) return;
  const dark = isDark.value;
  const text = dark ? '#c7d2e5' : '#475569';
  const axis = dark ? 'rgba(148,163,184,0.38)' : 'rgba(100,116,139,0.28)';
  const split = dark ? 'rgba(148,163,184,0.14)' : 'rgba(100,116,139,0.12)';
  const rowsColor = '#4f6bff';
  const diffColor = '#f59e0b';

  // 后端 trend 返回升序，这里直接用；标签只留 MM-DD HH:mm，避免横轴拥挤
  const labels = props.items.map((row) => row.captured_at.slice(5));
  const diffRows = props.items.map((row) => row.diff_rows);
  const positive = props.items.map((row) => Number(row.positive_total || 0));

  const option: EChartsOption = {
    grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
    tooltip: {
      trigger: 'axis',
      backgroundColor: dark ? 'rgba(15,20,36,0.94)' : 'rgba(255,255,255,0.97)',
      borderColor: dark ? 'rgba(79,107,255,0.5)' : 'rgba(79,107,255,0.22)',
      borderWidth: 1,
      textStyle: { color: dark ? '#e6eaf5' : '#0f172a', fontSize: 12 },
      extraCssText: 'backdrop-filter: blur(6px);border-radius:10px;',
    },
    legend: {
      top: 0,
      right: 0,
      icon: 'roundRect',
      itemWidth: 10,
      itemHeight: 4,
      textStyle: { color: text, fontSize: 12 },
    },
    xAxis: {
      type: 'category',
      data: labels,
      axisLine: { lineStyle: { color: axis } },
      axisTick: { show: false },
      axisLabel: { color: text, fontSize: 11 },
    },
    yAxis: [
      {
        type: 'value',
        name: '差异行数',
        nameTextStyle: { color: text, fontSize: 11 },
        splitLine: { lineStyle: { color: split, type: 'dashed' } },
        axisLabel: { color: text, fontSize: 11 },
      },
      {
        type: 'value',
        name: '正向差异',
        nameTextStyle: { color: text, fontSize: 11 },
        splitLine: { show: false },
        axisLabel: { color: text, fontSize: 11 },
      },
    ],
    series: [
      {
        name: '差异行数',
        type: 'bar',
        barMaxWidth: 26,
        data: diffRows,
        itemStyle: { color: rowsColor, borderRadius: [4, 4, 0, 0] },
      },
      {
        name: '正向差异合计',
        type: 'line',
        yAxisIndex: 1,
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        data: positive,
        lineStyle: { width: 2, color: diffColor },
        itemStyle: { color: diffColor },
      },
    ],
  };
  return renderEcharts(option);
}

onMounted(() => nextTick(draw));
watch(
  [() => props.items, isDark],
  () => nextTick(draw),
  { deep: true },
);
</script>

<template>
  <div v-loading="loading" class="relative h-[280px] w-full">
    <EchartsUI v-if="hasTrend" ref="chartRef" height="280px" class="w-full" />
    <div
      v-else
      class="flex h-full flex-col items-center justify-center gap-1 text-xs text-gray-400"
    >
      <span class="text-sm font-medium text-gray-400">快照不足两条，暂无趋势</span>
      <span>每天采集一次，两天后即可看到差异是在收敛还是扩大</span>
    </div>
  </div>
</template>

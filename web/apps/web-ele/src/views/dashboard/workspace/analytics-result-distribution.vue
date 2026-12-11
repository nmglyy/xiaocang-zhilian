<script lang="ts" setup>
import type { EchartsUIType } from '@vben/plugins/echarts';

import { nextTick, onMounted, onUpdated, ref } from 'vue';

import { EchartsUI, useEcharts } from '@vben/plugins/echarts';

const props = defineProps<{
  resultMap: Record<string, number>;
}>();

const chartRef = ref<EchartsUIType>();
const { renderEcharts } = useEcharts(chartRef);

function renderChart() {
  if (!chartRef.value) return;
  const data = [
    { name: '通过', value: Number(props.resultMap.approved || 0) },
    { name: '驳回', value: Number(props.resultMap.rejected || 0) },
    { name: '转交', value: Number(props.resultMap.transferred || 0) },
  ];
  renderEcharts({
    color: ['#16a34a', '#dc2626', '#2563eb'],
    tooltip: {
      trigger: 'axis',
    },
    grid: {
      bottom: 12,
      containLabel: true,
      left: 12,
      right: 12,
      top: 24,
    },
    xAxis: {
      type: 'category',
      data: data.map((item) => item.name),
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
    },
    series: [
      {
        type: 'bar',
        barMaxWidth: 72,
        data: data.map((item) => item.value),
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
  <EchartsUI ref="chartRef" />
</template>

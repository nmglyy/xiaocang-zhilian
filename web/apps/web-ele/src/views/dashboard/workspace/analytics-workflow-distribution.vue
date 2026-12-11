<script lang="ts" setup>
import type { EchartsUIType } from '@vben/plugins/echarts';

import { nextTick, onMounted, onUpdated, ref } from 'vue';

import { EchartsUI, useEcharts } from '@vben/plugins/echarts';

interface WorkflowStatItem {
  workflow_id: string;
  workflow_name: string;
  todo: number;
  done: number;
  created: number;
}

const props = defineProps<{
  items: WorkflowStatItem[];
}>();

const chartRef = ref<EchartsUIType>();
const { renderEcharts } = useEcharts(chartRef);

function renderChart() {
  if (!chartRef.value) return;
  const chartData = props.items.map((item) => ({
    name: item.workflow_name || item.workflow_id,
    value: Number(item.todo || 0) + Number(item.done || 0) + Number(item.created || 0),
  }));
  renderEcharts({
    tooltip: {
      trigger: 'item',
    },
    legend: {
      bottom: '0%',
      left: 'center',
    },
    series: [
      {
        radius: ['42%', '68%'],
        type: 'pie',
        data: chartData,
        avoidLabelOverlap: true,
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

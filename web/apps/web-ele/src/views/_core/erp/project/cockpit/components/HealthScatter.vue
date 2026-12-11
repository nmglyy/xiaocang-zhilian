<script lang="ts" setup>
import type { PortfolioProjectRow } from '../types';

import { computed, nextTick, onMounted, watch } from 'vue';

import { usePreferences } from '@vben/preferences';
import { EchartsUI } from '@vben/plugins/echarts';

import {
  CHART_HEIGHT,
  tooltipStyle,
  useChartPalette,
  useThemedChart,
} from '../use-cockpit-charts';
import { healthLevel } from '../types';

const props = defineProps<{ projects: PortfolioProjectRow[] }>();

const emit = defineEmits<{ (e: 'open', id: string): void }>();

const palette = useChartPalette();

const rows = computed(() => props.projects || []);

const { chartRef, draw, getChartInstance } = useThemedChart(() => {
  const colors = palette.value;
  const levelColor = {
    healthy: colors.healthy,
    warning: colors.warning,
    danger: colors.danger,
  };

  return {
    grid: { left: 8, right: 18, top: 26, bottom: 8, containLabel: true },
    tooltip: {
      ...tooltipStyle(colors),
      formatter: (params: any) => {
        const [progress, health, alerts] = params.value;
        return [
          `<b>${params.data.code}</b> ${params.data.name}`,
          `进度 ${progress}% · 健康 ${health} 分`,
          `开放预警 ${alerts} 条`,
        ].join('<br/>');
      },
    },
    xAxis: {
      type: 'value',
      name: '进度%',
      nameTextStyle: { color: colors.text, fontSize: 11 },
      min: 0,
      max: 100,
      splitLine: { lineStyle: { color: colors.split, type: 'dashed' } },
      axisLabel: { color: colors.text, fontSize: 11 },
      axisLine: { lineStyle: { color: colors.axis } },
    },
    yAxis: {
      type: 'value',
      name: '健康分',
      nameTextStyle: { color: colors.text, fontSize: 11 },
      min: 0,
      max: 100,
      splitLine: { lineStyle: { color: colors.split, type: 'dashed' } },
      axisLabel: { color: colors.text, fontSize: 11 },
      axisLine: { lineStyle: { color: colors.axis } },
    },
    series: [
      {
        type: 'scatter',
        symbolSize: (value: number[]) =>
          Math.min(38, 12 + Number(value[2] || 0) * 4),
        itemStyle: { opacity: 0.82, borderWidth: 1, borderColor: '#ffffff' },
        emphasis: { scale: 1.15 },
        data: rows.value.map((row) => ({
          value: [
            Number(row.progress_pct || 0),
            Number(row.health || 0),
            Number(row.open_alerts || 0),
          ],
          name: row.name,
          code: row.code,
          id: row.id,
          itemStyle: {
            color: levelColor[healthLevel(row.health)],
          },
        })),
        markArea: {
          silent: true,
          itemStyle: { color: 'rgba(239,68,68,0.06)' },
          label: {
            show: true,
            position: 'insideTopLeft',
            color: colors.danger,
            fontSize: 10,
            formatter: '危险区（健康<60）',
          },
          data: [[{ yAxis: 0 }, { yAxis: 60 }]],
        },
      },
    ],
  };
});

async function render() {
  await draw();
  const instance = getChartInstance();
  if (!instance) return;
  instance.off('click');
  instance.on('click', (params: any) => {
    const row = rows.value[params.dataIndex];
    if (row?.id) emit('open', row.id);
  });
}

function renderIfReady() {
  if (rows.value.length > 0) render();
}

const { isDark } = usePreferences();

onMounted(renderIfReady);
watch(rows, () => nextTick(renderIfReady), { deep: true });
// 主题切换会重建 ECharts 实例，点击监听需要重新挂载
watch(isDark, () => nextTick(renderIfReady));
</script>

<template>
  <div class="relative h-full">
    <EchartsUI
      v-if="rows.length > 0"
      ref="chartRef"
      :height="CHART_HEIGHT"
      class="w-full"
      aria-label="项目进度与健康度分布，点击气泡进入项目详情"
    />
    <div
      v-if="rows.length === 0"
      class="flex h-[300px] items-center justify-center text-xs text-muted-foreground"
    >
      暂无可分析的项目健康数据
    </div>
  </div>
</template>

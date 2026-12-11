<script lang="ts" setup>
import type { ProjectResourcePerson } from '#/api/core/erp-project';

import { computed, nextTick, onMounted, watch } from 'vue';

import { EchartsUI } from '@vben/plugins/echarts';

import {
  CHART_HEIGHT,
  tooltipStyle,
  useChartPalette,
  useThemedChart,
} from '../use-cockpit-charts';

const props = defineProps<{ people: ProjectResourcePerson[] }>();

const palette = useChartPalette();

/** 只画负载最高的 8 人，避免条形图在高分屏上挤成一条线。 */
const rows = computed(() =>
  [...(props.people || [])]
    .sort((a, b) => Number(b.load_pct || 0) - Number(a.load_pct || 0))
    .slice(0, 8)
    .reverse(),
);

const { chartRef, draw } = useThemedChart(() => {
  const colors = palette.value;
  return {
    grid: { left: 8, right: 46, top: 8, bottom: 8, containLabel: true },
    tooltip: {
      ...tooltipStyle(colors),
      formatter: (params: any) => {
        const row = rows.value[params.dataIndex];
        if (!row) return '';
        return [
          `<b>${row.user_name}</b>`,
          `负载 ${row.load_pct}% · 工时 ${Number(row.total_hours).toFixed(1)}h`,
          `跨 ${row.project_count} 个项目 · 在办 WBS ${row.wbs_owner_count}`,
        ].join('<br/>');
      },
    },
    xAxis: {
      type: 'value',
      max: (value: { max: number }) => Math.max(120, Math.ceil(value.max / 20) * 20),
      splitLine: { lineStyle: { color: colors.split, type: 'dashed' } },
      axisLabel: { color: colors.text, fontSize: 11, formatter: '{value}%' },
    },
    yAxis: {
      type: 'category',
      data: rows.value.map((row) => row.user_name),
      axisLine: { lineStyle: { color: colors.axis } },
      axisTick: { show: false },
      axisLabel: { color: colors.text, fontSize: 11 },
    },
    series: [
      {
        type: 'bar',
        barWidth: 12,
        showBackground: true,
        backgroundStyle: {
          color: colors.isDark ? 'rgba(148,163,184,0.12)' : 'rgba(100,116,139,0.08)',
          borderRadius: 6,
        },
        itemStyle: { borderRadius: 6 },
        label: {
          show: true,
          position: 'right',
          color: colors.text,
          fontSize: 11,
          formatter: '{c}%',
        },
        data: rows.value.map((row) => {
          const pct = Number(row.load_pct || 0);
          const color =
            pct >= 100
              ? colors.danger
              : pct >= 80
                ? colors.warning
                : colors.cost;
          return {
            value: pct,
            itemStyle: {
              color: {
                type: 'linear',
                x: 0,
                y: 0,
                x2: 1,
                y2: 0,
                colorStops: [
                  { offset: 0, color: `${color}99` },
                  { offset: 1, color },
                ],
              },
            },
          };
        }),
      },
    ],
  };
});

function renderIfReady() {
  if (rows.value.length > 0) draw();
}

onMounted(renderIfReady);
watch(rows, () => nextTick(renderIfReady), { deep: true });
</script>

<template>
  <div class="relative h-full">
    <EchartsUI
      v-if="rows.length > 0"
      ref="chartRef"
      :height="CHART_HEIGHT"
      class="w-full"
      aria-label="人员负载率条形图，超载标红"
    />
    <div
      v-if="rows.length === 0"
      class="flex h-[300px] items-center justify-center text-xs text-muted-foreground"
    >
      暂无报工或 WBS 责任人数据
    </div>
  </div>
</template>

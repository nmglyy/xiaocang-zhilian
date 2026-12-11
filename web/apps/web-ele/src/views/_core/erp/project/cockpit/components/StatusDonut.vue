<script lang="ts" setup>
import { computed, nextTick, onMounted, watch } from 'vue';

import { usePreferences } from '@vben/preferences';
import { EchartsUI } from '@vben/plugins/echarts';

import {
  CHART_HEIGHT,
  STATUS_LABEL,
  tooltipStyle,
  useChartPalette,
  useThemedChart,
} from '../use-cockpit-charts';

const props = defineProps<{
  activeStatus: string;
  statusCounts: Record<string, number>;
}>();

const emit = defineEmits<{ (e: 'select', status: string): void }>();

const palette = useChartPalette();

const rows = computed(() =>
  Object.keys(STATUS_LABEL).map((key) => ({
    key,
    name: STATUS_LABEL[key] as string,
    value: Number(props.statusCounts?.[key] || 0),
    color: palette.value.status[key] as string,
  })),
);

const total = computed(() =>
  rows.value.reduce((sum, row) => sum + row.value, 0),
);

const { chartRef, draw, getChartInstance } = useThemedChart(() => {
  const colors = palette.value;
  return {
    tooltip: {
      trigger: 'item',
      ...tooltipStyle(colors),
      formatter: (params: any) =>
        `${params.name}<br/><b>${params.value}</b> 个 · ${params.percent ?? 0}%`,
    },
    legend: {
      bottom: 0,
      icon: 'circle',
      itemWidth: 8,
      itemHeight: 8,
      textStyle: { color: colors.text, fontSize: 12 },
    },
    series: [
      {
        type: 'pie',
        radius: ['58%', '80%'],
        center: ['50%', '46%'],
        avoidLabelOverlap: true,
        itemStyle: {
          borderRadius: 10,
          borderWidth: 3,
          borderColor: colors.isDark ? '#171e33' : '#ffffff',
        },
        label: { show: false },
        emphasis: {
          scale: true,
          scaleSize: 6,
          label: {
            show: true,
            formatter: '{b}\n{c} 个',
            color: colors.title,
            fontWeight: 600,
          },
        },
        data: rows.value.map((row) => ({
          name: row.name,
          value: row.value,
          itemStyle: {
            color: row.color,
            opacity:
              props.activeStatus === 'all' || props.activeStatus === row.key
                ? 1
                : 0.28,
          },
        })),
      },
    ],
    graphic: [
      {
        type: 'text',
        left: 'center',
        top: '38%',
        style: {
          text: String(total.value),
          fill: colors.title,
          fontSize: 26,
          fontWeight: 600,
          fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
        },
      },
      {
        type: 'text',
        left: 'center',
        top: '50%',
        style: {
          text: '项目总数',
          fill: colors.text,
          fontSize: 12,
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
    const target = rows.value.find((row) => row.name === params.name);
    if (target) emit('select', target.key);
  });
}

const { isDark } = usePreferences();

onMounted(render);
watch(rows, () => nextTick(render), { deep: true });
watch(
  () => props.activeStatus,
  () => nextTick(draw),
);
// 主题切换时 useEcharts 会重建实例，点击监听随之丢失，需要重新挂载
watch(isDark, () => nextTick(render));
</script>

<template>
  <div class="flex h-full flex-col">
    <EchartsUI ref="chartRef" :height="CHART_HEIGHT" class="w-full" />
  </div>
</template>

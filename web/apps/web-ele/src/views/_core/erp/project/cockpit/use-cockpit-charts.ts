import type { EChartsOption } from 'echarts';
import type { EchartsUIType } from '@vben/plugins/echarts';

import { computed, nextTick, ref, watch } from 'vue';

import { usePreferences } from '@vben/preferences';
import { useEcharts } from '@vben/plugins/echarts';

/** 图表统一高度（容器需有确定高度，EchartsUI 的 height 走内联样式）。 */
export const CHART_HEIGHT = '300px';

/**
 * 主题感知调色板。
 *
 * ECharts canvas 读不到 Element Plus 的 CSS 变量，必须在渲染时把颜色算成字面量；
 * 又因为 `useEcharts` 在主题切换时重放的是上次缓存的 option，所以调用方要 watch
 * `isDark` 重新 render（见 `useThemedChart`）。
 */
export function useChartPalette() {
  const { isDark } = usePreferences();
  return computed(() => ({
    isDark: isDark.value,
    text: isDark.value ? '#c7d2e5' : '#475569',
    title: isDark.value ? '#e6eaf5' : '#0f172a',
    axis: isDark.value ? 'rgba(148,163,184,0.38)' : 'rgba(100,116,139,0.28)',
    split: isDark.value ? 'rgba(148,163,184,0.14)' : 'rgba(100,116,139,0.12)',
    tooltipBg: isDark.value ? 'rgba(15,20,36,0.94)' : 'rgba(255,255,255,0.97)',
    tooltipBorder: isDark.value
      ? 'rgba(79,107,255,0.5)'
      : 'rgba(79,107,255,0.22)',
    tooltipText: isDark.value ? '#e6eaf5' : '#0f172a',
    revenue: '#22d3ee',
    cost: '#4f6bff',
    expense: '#7c5cff',
    budget: '#f59e0b',
    healthy: '#16a34a',
    warning: '#f59e0b',
    danger: '#ef4444',
    status: {
      draft: '#94a3b8',
      active: '#4f6bff',
      completed: '#16a34a',
      closed: '#64748b',
    } as Record<string, string>,
  }));
}

/** 图表 tooltip 通用底色，保持亮暗一致的可读性。 */
export function tooltipStyle(palette: {
  tooltipBg: string;
  tooltipBorder: string;
  tooltipText: string;
}) {
  return {
    backgroundColor: palette.tooltipBg,
    borderColor: palette.tooltipBorder,
    borderWidth: 1,
    textStyle: { color: palette.tooltipText, fontSize: 12 },
    extraCssText: 'backdrop-filter: blur(6px);border-radius:10px;',
  };
}

/**
 * 绑定一个随主题重绘的图表。
 *
 * `render` 每次调用都重新计算 option（颜色从 palette 取），主题切换时重放新颜色，
 * 避免`useEcharts`内部缓存旧 option 造成亮色坐标轴留在暗色背景上。
 */
export function useThemedChart(render: () => EChartsOption | undefined) {
  const chartRef = ref<EchartsUIType>();
  const { renderEcharts, getChartInstance } = useEcharts(chartRef);
  const { isDark } = usePreferences();

  const draw = async () => {
    const option = render();
    if (!option) return undefined;
    return renderEcharts(option);
  };

  watch(isDark, () => nextTick(draw));

  return { chartRef, draw, getChartInstance };
}

export function formatMoney(value?: number): string {
  const num = Number(value || 0);
  if (Math.abs(num) >= 100_000_000) return `${(num / 100_000_000).toFixed(2)}亿`;
  if (Math.abs(num) >= 10_000) return `${(num / 10_000).toFixed(2)}万`;
  return num.toFixed(2);
}

/** 状态中文名，后端已给 status_display 时优先用后端的。 */
export const STATUS_LABEL: Record<string, string> = {
  draft: '立项',
  active: '执行',
  completed: '完工',
  closed: '关闭',
};

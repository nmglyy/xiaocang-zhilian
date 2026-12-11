<script lang="ts" setup>
import type { ProjectPortfolio } from '#/api/core/erp-project';

import { computed } from 'vue';

import { formatMoney } from '../use-cockpit-charts';

const props = defineProps<{
  healthFilter: string;
  summary?: ProjectPortfolio['summary'];
}>();

const emit = defineEmits<{
  (e: 'focus-alerts'): void;
  (e: 'toggle-health'): void;
}>();

interface KpiCard {
  key: string;
  label: string;
  value: string;
  unit: string;
  hint: string;
  progress: null | number;
  tone: string;
  action?: 'alerts' | 'health';
}

const healthActive = computed(() => props.healthFilter !== 'all');

const status = computed(() => props.summary?.status_counts || {});

const cards = computed<KpiCard[]>(() => {
  const s = props.summary;
  const projectTotal = Number(s?.project_total || 0);
  const unhealthy = Number(s?.unhealthy_count || 0);
  const budget = Number(s?.budget_expenditure_total || 0);
  const spent = Number(s?.spent_total || 0);
  const revenue = Number(s?.revenue_total || 0);
  const spendRate = budget > 0 ? Math.min(999, (spent / budget) * 100) : 0;
  const marginRate = revenue > 0 ? ((revenue - spent) / revenue) * 100 : 0;

  return [
    {
      key: 'total',
      label: '项目总数',
      value: projectTotal.toFixed(0),
      unit: '个',
      hint: `执行 ${status.value.active || 0} · 完工 ${status.value.completed || 0}`,
      progress: null as null | number,
      tone: 'text-slate-900 dark:text-slate-100',
      action: undefined,
    },
    {
      key: 'alert',
      label: '开放预警',
      value: Number(s?.open_alert_total || 0).toFixed(0),
      unit: '条',
      hint: '点击查看分级预警',
      progress: null,
      tone: 'text-amber-500',
      action: 'alerts' as const,
    },
    {
      key: 'risk',
      label: '开放风险',
      value: Number(s?.open_risk_total || 0).toFixed(0),
      unit: '项',
      hint: '未关闭的项目风险',
      progress: null,
      tone: 'text-rose-500',
      action: 'alerts' as const,
    },
    {
      key: 'unhealthy',
      label: '健康偏低',
      value: unhealthy.toFixed(0),
      unit: '个',
      hint: healthActive.value ? '已筛选，再次点击取消' : '健康分 < 60，点击筛选',
      progress: projectTotal > 0 ? (unhealthy / projectTotal) * 100 : 0,
      tone: 'text-rose-500',
      action: 'health' as const,
    },
    {
      key: 'budget',
      label: '支出预算',
      value: formatMoney(budget),
      unit: '元',
      hint: `已发生 ${formatMoney(spent)} · 执行 ${spendRate.toFixed(0)}%`,
      progress: spendRate,
      tone: 'text-indigo-500',
    },
    {
      key: 'spent',
      label: '已发生成本费用',
      value: formatMoney(spent),
      unit: '元',
      hint: budget > 0 ? `占预算 ${spendRate.toFixed(1)}%` : '尚未编制支出预算',
      progress: spendRate,
      tone: 'text-violet-500',
    },
    {
      key: 'revenue',
      label: '实际收入',
      value: formatMoney(revenue),
      unit: '元',
      hint: `毛利 ${formatMoney(revenue - spent)} · 毛利率 ${marginRate.toFixed(1)}%`,
      progress: null,
      tone: 'text-cyan-500',
    },
  ];
});

function onClick(card: { action?: 'alerts' | 'health' }) {
  if (card.action === 'alerts') emit('focus-alerts');
  if (card.action === 'health') emit('toggle-health');
}
</script>

<template>
  <div class="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-7">
    <component
      :is="card.action ? 'button' : 'div'"
      v-for="card in cards"
      :key="card.key"
      :type="card.action ? 'button' : undefined"
      class="group relative overflow-hidden rounded-xl border border-border bg-card p-3.5 text-left transition-all duration-200"
      :class="[
        card.action
          ? 'cursor-pointer hover:-translate-y-0.5 hover:shadow-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4f6bff]/60'
          : '',
        card.action === 'health' && healthActive
          ? 'ring-2 ring-rose-400/60'
          : '',
      ]"
      @click="onClick(card)"
    >
      <div
        class="absolute inset-x-0 top-0 h-[3px] bg-gradient-to-r from-[#4f6bff] via-[#22d3ee] to-[#7c5cff] opacity-70 transition-opacity group-hover:opacity-100"
      ></div>
      <div class="text-xs text-muted-foreground">{{ card.label }}</div>
      <div class="mt-1.5 flex items-baseline gap-1">
        <span
          class="font-mono text-xl font-semibold tabular-nums tracking-tight"
          :class="card.tone"
        >
          {{ card.value }}
        </span>
        <span class="text-[11px] text-muted-foreground">{{ card.unit }}</span>
      </div>
      <div
        v-if="card.progress !== null"
        class="mt-2 h-1 w-full overflow-hidden rounded-full bg-slate-500/15"
      >
        <div
          class="h-full rounded-full bg-gradient-to-r from-[#4f6bff] to-[#22d3ee] transition-all duration-700"
          :style="{ width: `${Math.min(100, Math.max(2, card.progress))}%` }"
        ></div>
      </div>
      <div class="mt-1.5 line-clamp-1 text-[11px] text-muted-foreground">
        {{ card.hint }}
      </div>
    </component>
  </div>
</template>

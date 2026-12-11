<script lang="ts" setup>
import type { CockpitFilters, PortfolioProjectRow } from '../types';

import { computed } from 'vue';

import {
  ElInput,
  ElOption,
  ElProgress,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { formatMoney } from '../use-cockpit-charts';
import { executeRate, healthLabel, healthLevel } from '../types';

const props = defineProps<{
  filters: CockpitFilters;
  loading?: boolean;
  projects: PortfolioProjectRow[];
  total: number;
}>();

const emit = defineEmits<{
  (e: 'open', id: string): void;
  (e: 'update:filters', value: CockpitFilters): void;
}>();

const STATUS_CHIPS = [
  { key: 'all', label: '全部' },
  { key: 'active', label: '执行中' },
  { key: 'completed', label: '完工' },
  { key: 'closed', label: '关闭' },
] as const;

const HEALTH_OPTIONS = [
  { value: 'all', label: '全部健康度' },
  { value: 'healthy', label: '健康 ≥ 80' },
  { value: 'warning', label: '预警 60-79' },
  { value: 'danger', label: '危险 < 60' },
] as const;

const filteredCount = computed(() => props.projects.length);

function patch(partial: Partial<CockpitFilters>) {
  emit('update:filters', { ...props.filters, ...partial });
}

function barStatus(rate: number) {
  if (rate > 100) return 'exception';
  if (rate >= 80) return 'warning';
  return '';
}

function healthTag(health?: number) {
  const level = healthLevel(health);
  return level === 'healthy'
    ? 'success'
    : level === 'warning'
      ? 'warning'
      : 'danger';
}

function rate(row: PortfolioProjectRow, value: number) {
  return executeRate(value, row.budget_expenditure);
}
</script>

<template>
  <div>
    <div
      class="mb-3 flex flex-wrap items-center gap-x-2 gap-y-2 border-b border-border pb-3"
    >
      <div class="flex shrink-0 items-center gap-1">
        <button
          v-for="chip in STATUS_CHIPS"
          :key="chip.key"
          type="button"
          class="rounded-md px-2.5 py-1 text-xs transition-colors"
          :class="
            filters.status === chip.key
              ? 'bg-[#4f6bff]/12 font-medium text-[#4f6bff]'
              : 'text-muted-foreground hover:bg-slate-500/10'
          "
          @click="patch({ status: chip.key })"
        >
          {{ chip.label }}
        </button>
      </div>
      <div class="hidden h-4 w-px shrink-0 bg-border sm:block"></div>
      <div class="flex shrink-0 items-center gap-2">
        <ElSelect
          :model-value="filters.health"
          size="small"
          class="cockpit-filter-select"
          @update:model-value="(v: string) => patch({ health: v })"
        >
          <ElOption
            v-for="opt in HEALTH_OPTIONS"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </ElSelect>
        <ElInput
          :model-value="filters.keyword"
          size="small"
          class="cockpit-filter-input"
          clearable
          placeholder="编码 / 名称 / 客户"
          @update:model-value="(v: string) => patch({ keyword: v })"
        />
      </div>
      <span class="ml-auto shrink-0 text-[11px] text-muted-foreground">
        当前 {{ filteredCount }} / {{ total }} 个项目
        <button
          v-if="filters.status !== 'all' || filters.health !== 'all' || filters.keyword"
          type="button"
          class="ml-2 text-[#4f6bff] hover:underline"
          @click="patch({ status: 'all', health: 'all', keyword: '' })"
        >
          清除筛选
        </button>
      </span>
    </div>

    <ElTable
      v-loading="loading"
      :data="projects"
      size="small"
      max-height="420"
      empty-text="没有符合筛选条件的项目"
    >
      <ElTableColumn label="项目" min-width="190" fixed>
        <template #default="{ row }">
          <button
            type="button"
            class="text-left text-[13px] font-medium text-[#4f6bff] hover:underline"
            @click="emit('open', row.id)"
          >
            {{ row.code }} {{ row.name }}
          </button>
          <div class="text-[11px] text-muted-foreground">
            {{ row.client_name || '内部项目' }}
          </div>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="status_display" label="状态" width="80" align="center" />
      <ElTableColumn label="进度" width="120">
        <template #default="{ row }">
          <ElProgress
            :percentage="Math.min(100, Math.round(Number(row.progress_pct || 0)))"
            :stroke-width="6"
            :show-text="false"
            color="#4f6bff"
          />
          <span class="text-[11px] text-muted-foreground">
            {{ Number(row.progress_pct || 0).toFixed(0) }}%
          </span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="支出预算" width="116" align="right">
        <template #default="{ row }">{{ formatMoney(row.budget_expenditure) }}</template>
      </ElTableColumn>
      <ElTableColumn label="已发生" width="150">
        <template #default="{ row }">
          <div class="flex items-center justify-between gap-2">
            <span class="tabular-nums">{{ formatMoney(row.spent) }}</span>
            <span
              class="text-[11px]"
              :class="rate(row, row.spent) > 100 ? 'text-rose-500' : 'text-muted-foreground'"
            >
              {{ rate(row, row.spent) }}%
            </span>
          </div>
          <ElProgress
            :percentage="Math.min(100, rate(row, row.spent))"
            :status="barStatus(rate(row, row.spent))"
            :stroke-width="4"
            :show-text="false"
          />
        </template>
      </ElTableColumn>
      <ElTableColumn label="收入" width="150">
        <template #default="{ row }">
          <div class="flex items-center justify-between gap-2">
            <span class="tabular-nums">{{ formatMoney(row.actual_revenue) }}</span>
            <span class="text-[11px] text-muted-foreground">
              {{ rate(row, row.actual_revenue) }}%
            </span>
          </div>
          <ElProgress
            :percentage="Math.min(100, rate(row, row.actual_revenue))"
            :stroke-width="4"
            :show-text="false"
            color="#22d3ee"
          />
        </template>
      </ElTableColumn>
      <ElTableColumn label="毛利" width="104" align="right">
        <template #default="{ row }">
          <span
            class="tabular-nums"
            :class="row.gross_margin >= 0 ? 'text-emerald-600' : 'text-rose-500'"
          >
            {{ formatMoney(row.gross_margin) }}
          </span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="健康" width="92" align="center">
        <template #default="{ row }">
          <ElTag :type="healthTag(row.health)" size="small" effect="light">
            {{ Number(row.health || 0).toFixed(0) }} · {{ healthLabel(row.health) }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="预警/风险" width="92" align="center">
        <template #default="{ row }">
          <span class="text-[12px] tabular-nums">
            <span :class="row.open_alerts > 0 ? 'text-amber-500' : 'text-muted-foreground'">
              {{ row.open_alerts }}
            </span>
            <span class="mx-1 text-slate-400">/</span>
            <span
              :class="(row.open_risks || 0) > 0 ? 'text-rose-500' : 'text-muted-foreground'"
            >
              {{ row.open_risks || 0 }}
            </span>
          </span>
        </template>
      </ElTableColumn>
    </ElTable>
  </div>
</template>

<style scoped>
/* Element Plus Select/Input 默认 width:100%，需 !important 压住 */
.cockpit-filter-select {
  width: 128px !important;
}
.cockpit-filter-input {
  width: 180px !important;
}
</style>

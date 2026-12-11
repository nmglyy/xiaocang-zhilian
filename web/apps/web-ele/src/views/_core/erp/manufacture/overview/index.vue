<script lang="ts" setup>
import type { ManufactureOverview } from '#/api/core/erp-manufacture';

import { computed, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';
import { Refresh, IconifyIcon } from '@vben/icons';

import {
  ElButton,
  ElEmpty,
  ElMessage,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getManufactureOverviewApi } from '#/api/core/erp-manufacture';

defineOptions({ name: 'ErpManufactureOverview' });

type KpiKey =
  | 'in_progress'
  | 'completed_today'
  | 'shortage_orders'
  | 'delayed_orders';

const router = useRouter();
const loading = ref(false);
const summary = ref<ManufactureOverview>({
  in_progress: 0,
  completed_today: 0,
  shortage_orders: 0,
  delayed_orders: 0,
  delayed_items: [],
  shortage_items: [],
});

const kpiCards = computed(() => [
  {
    key: 'in_progress' as KpiKey,
    title: '在制工单',
    hint: '已下达 / 生产中',
    value: summary.value.in_progress,
    icon: 'lucide:factory',
    tone: 'primary',
    action: () =>
      router.push({
        path: '/manufacture/work-order',
        query: { focus: 'active' },
      }),
  },
  {
    key: 'completed_today' as KpiKey,
    title: '今日完工',
    hint: '完工或结案于今日',
    value: summary.value.completed_today,
    icon: 'lucide:circle-check',
    tone: 'success',
    action: () =>
      router.push({
        path: '/manufacture/work-order',
        query: { status: 'completed' },
      }),
  },
  {
    key: 'shortage_orders' as KpiKey,
    title: '欠料工单',
    hint: '计划 − 已领 − 可用 > 0',
    value: summary.value.shortage_orders,
    icon: 'lucide:triangle-alert',
    tone: 'warning',
    action: () => router.push('/manufacture/shortage'),
  },
  {
    key: 'delayed_orders' as KpiKey,
    title: '延期工单',
    hint: '计划完工日早于今日',
    value: summary.value.delayed_orders,
    icon: 'lucide:clock',
    tone: 'danger',
    action: () =>
      router.push({
        path: '/manufacture/work-order',
        query: { focus: 'delayed' },
      }),
  },
]);

const quickLinks = [
  {
    title: '生产工单',
    desc: '下达 / 领料 / 完工',
    path: '/manufacture/work-order',
    icon: 'lucide:clipboard-list',
  },
  {
    title: '欠料分析',
    desc: '缺口与建议采购',
    path: '/manufacture/shortage',
    icon: 'lucide:triangle-alert',
  },
  {
    title: '工序报工',
    desc: '报工与扫码',
    path: '/manufacture/report',
    icon: 'lucide:clipboard-pen',
  },
  {
    title: '物料需求',
    desc: 'MRP 运算',
    path: '/manufacture/mrp',
    icon: 'lucide:network',
  },
  {
    title: '产能排程',
    desc: '负荷与排程',
    path: '/manufacture/schedule',
    icon: 'lucide:calendar-clock',
  },
  {
    title: '生产分析',
    desc: '效率 / 成本 / 差异',
    path: '/manufacture/analysis',
    icon: 'lucide:chart-column',
  },
];

const asOfLabel = computed(() => {
  const d = summary.value.as_of;
  if (!d) return '';
  return typeof d === 'string' ? d : String(d);
});

async function load() {
  loading.value = true;
  try {
    summary.value = await getManufactureOverviewApi();
  } catch (error) {
    console.error(error);
    ElMessage.error('加载生产总览失败');
    summary.value = {
      in_progress: 0,
      completed_today: 0,
      shortage_orders: 0,
      delayed_orders: 0,
      delayed_items: [],
      shortage_items: [],
    };
  } finally {
    loading.value = false;
  }
}

function goWorkOrder(id?: string) {
  if (id) {
    router.push({ path: '/manufacture/work-order', query: { id } });
    return;
  }
  router.push('/manufacture/work-order');
}

onMounted(load);
</script>

<template>
  <Page auto-content-height>
    <div v-loading="loading" class="mfg-overview flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <span
          v-if="asOfLabel"
          class="mr-2 text-sm text-[var(--el-text-color-secondary)]"
        >
          数据日期 {{ asOfLabel }}
        </span>
        <ElButton :icon="Refresh" :loading="loading" @click="load"
          >刷新</ElButton
        >
        <ElButton @click="router.push('/manufacture/shortage')"
          >欠料分析</ElButton
        >
        <ElButton type="primary" @click="goWorkOrder()">生产工单</ElButton>
      </div>

      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <button
          v-for="card in kpiCards"
          :key="card.key"
          type="button"
          class="mfg-kpi group text-left"
          :class="`mfg-kpi--${card.tone}`"
          @click="card.action()"
        >
          <div class="flex items-start justify-between gap-3">
            <div>
              <div class="text-sm text-[var(--el-text-color-secondary)]">
                {{ card.title }}
              </div>
              <div class="mfg-kpi__value mt-1 tabular-nums">
                {{ card.value }}
              </div>
              <div class="mt-1 text-xs text-[var(--el-text-color-placeholder)]">
                {{ card.hint }}
              </div>
            </div>
            <span class="mfg-kpi__icon" aria-hidden="true">
              <IconifyIcon :icon="card.icon" class="size-5" />
            </span>
          </div>
          <div class="mfg-kpi__cta mt-3 text-xs">查看明细 →</div>
        </button>
      </div>

      <div class="grid grid-cols-1 gap-3 xl:grid-cols-2">
        <section class="mfg-panel">
          <div class="mb-3 flex items-center justify-between gap-2">
            <div>
              <h2 class="text-sm font-semibold">延期待办</h2>
              <p class="text-xs text-[var(--el-text-color-secondary)]">
                计划日已过、仍在制的工单
              </p>
            </div>
            <ElButton
              link
              type="primary"
              @click="
                router.push({
                  path: '/manufacture/work-order',
                  query: { focus: 'delayed' },
                })
              "
            >
              全部
            </ElButton>
          </div>
          <ElTable
            v-if="(summary.delayed_items || []).length"
            :data="summary.delayed_items"
            size="small"
            stripe
            empty-text="暂无延期"
            @row-click="(row) => goWorkOrder(row.id)"
          >
            <ElTableColumn prop="number" label="工单" min-width="120" />
            <ElTableColumn label="产品" min-width="140">
              <template #default="{ row }">
                <span class="text-[var(--el-text-color-regular)]">
                  {{ row.product_number || '-' }}
                  <span
                    v-if="row.product_name"
                    class="text-[var(--el-text-color-secondary)]"
                  >
                    · {{ row.product_name }}
                  </span>
                </span>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="plan_date" label="计划日" width="110" />
            <ElTableColumn label="逾期" width="88" align="right">
              <template #default="{ row }">
                <ElTag type="danger" size="small" effect="plain"
                  >{{ row.days_late || 0 }} 天</ElTag
                >
              </template>
            </ElTableColumn>
            <ElTableColumn prop="status_display" label="状态" width="88" />
          </ElTable>
          <ElEmpty v-else description="暂无延期工单" :image-size="64" />
        </section>

        <section class="mfg-panel">
          <div class="mb-3 flex items-center justify-between gap-2">
            <div>
              <h2 class="text-sm font-semibold">欠料待办</h2>
              <p class="text-xs text-[var(--el-text-color-secondary)]">
                尚需 − 可用库存仍有缺口
              </p>
            </div>
            <ElButton
              link
              type="primary"
              @click="router.push('/manufacture/shortage')"
              >全部</ElButton
            >
          </div>
          <ElTable
            v-if="(summary.shortage_items || []).length"
            :data="summary.shortage_items"
            size="small"
            stripe
            empty-text="暂无欠料"
            @row-click="(row) => goWorkOrder(row.id)"
          >
            <ElTableColumn prop="number" label="工单" min-width="120" />
            <ElTableColumn prop="warehouse_name" label="仓库" min-width="110" />
            <ElTableColumn label="缺口行" width="88" align="right">
              <template #default="{ row }">
                {{ row.shortage_line_count ?? 0 }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="缺口量" width="100" align="right">
              <template #default="{ row }">
                <span class="tabular-nums text-[var(--el-color-warning)]">
                  {{ Number(row.shortage_qty_total || 0).toFixed(2) }}
                </span>
              </template>
            </ElTableColumn>
          </ElTable>
          <ElEmpty v-else description="暂无欠料工单" :image-size="64" />
        </section>
      </div>

      <section class="mfg-panel">
        <div class="mb-3">
          <h2 class="text-sm font-semibold">快捷入口</h2>
          <p class="text-xs text-[var(--el-text-color-secondary)]">
            常用生产动作
          </p>
        </div>
        <div class="grid grid-cols-2 gap-2 md:grid-cols-3 xl:grid-cols-6">
          <button
            v-for="link in quickLinks"
            :key="link.path"
            type="button"
            class="mfg-quick"
            @click="router.push(link.path)"
          >
            <span class="mfg-quick__icon" aria-hidden="true">
              <IconifyIcon :icon="link.icon" class="size-4" />
            </span>
            <span class="font-medium">{{ link.title }}</span>
            <span class="text-xs text-[var(--el-text-color-secondary)]">{{
              link.desc
            }}</span>
          </button>
        </div>
      </section>

      <p class="text-xs leading-5 text-[var(--el-text-color-placeholder)]">
        口径说明：在制 = 已下达/生产中；今日完工 = 完工日为今天；欠料 = max(0,
        计划 − 已领 − 仓库可用)，不计在途；延期 = 计划完工日 &lt;
        今日且仍在制。点击指标或行可下钻。
      </p>
    </div>
  </Page>
</template>

<style scoped>
.mfg-kpi {
  cursor: pointer;
  border-radius: 10px;
  border: 1px solid var(--el-border-color-lighter);
  background: var(--el-bg-color);
  padding: 14px 16px;
  transition:
    border-color 0.2s ease,
    box-shadow 0.2s ease,
    transform 0.2s ease;
}

.mfg-kpi:hover {
  border-color: var(--el-color-primary-light-5);
  box-shadow: 0 6px 18px rgb(15 23 42 / 6%);
  transform: translateY(-1px);
}

.mfg-kpi:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
}

.mfg-kpi__value {
  font-size: 1.75rem;
  font-weight: 650;
  line-height: 1.15;
  color: var(--el-text-color-primary);
}

.mfg-kpi__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 2.25rem;
  height: 2.25rem;
  border-radius: 999px;
  flex-shrink: 0;
}

.mfg-kpi__cta {
  color: var(--el-color-primary);
  opacity: 0;
  transition: opacity 0.2s ease;
}

.mfg-kpi:hover .mfg-kpi__cta,
.mfg-kpi:focus-visible .mfg-kpi__cta {
  opacity: 1;
}

.mfg-kpi--primary {
  border-left: 3px solid var(--el-color-primary);
}
.mfg-kpi--primary .mfg-kpi__icon {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}

.mfg-kpi--success {
  border-left: 3px solid var(--el-color-success);
}
.mfg-kpi--success .mfg-kpi__icon {
  color: var(--el-color-success);
  background: var(--el-color-success-light-9);
}

.mfg-kpi--warning {
  border-left: 3px solid var(--el-color-warning);
}
.mfg-kpi--warning .mfg-kpi__icon {
  color: var(--el-color-warning);
  background: var(--el-color-warning-light-9);
}

.mfg-kpi--danger {
  border-left: 3px solid var(--el-color-danger);
}
.mfg-kpi--danger .mfg-kpi__icon {
  color: var(--el-color-danger);
  background: var(--el-color-danger-light-9);
}

.mfg-panel {
  border-radius: 10px;
  border: 1px solid var(--el-border-color-lighter);
  background: var(--el-bg-color);
  padding: 14px 16px;
}

.mfg-quick {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  cursor: pointer;
  border-radius: 8px;
  border: 1px solid var(--el-border-color-lighter);
  background: transparent;
  padding: 12px;
  text-align: left;
  transition:
    border-color 0.2s ease,
    background-color 0.2s ease;
}

.mfg-quick:hover {
  border-color: var(--el-color-primary-light-5);
  background: var(--el-fill-color-blank);
}

.mfg-quick:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
}

.mfg-quick__icon {
  display: inline-flex;
  color: var(--el-color-primary);
  margin-bottom: 2px;
}

:deep(.el-table__row) {
  cursor: pointer;
}

@media (prefers-reduced-motion: reduce) {
  .mfg-kpi,
  .mfg-kpi__cta,
  .mfg-quick {
    transition: none;
  }

  .mfg-kpi:hover {
    transform: none;
  }
}
</style>

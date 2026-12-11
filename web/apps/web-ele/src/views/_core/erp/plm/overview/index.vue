<script lang="ts" setup>
import { computed, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';
import { IconifyIcon, Refresh } from '@vben/icons';

import { ElButton, ElEmpty, ElMessage, ElTag } from 'element-plus';

import { requestClient } from '#/api/request';

defineOptions({ name: 'PlmOverview' });

type Tone = 'primary' | 'success' | 'warning' | 'danger' | 'neutral';

interface PlmOverviewSummary {
  active_bom_count: number;
  open_ecn_count: number;
  open_ecr_count: number;
  draft_drawing_count: number;
  pending_drawing_count: number;
  released_drawing_count: number;
  active_bom_without_drawing_count: number;
  bom_without_routing_count: number;
  routing_without_bom_count: number;
  structure_issue_product_count: number;
}

const emptySummary = (): PlmOverviewSummary => ({
  active_bom_count: 0,
  open_ecn_count: 0,
  open_ecr_count: 0,
  draft_drawing_count: 0,
  pending_drawing_count: 0,
  released_drawing_count: 0,
  active_bom_without_drawing_count: 0,
  bom_without_routing_count: 0,
  routing_without_bom_count: 0,
  structure_issue_product_count: 0,
});

const router = useRouter();
const loading = ref(false);
const loadError = ref(false);
const summary = ref<PlmOverviewSummary>(emptySummary());

function toneByCount(count: number, whenPositive: Tone, whenZero: Tone = 'neutral'): Tone {
  return count > 0 ? whenPositive : whenZero;
}

const structureCards = computed(() => {
  const s = summary.value;
  return [
    {
      key: 'structure_issue',
      title: '结构问题产品',
      hint: 'BOM / 工艺 / 图纸不一致',
      value: s.structure_issue_product_count,
      icon: 'lucide:shield-alert',
      tone: toneByCount(s.structure_issue_product_count, 'danger', 'success'),
      path: '/plm/structure-check',
    },
    {
      key: 'bom_no_routing',
      title: '有 BOM 无工艺',
      hint: '已启用 BOM 缺少工艺路线',
      value: s.bom_without_routing_count,
      icon: 'lucide:git-branch',
      tone: toneByCount(s.bom_without_routing_count, 'warning'),
      path: '/plm/structure-check',
    },
    {
      key: 'routing_no_bom',
      title: '有工艺无 BOM',
      hint: '工艺路线未挂有效 BOM',
      value: s.routing_without_bom_count,
      icon: 'lucide:split',
      tone: toneByCount(s.routing_without_bom_count, 'warning'),
      path: '/plm/structure-check',
    },
    {
      key: 'bom_no_drawing',
      title: 'BOM 未挂发放图纸',
      hint: '启用 BOM 缺少 released 图纸',
      value: s.active_bom_without_drawing_count,
      icon: 'lucide:file-warning',
      tone: toneByCount(s.active_bom_without_drawing_count, 'warning'),
      path: '/plm/drawing',
    },
  ];
});

const changeCards = computed(() => {
  const s = summary.value;
  return [
    {
      key: 'active_bom',
      title: '启用 BOM',
      hint: '当前有效产品结构',
      value: s.active_bom_count,
      icon: 'lucide:list-tree',
      tone: 'primary' as Tone,
      path: '/plm/bom',
    },
    {
      key: 'open_ecr',
      title: '在途 ECR',
      hint: '工程变更申请待闭环',
      value: s.open_ecr_count,
      icon: 'lucide:file-pen-line',
      tone: toneByCount(s.open_ecr_count, 'warning', 'neutral'),
      path: '/plm/ecn',
    },
    {
      key: 'open_ecn',
      title: '待生效 ECN',
      hint: '已审签、待切换生效',
      value: s.open_ecn_count,
      icon: 'lucide:git-compare',
      tone: toneByCount(s.open_ecn_count, 'warning', 'neutral'),
      path: '/plm/ecn',
    },
    {
      key: 'released_drawing',
      title: '已发放图纸',
      hint: '可用于制造的正式版本',
      value: s.released_drawing_count,
      icon: 'lucide:badge-check',
      tone: 'success' as Tone,
      path: '/plm/drawing',
    },
  ];
});

const drawingCards = computed(() => {
  const s = summary.value;
  return [
    {
      key: 'draft_drawing',
      title: '草稿图纸',
      hint: '尚未提交审签',
      value: s.draft_drawing_count,
      icon: 'lucide:file',
      tone: 'neutral' as Tone,
      path: '/plm/drawing',
    },
    {
      key: 'pending_drawing',
      title: '待审图纸',
      hint: '待审签 / 待发放',
      value: s.pending_drawing_count,
      icon: 'lucide:file-clock',
      tone: toneByCount(s.pending_drawing_count, 'warning', 'neutral'),
      path: '/plm/drawing',
    },
  ];
});

const structureHealth = computed(() => {
  const n = summary.value.structure_issue_product_count;
  if (n <= 0) {
    return { label: '结构健康', type: 'success' as const, tip: '未发现 BOM/工艺/图纸结构问题' };
  }
  if (n <= 3) {
    return { label: '需关注', type: 'warning' as const, tip: `${n} 个产品存在结构不一致` };
  }
  return { label: '需处理', type: 'danger' as const, tip: `${n} 个产品存在结构不一致` };
});

const quickLinks = [
  {
    title: '结构对照',
    desc: 'BOM · 工艺 · 图纸核对',
    path: '/plm/structure-check',
    icon: 'lucide:scan-search',
  },
  {
    title: '物料清单',
    desc: 'BOM 维护与启用',
    path: '/plm/bom',
    icon: 'lucide:list-tree',
  },
  {
    title: '工艺路线',
    desc: '工序与工时',
    path: '/plm/routing',
    icon: 'lucide:git-branch',
  },
  {
    title: '图纸文档',
    desc: '上传 / 审签 / 预览',
    path: '/plm/drawing',
    icon: 'lucide:file-image',
  },
  {
    title: 'ECR / ECN',
    desc: '工程变更闭环',
    path: '/plm/ecn',
    icon: 'lucide:git-compare',
  },
];

async function load() {
  loading.value = true;
  loadError.value = false;
  try {
    summary.value = {
      ...emptySummary(),
      ...(await requestClient.get<PlmOverviewSummary>('/api/core/plm/overview')),
    };
  } catch (error) {
    console.error(error);
    loadError.value = true;
    summary.value = emptySummary();
    ElMessage.error('加载 PLM 总览失败');
  } finally {
    loading.value = false;
  }
}

function go(path: string) {
  router.push(path);
}

onMounted(load);
</script>

<template>
  <Page auto-content-height>
    <div v-loading="loading" class="plm-overview flex flex-col gap-3 p-3">
      <header class="flex flex-wrap items-center justify-between gap-3">
        <div class="min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <h1 class="text-base font-semibold text-[var(--el-text-color-primary)]">
              PLM 总览
            </h1>
            <ElTag size="small" :type="structureHealth.type" effect="light">
              {{ structureHealth.label }}
            </ElTag>
          </div>
          <p class="mt-1 text-sm leading-6 text-[var(--el-text-color-secondary)]">
            {{ structureHealth.tip }} · 产品结构、图纸审签、工程变更一站查看
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <ElButton :icon="Refresh" :loading="loading" @click="load">
            刷新
          </ElButton>
          <ElButton @click="go('/plm/structure-check')">结构对照</ElButton>
          <ElButton type="primary" @click="go('/plm/drawing')">图纸文档</ElButton>
        </div>
      </header>

      <template v-if="loadError && !loading">
        <section class="plm-panel">
          <ElEmpty description="总览数据加载失败">
            <ElButton type="primary" :loading="loading" @click="load">
              重试
            </ElButton>
          </ElEmpty>
        </section>
      </template>

      <template v-else>
        <section aria-labelledby="plm-structure-title">
          <div class="mb-2 flex items-end justify-between gap-2">
            <div>
              <h2
                id="plm-structure-title"
                class="text-sm font-semibold text-[var(--el-text-color-primary)]"
              >
                结构健康
              </h2>
              <p class="text-xs text-[var(--el-text-color-secondary)]">
                点击卡片进入结构对照或图纸补挂
              </p>
            </div>
          </div>
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <button
              v-for="card in structureCards"
              :key="card.key"
              type="button"
              class="plm-kpi group text-left"
              :class="`plm-kpi--${card.tone}`"
              :aria-label="`${card.title} ${card.value}，进入明细`"
              @click="go(card.path)"
            >
              <div class="flex items-start justify-between gap-3">
                <div class="min-w-0">
                  <div class="text-sm text-[var(--el-text-color-secondary)]">
                    {{ card.title }}
                  </div>
                  <div class="plm-kpi__value mt-1 tabular-nums">
                    {{ card.value }}
                  </div>
                  <div class="mt-1 text-xs text-[var(--el-text-color-placeholder)]">
                    {{ card.hint }}
                  </div>
                </div>
                <span class="plm-kpi__icon" aria-hidden="true">
                  <IconifyIcon :icon="card.icon" class="size-5" />
                </span>
              </div>
              <div class="plm-kpi__cta mt-3 text-xs">查看明细 →</div>
            </button>
          </div>
        </section>

        <section aria-labelledby="plm-change-title">
          <div class="mb-2">
            <h2
              id="plm-change-title"
              class="text-sm font-semibold text-[var(--el-text-color-primary)]"
            >
              主数据与变更
            </h2>
            <p class="text-xs text-[var(--el-text-color-secondary)]">
              BOM 基线、ECR/ECN 在途量、已发放图纸
            </p>
          </div>
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <button
              v-for="card in changeCards"
              :key="card.key"
              type="button"
              class="plm-kpi group text-left"
              :class="`plm-kpi--${card.tone}`"
              :aria-label="`${card.title} ${card.value}，进入明细`"
              @click="go(card.path)"
            >
              <div class="flex items-start justify-between gap-3">
                <div class="min-w-0">
                  <div class="text-sm text-[var(--el-text-color-secondary)]">
                    {{ card.title }}
                  </div>
                  <div class="plm-kpi__value mt-1 tabular-nums">
                    {{ card.value }}
                  </div>
                  <div class="mt-1 text-xs text-[var(--el-text-color-placeholder)]">
                    {{ card.hint }}
                  </div>
                </div>
                <span class="plm-kpi__icon" aria-hidden="true">
                  <IconifyIcon :icon="card.icon" class="size-5" />
                </span>
              </div>
              <div class="plm-kpi__cta mt-3 text-xs">查看明细 →</div>
            </button>
          </div>
        </section>

        <div class="grid grid-cols-1 gap-3 xl:grid-cols-[1fr_1.2fr]">
          <section class="plm-panel" aria-labelledby="plm-drawing-title">
            <div class="mb-3">
              <h2
                id="plm-drawing-title"
                class="text-sm font-semibold text-[var(--el-text-color-primary)]"
              >
                图纸审签队列
              </h2>
              <p class="text-xs text-[var(--el-text-color-secondary)]">
                草稿与待审数量，优先清待审
              </p>
            </div>
            <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <button
                v-for="card in drawingCards"
                :key="card.key"
                type="button"
                class="plm-kpi group text-left"
                :class="`plm-kpi--${card.tone}`"
                :aria-label="`${card.title} ${card.value}，进入图纸文档`"
                @click="go(card.path)"
              >
                <div class="flex items-start justify-between gap-3">
                  <div>
                    <div class="text-sm text-[var(--el-text-color-secondary)]">
                      {{ card.title }}
                    </div>
                    <div class="plm-kpi__value mt-1 tabular-nums">
                      {{ card.value }}
                    </div>
                    <div class="mt-1 text-xs text-[var(--el-text-color-placeholder)]">
                      {{ card.hint }}
                    </div>
                  </div>
                  <span class="plm-kpi__icon" aria-hidden="true">
                    <IconifyIcon :icon="card.icon" class="size-5" />
                  </span>
                </div>
                <div class="plm-kpi__cta mt-3 text-xs">打开图纸 →</div>
              </button>
            </div>
          </section>

          <section class="plm-panel" aria-labelledby="plm-quick-title">
            <div class="mb-3">
              <h2
                id="plm-quick-title"
                class="text-sm font-semibold text-[var(--el-text-color-primary)]"
              >
                快捷入口
              </h2>
              <p class="text-xs text-[var(--el-text-color-secondary)]">
                常用 PLM 模块
              </p>
            </div>
            <div class="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
              <button
                v-for="link in quickLinks"
                :key="link.path"
                type="button"
                class="plm-quick"
                :aria-label="`${link.title}：${link.desc}`"
                @click="go(link.path)"
              >
                <span class="plm-quick__icon" aria-hidden="true">
                  <IconifyIcon :icon="link.icon" class="size-4" />
                </span>
                <span class="font-medium text-[var(--el-text-color-primary)]">
                  {{ link.title }}
                </span>
                <span class="text-xs text-[var(--el-text-color-secondary)]">
                  {{ link.desc }}
                </span>
              </button>
            </div>
          </section>
        </div>

        <p class="text-xs leading-5 text-[var(--el-text-color-placeholder)]">
          口径：结构问题 = 启用 BOM / 工艺 / 发放图纸三者不一致的产品数；在途 ECR =
          未关闭申请；待生效 ECN = 已审签未切版；待审图纸 = pending_review。指标为软提示，不阻断业务。
        </p>
      </template>
    </div>
  </Page>
</template>

<style scoped>
.plm-kpi {
  cursor: pointer;
  border-radius: 10px;
  border: 1px solid var(--el-border-color-lighter);
  background: var(--el-bg-color);
  padding: 14px 16px;
  min-height: 7.25rem;
  transition:
    border-color 0.2s ease,
    box-shadow 0.2s ease,
    transform 0.2s ease;
}

.plm-kpi:hover {
  border-color: var(--el-color-primary-light-5);
  box-shadow: 0 6px 18px rgb(15 23 42 / 6%);
  transform: translateY(-1px);
}

.plm-kpi:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
}

.plm-kpi__value {
  font-size: 1.75rem;
  font-weight: 650;
  line-height: 1.15;
  color: var(--el-text-color-primary);
}

.plm-kpi__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 2.25rem;
  height: 2.25rem;
  border-radius: 999px;
  flex-shrink: 0;
}

.plm-kpi__cta {
  color: var(--el-color-primary);
  opacity: 0;
  transition: opacity 0.2s ease;
}

.plm-kpi:hover .plm-kpi__cta,
.plm-kpi:focus-visible .plm-kpi__cta {
  opacity: 1;
}

.plm-kpi--primary {
  border-left: 3px solid var(--el-color-primary);
}
.plm-kpi--primary .plm-kpi__icon {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}

.plm-kpi--success {
  border-left: 3px solid var(--el-color-success);
}
.plm-kpi--success .plm-kpi__icon {
  color: var(--el-color-success);
  background: var(--el-color-success-light-9);
}

.plm-kpi--warning {
  border-left: 3px solid var(--el-color-warning);
}
.plm-kpi--warning .plm-kpi__icon {
  color: var(--el-color-warning);
  background: var(--el-color-warning-light-9);
}

.plm-kpi--danger {
  border-left: 3px solid var(--el-color-danger);
}
.plm-kpi--danger .plm-kpi__icon {
  color: var(--el-color-danger);
  background: var(--el-color-danger-light-9);
}

.plm-kpi--neutral {
  border-left: 3px solid var(--el-border-color);
}
.plm-kpi--neutral .plm-kpi__icon {
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color);
}

.plm-panel {
  border-radius: 10px;
  border: 1px solid var(--el-border-color-lighter);
  background: var(--el-bg-color);
  padding: 14px 16px;
}

.plm-quick {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  cursor: pointer;
  border-radius: 8px;
  border: 1px solid var(--el-border-color-lighter);
  background: transparent;
  padding: 12px;
  min-height: 5.5rem;
  text-align: left;
  transition:
    border-color 0.2s ease,
    background-color 0.2s ease;
}

.plm-quick:hover {
  border-color: var(--el-color-primary-light-5);
  background: var(--el-fill-color-blank);
}

.plm-quick:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
}

.plm-quick__icon {
  display: inline-flex;
  color: var(--el-color-primary);
  margin-bottom: 2px;
}

@media (prefers-reduced-motion: reduce) {
  .plm-kpi,
  .plm-kpi__cta,
  .plm-quick {
    transition: none;
  }

  .plm-kpi:hover {
    transform: none;
  }
}
</style>

<script lang="ts" setup>
import {
  computed,
  onActivated,
  onDeactivated,
  onMounted,
  onUnmounted,
  ref,
} from 'vue';

import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElAlert,
  ElButton,
  ElDialog,
  ElDrawer,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElSkeleton,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  type TodoCenter,
  type TodoDetail,
  type TodoDetailRow,
  type TodoItem,
  type TodoTrend,
  captureTodoSnapshotApi,
  exportTodoDetailApi,
  getTodoCenterApi,
  getTodoDetailApi,
  getTodoTrendApi,
} from '#/api/core/erp-todo';
import { triggerBlobDownload } from '#/api/core/erp-writeoff';
import {
  type EcnExecHandlerOption,
  approveOverIssueApi,
  getEcnExecHandlersApi,
  rejectOverIssueApi,
  updateEcnExecItemApi,
} from '#/api/core/erp-manufacture';
import { pushWaveOrdersApi } from '#/api/core/wave-pick';

defineOptions({ name: 'ErpTodoCenter' });

const router = useRouter();

const loading = ref(false);
const data = ref<null | TodoCenter>(null);
const staleDays = ref(7);
const overdueDays = ref(30);
/** all=全公司口径；mine=只看我的（只影响 ECN，其余域无责任人字段） */
const scope = ref<'all' | 'mine'>('all');

// 明细抽屉：汇总接口只给数字，明细按下钻项懒加载，避免首页被明细拖慢
const detailVisible = ref(false);
const detailLoading = ref(false);
const detail = ref<null | TodoDetail>(null);
const activeItem = ref<null | TodoItem>(null);
const completing = ref('');

const totalCount = computed(() => data.value?.total_count ?? 0);

// S47 趋势：只画已采集的点，缺数据不补零——空档和归零是两件事
const trend = ref<null | TodoTrend>(null);
const trendLoading = ref(false);
const snapshotting = ref(false);

const trendMax = computed(() =>
  Math.max(1, ...(trend.value?.points.map((p) => p.total) ?? [1])),
);

function barHeight(total: number) {
  return `${Math.max(4, Math.round((total / trendMax.value) * 56))}px`;
}

/** 与前一天比：变多红、变少绿、持平灰 */
function barTone(index: number) {
  const points = trend.value?.points ?? [];
  if (index === 0) return 'bg-gray-300';
  const diff = points[index]!.total - points[index - 1]!.total;
  if (diff > 0) return 'bg-red-400';
  if (diff < 0) return 'bg-green-500';
  return 'bg-gray-300';
}

function deltaText(value: null | number | undefined, label: string) {
  if (value === null || value === undefined) return `${label} —`;
  if (value === 0) return `${label} 持平`;
  return `${label} ${value > 0 ? '+' : ''}${value}`;
}

function deltaTone(value: null | number | undefined) {
  if (!value) return 'text-gray-400';
  return value > 0 ? 'text-red-600' : 'text-green-600';
}

async function loadTrend() {
  trendLoading.value = true;
  try {
    trend.value = await getTodoTrendApi(14);
  } catch {
    // 趋势失败不影响主列表，静默即可
  } finally {
    trendLoading.value = false;
  }
}

async function captureSnapshot() {
  snapshotting.value = true;
  try {
    const result = await captureTodoSnapshotApi();
    ElMessage.success(
      `${result.created ? '已记录' : '已更新'} ${result.snapshot_date} 快照（${result.total_count} 项）`,
    );
    await Promise.all([loadTrend(), load()]);
  } catch {
    ElMessage.error('记录快照失败');
  } finally {
    snapshotting.value = false;
  }
}

// ---------- S50：趋势下钻 ----------
// 点击柱子看当天构成：数据全部来自快照已存的 group_totals/item_counts，零后端请求

const GROUP_LABELS: Record<string, string> = {
  inventory: '库存',
  finance: '财务',
  plm: '工程变更',
  manufacture: '制程',
  reconcile: '账实一致',
};

const ITEM_LABELS: Record<string, string> = {
  negative_stock: '负库存',
  shortage: '库存不足',
  overstock: '库存超储',
  expiring: '临期批次',
  stale: '呆滞库存',
  ar_overdue: '应收逾期',
  ap_overdue: '应付逾期',
  ecn_pending: 'ECN 待处理',
  ecn_stale: 'ECN 超期',
  over_issue_pending: '超领待审',
  location_diff: '库位差异',
  batch_diff: '批次差异',
};

const drillVisible = ref(false);
const drillIndex = ref(-1);

const drillPoint = computed(() => trend.value?.points[drillIndex.value] ?? null);
// 上一次记录可能不是昨天：中间有缺档时对比对象是「前一个采集点」，诚实标注日期
const drillPrev = computed(() =>
  drillIndex.value > 0 ? (trend.value?.points[drillIndex.value - 1] ?? null) : null,
);

function openDrill(index: number) {
  drillIndex.value = index;
  drillVisible.value = true;
}

function deltaToneClass(delta: number) {
  if (delta === 0) return 'text-gray-400';
  // 待办变少是好事：升红、降绿，与趋势条同语义
  return delta > 0 ? 'text-red-600' : 'text-green-600';
}

interface DrillRow {
  key: string;
  label: string;
  now: number;
  was: number;
  delta: number;
}

function mergeRows(
  cur: Record<string, number>,
  prev: Record<string, number>,
  labels: Record<string, string>,
): DrillRow[] {
  const keys = Array.from(new Set([...Object.keys(cur), ...Object.keys(prev)]));
  return keys
    .map((key) => {
      const now = cur[key] ?? 0;
      const was = prev[key] ?? 0;
      return { key, label: labels[key] ?? key, now, was, delta: now - was };
    })
    // 两天都是 0 的项没有信息量，不占行
    .filter((row) => row.now > 0 || row.was > 0)
    .sort((a, b) => b.delta - a.delta || b.now - a.now);
}

const drillGroupRows = computed(() =>
  mergeRows(drillPoint.value?.groups ?? {}, drillPrev.value?.groups ?? {}, GROUP_LABELS),
);
const drillItemRows = computed(() =>
  mergeRows(drillPoint.value?.items ?? {}, drillPrev.value?.items ?? {}, ITEM_LABELS),
);

/** 有实际待办的项才值得高亮，0 项一律压成灰色，避免整屏都是红点。 */
function tone(item: TodoItem) {
  if (!item.count) return 'text-gray-400 border-gray-200';
  if (item.severity === 'danger') return 'text-red-600 border-red-200';
  if (item.severity === 'warning') return 'text-orange-600 border-orange-200';
  return 'text-blue-600 border-blue-200';
}

function countTone(item: TodoItem) {
  if (!item.count) return 'text-gray-300';
  if (item.severity === 'danger') return 'text-red-600';
  if (item.severity === 'warning') return 'text-orange-600';
  return 'text-blue-600';
}

async function load() {
  loading.value = true;
  try {
    data.value = await getTodoCenterApi({
      stale_days: staleDays.value,
      overdue_days: overdueDays.value,
      scope: scope.value,
    });
    lastLoadAt.value = Date.now();
  } catch (error) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

// ---------- S62：数字新鲜度 ----------
// 待办数字只在进页时算一次的话，去处理完回来看的还是旧数——
// 「看见 → 处理 → 回来确认」的最后一步就断了。三个补位：
// 页签重进（keep-alive 下 onActivated）、窗口聚焦（在别的页处理完切回来）、
// 可见时低频轮询（挂着不动的页面自己追上现实）。全部走 maybeReload 节流，
// 手动刷新按钮不受限——用户点「刷新」就是真要刷。
const REFRESH_INTERVAL_MS = 60_000;
const MIN_RELOAD_GAP_MS = 15_000;

const lastLoadAt = ref(0);
let pageActive = false;
let reloadTimer: ReturnType<typeof setInterval> | undefined;

function maybeReload() {
  if (!pageActive || Date.now() - lastLoadAt.value < MIN_RELOAD_GAP_MS) {
    return;
  }
  void load();
}

onMounted(() => {
  pageActive = true;
  load();
  loadTrend();
  window.addEventListener('focus', maybeReload);
  reloadTimer = setInterval(() => {
    // 后台标签页不值得花请求：等用户真正看它时再对表
    if (!document.hidden) maybeReload();
  }, REFRESH_INTERVAL_MS);
});

onActivated(() => {
  // keep-alive 页签切回来不重走 onMounted，这里补一枪
  pageActive = true;
  maybeReload();
});

onDeactivated(() => {
  pageActive = false;
});

onUnmounted(() => {
  pageActive = false;
  window.removeEventListener('focus', maybeReload);
  if (reloadTimer) clearInterval(reloadTimer);
});

function switchScope(next: 'all' | 'mine') {
  if (scope.value === next) return;
  scope.value = next;
  load();
}

async function loadDetail() {
  if (!activeItem.value) return;
  detailLoading.value = true;
  try {
    detail.value = await getTodoDetailApi({
      key: activeItem.value.key,
      limit: 50,
      stale_days: staleDays.value,
      overdue_days: overdueDays.value,
      scope: scope.value,
    });
  } catch {
    ElMessage.error('加载明细失败');
  } finally {
    detailLoading.value = false;
  }
}

function openDetail(item: TodoItem) {
  if (!item.count) return;
  activeItem.value = item;
  detail.value = null;
  detailVisible.value = true;
  loadDetail();
}

/** ECN 事项可在抽屉里直接完成；库存与账款必须去各自单据处理 */
async function completeRow(row: TodoDetailRow) {
  if (!row.id) return;
  completing.value = row.id;
  try {
    await updateEcnExecItemApi(row.id, { status: 'done' });
    ElMessage.success('已标记完成');
    // 明细和汇总都要刷：否则卡片上的数字比抽屉慢一步
    await Promise.all([loadDetail(), load()]);
  } catch {
    ElMessage.error('操作失败');
  } finally {
    completing.value = '';
  }
}

// ---------- S79：超领批准/驳回、波次推审核 ----------
const acting = ref('');

function hasAction(name: string) {
  return detail.value?.actions?.includes(name) ?? false;
}

function hasAnyInlineAction() {
  const a = detail.value?.actions || [];
  return a.some((x) =>
    ['complete', 'approve', 'reject', 'push_approve'].includes(x),
  );
}

async function approveOverIssueRow(row: TodoDetailRow) {
  if (!row.id) return;
  try {
    await ElMessageBox.confirm('确认批准该超领申请？', '批准超领', {
      type: 'warning',
      confirmButtonText: '批准',
    });
  } catch {
    return;
  }
  acting.value = `approve:${row.id}`;
  try {
    await approveOverIssueApi(row.id);
    ElMessage.success('已批准');
    await Promise.all([loadDetail(), load()]);
  } catch {
    ElMessage.error('批准失败');
  } finally {
    acting.value = '';
  }
}

async function rejectOverIssueRow(row: TodoDetailRow) {
  if (!row.id) return;
  let reason = '';
  try {
    const { value } = await ElMessageBox.prompt('请填写驳回原因', '驳回超领', {
      inputPlaceholder: '必填',
      confirmButtonText: '驳回',
      inputValidator: (v) => !!String(v || '').trim() || '驳回必须填写原因',
    });
    reason = String(value || '').trim();
  } catch {
    return;
  }
  acting.value = `reject:${row.id}`;
  try {
    await rejectOverIssueApi(row.id, reason);
    ElMessage.success('已驳回');
    await Promise.all([loadDetail(), load()]);
  } catch {
    ElMessage.error('驳回失败');
  } finally {
    acting.value = '';
  }
}

async function pushWaveRow(row: TodoDetailRow) {
  if (!row.id) return;
  try {
    await ElMessageBox.confirm(
      '将该波次内待审出库单批量推审核？库存不足的单会单独失败，不影响其他单。',
      '推审核',
      { type: 'warning', confirmButtonText: '推审核' },
    );
  } catch {
    return;
  }
  acting.value = `push:${row.id}`;
  try {
    const result = await pushWaveOrdersApi(row.id);
    ElMessage.success(
      `推审核完成：通过 ${result.pushed} / 跳过 ${result.skipped} / 失败 ${result.failed}`,
    );
    await Promise.all([loadDetail(), load()]);
  } catch {
    ElMessage.error('推审核失败');
  } finally {
    acting.value = '';
  }
}

// ---------- S51：抽屉内指派 ----------
// 事项常常不是登录人该做的：看到未指派/派错人的行，当场就能改派，不必跳回 ECN 看板

const assignVisible = ref(false);
const assignRow = ref<null | TodoDetailRow>(null);
const assignHandler = ref('');
const assigning = ref(false);
const handlerOptions = ref<EcnExecHandlerOption[]>([]);

function assignLabel(row: null | TodoDetailRow) {
  if (!row) return '';
  // 处理人列固定在最后一格；未指派的行直接预选「未指派」
  const current = row.cells[row.cells.length - 1] ?? '';
  return current === '未指派' ? '' : current;
}

async function openAssign(row: TodoDetailRow) {
  assignRow.value = row;
  assignHandler.value = assignLabel(row);
  assignVisible.value = true;
  if (!handlerOptions.value.length) {
    handlerOptions.value = await getEcnExecHandlersApi().catch(() => []);
  }
}

async function submitAssign() {
  if (!assignRow.value?.id) return;
  assigning.value = true;
  try {
    // 空串 = 显式清空（后端区分「不传=记当前人」「空串=清空」）
    await updateEcnExecItemApi(assignRow.value.id, {
      handler: assignHandler.value || '',
    });
    ElMessage.success('已更新处理人');
    assignVisible.value = false;
    await Promise.all([loadDetail(), load()]);
  } catch {
    ElMessage.error('指派失败');
  } finally {
    assigning.value = false;
  }
}

function goHandle() {
  const link = activeItem.value?.link;
  if (!link) return;
  detailVisible.value = false;
  router.push(link);
}

// ---------- S52：明细导出（与抽屉同口径，含当前阈值与视角） ----------
const exporting = ref(false);

async function exportDetail() {
  if (!activeItem.value) return;
  exporting.value = true;
  try {
    const blob = await exportTodoDetailApi({
      key: activeItem.value.key,
      limit: 500,
      stale_days: staleDays.value,
      overdue_days: overdueDays.value,
      scope: scope.value,
    });
    triggerBlobDownload(blob, `todo-${activeItem.value.key}.csv`);
  } catch {
    ElMessage.error('导出失败');
  } finally {
    exporting.value = false;
  }
}

</script>

<template>
  <Page title="待办中心" description="库存、财务、工程变更、账实一致四域待办汇总">
    <div class="mb-3 flex flex-wrap items-center gap-3">
      <div class="text-sm text-gray-600">
        当前待办
        <span class="ml-1 text-2xl font-semibold" :class="totalCount > 0 ? 'text-orange-600' : 'text-green-600'">
          {{ totalCount }}
        </span>
        项
      </div>
      <span v-if="data" class="text-xs text-gray-400">
        刷新于 {{ data.generated_at }}
      </span>

      <div class="flex items-center gap-1">
        <ElButton
          size="small"
          :type="scope === 'all' ? 'primary' : ''"
          @click="switchScope('all')"
        >
          全公司
        </ElButton>
        <ElButton
          size="small"
          :type="scope === 'mine' ? 'primary' : ''"
          @click="switchScope('mine')"
        >
          只看我的
        </ElButton>
        <span v-if="scope === 'mine'" class="text-[11px] text-gray-400">
          仅 ECN 按处理人过滤，其余域无责任人字段
        </span>
      </div>

      <div class="ml-auto flex flex-wrap items-center gap-2 text-xs text-gray-500">
        <span>ECN 超期</span>
        <ElSelect v-model="staleDays" class="w-24" size="small" @change="load">
          <ElOption :value="3" label="3 天" />
          <ElOption :value="7" label="7 天" />
          <ElOption :value="14" label="14 天" />
          <ElOption :value="30" label="30 天" />
        </ElSelect>
        <span>账款逾期</span>
        <ElSelect v-model="overdueDays" class="w-24" size="small" @change="load">
          <ElOption :value="30" label="30 天" />
          <ElOption :value="60" label="60 天" />
          <ElOption :value="90" label="90 天" />
        </ElSelect>
        <ElButton size="small" type="primary" :icon="Refresh" :loading="loading" @click="load">
          刷新
        </ElButton>
      </div>
    </div>

    <ElAlert
      v-if="!loading && data?.no_permission"
      type="warning"
      :closable="false"
      show-icon
      class="mb-3"
      title="没有可查看的待办域"
      description="当前账号未被分配库存、财务、工程变更、账实一致任一菜单，请联系管理员授权。"
    />
    <ElAlert
      v-else-if="!loading && totalCount === 0"
      type="success"
      :closable="false"
      show-icon
      class="mb-3"
      title="暂无待办"
      :description="
        scope === 'mine'
          ? '没有指派给你的 ECN 待处理事项，其余域已按全公司口径显示。'
          : '库存无风险、账款无逾期、ECN 已收尾、对账无差异。'
      "
    />

    <div v-loading="trendLoading" class="mb-3 rounded border border-gray-200 p-3">
      <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div class="flex items-baseline gap-2">
          <span class="text-sm font-semibold">近 14 天趋势</span>
          <span v-if="trend?.summary.point_count" class="text-xs text-gray-400">
            已记录 {{ trend.summary.point_count }} 天，点击柱子看当天构成
          </span>
        </div>
        <div class="flex items-center gap-3 text-xs">
          <span :class="deltaTone(trend?.summary.delta_day)">
            {{ deltaText(trend?.summary.delta_day, '较上次') }}
          </span>
          <span :class="deltaTone(trend?.summary.delta_week)">
            {{ deltaText(trend?.summary.delta_week, '较上周') }}
          </span>
          <ElButton size="small" :loading="snapshotting" @click="captureSnapshot">
            记录今日快照
          </ElButton>
        </div>
      </div>

      <div v-if="trend?.points.length" class="flex items-end gap-1">
        <div
          v-for="(point, index) in trend.points"
          :key="point.date"
          class="flex flex-1 cursor-pointer flex-col items-center gap-1"
          :title="`${point.date}：${point.total} 项，点击查看构成`"
          @click="openDrill(index)"
        >
          <span class="text-[10px] text-gray-500">{{ point.total }}</span>
          <div
            class="w-full rounded-sm"
            :class="barTone(index)"
            :style="{ height: barHeight(point.total) }"
          ></div>
          <span class="text-[10px] text-gray-400">{{ point.date.slice(5) }}</span>
        </div>
      </div>
      <div v-else class="text-xs text-gray-400">
        尚无历史快照。定时任务每天 08:30 记录一个点；也可以现在手动记录，明天起就能看到变化。
      </div>
    </div>

    <ElSkeleton v-if="loading && !data" :rows="6" animated />

    <div v-else class="grid grid-cols-1 gap-3 lg:grid-cols-2">
      <div
        v-for="group in data?.groups || []"
        :key="group.key"
        class="rounded border border-gray-200 p-3"
      >
        <div class="mb-2 flex items-baseline justify-between">
          <div class="flex items-baseline gap-2">
            <span class="text-sm font-semibold">{{ group.title }}</span>
            <span class="text-xs text-gray-400">{{ group.subtitle }}</span>
            <ElTag v-if="group.personalized" size="small" type="success">我的</ElTag>
          </div>
          <span
            class="text-xs"
            :class="group.total > 0 ? 'text-orange-600' : 'text-gray-400'"
          >
            {{ group.total }}
          </span>
        </div>

        <div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
          <div
            v-for="item in group.items"
            :key="item.key"
            class="rounded border px-3 py-2 transition"
            :class="[
              tone(item),
              item.count > 0 ? 'cursor-pointer hover:bg-gray-50' : 'cursor-default',
            ]"
            @click="openDetail(item)"
          >
            <div class="flex items-baseline justify-between gap-2">
              <span class="text-xs">{{ item.title }}</span>
              <span class="text-lg font-semibold" :class="countTone(item)">
                {{ item.count }}
              </span>
            </div>
            <div class="mt-1 text-[11px] text-gray-400">
              {{ item.detail }}
            </div>
            <div v-if="item.amount && Number(item.amount) > 0" class="text-[11px] text-gray-500">
              金额 {{ item.amount }}
            </div>
          </div>
        </div>
      </div>
    </div>

    <ElDialog
      v-model="drillVisible"
      :title="`${drillPoint?.date ?? ''} 快照 · 共 ${drillPoint?.total ?? 0} 项`"
      width="540px"
    >
      <div class="mb-3 text-xs text-gray-500">
        <template v-if="drillPrev">
          与上一次记录（{{ drillPrev.date }}，共 {{ drillPrev.total }} 项）对比。
          <span class="text-red-600">红色 = 积压变多</span>，
          <span class="text-green-600">绿色 = 积压减少</span>。
        </template>
        <template v-else>这是窗口内最早的记录，暂无可对比的前一次采集。</template>
      </div>

      <div class="mb-3 grid grid-cols-2 gap-2">
        <div
          v-for="row in drillGroupRows"
          :key="row.key"
          class="rounded border border-gray-100 px-2 py-1.5"
        >
          <div class="flex items-baseline justify-between">
            <span class="text-xs text-gray-600">{{ row.label }}</span>
            <span class="text-sm font-semibold">{{ row.now }}</span>
          </div>
          <div v-if="drillPrev" class="text-[11px]" :class="deltaToneClass(row.delta)">
            较上次 {{ row.delta > 0 ? '+' : '' }}{{ row.delta }}
          </div>
        </div>
      </div>

      <ElTable :data="drillItemRows" size="small" max-height="320">
        <ElTableColumn label="事项" min-width="130">
          <template #default="{ row }">{{ row.label }}</template>
        </ElTableColumn>
        <ElTableColumn label="当天" width="80" align="right">
          <template #default="{ row }">
            <span :class="row.now === 0 ? 'text-gray-400' : ''">{{ row.now }}</span>
          </template>
        </ElTableColumn>
        <ElTableColumn
          v-if="drillPrev"
          :label="`上次(${drillPrev.date.slice(5)})`"
          width="110"
          align="right"
        >
          <template #default="{ row }">
            <span :class="row.was === 0 ? 'text-gray-400' : ''">{{ row.was }}</span>
          </template>
        </ElTableColumn>
        <ElTableColumn v-if="drillPrev" label="变化" width="80" align="right">
          <template #default="{ row }">
            <span :class="deltaToneClass(row.delta)">
              {{ row.delta > 0 ? `+${row.delta}` : row.delta }}
            </span>
          </template>
        </ElTableColumn>
        <template #empty>
          <span class="text-gray-400">当天快照没有分项记录</span>
        </template>
      </ElTable>

      <div class="mt-3 text-xs text-gray-400">
        构成取自当日快照的分组计数，与趋势条同源；要看具体单据，请到对应分组卡片的抽屉里查。
      </div>
    </ElDialog>

    <ElDialog v-model="assignVisible" title="指派处理人" width="420px">
      <div class="mb-3 text-sm text-gray-600">
        <template v-if="assignRow">
          {{ assignRow.cells[0] }} · {{ assignRow.cells[2] }}
        </template>
      </div>
      <ElSelect
        v-model="assignHandler"
        class="w-full"
        placeholder="选择处理人"
        clearable
      >
        <ElOption label="未指派（清空）" value="" />
        <ElOption
          v-for="h in handlerOptions"
          :key="h.username"
          :label="`${h.name}（${h.username}）`"
          :value="h.username"
        />
      </ElSelect>
      <div class="mt-2 text-xs text-gray-400">
        候选人为有 ECN 菜单授权的启用用户。清空后该事项回到「未指派」。
      </div>
      <template #footer>
        <ElButton @click="assignVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="assigning" @click="submitAssign">
          确定
        </ElButton>
      </template>
    </ElDialog>

    <ElDrawer v-model="detailVisible" size="640px" :title="detail?.title || activeItem?.title || '明细'">
      <div v-loading="detailLoading">
        <template v-if="detail">
          <div class="mb-2 flex items-center justify-between">
            <div class="text-xs text-gray-500">
              共
              <span class="font-semibold text-gray-800">{{ detail.total }}</span>
              条
              <span v-if="detail.truncated" class="ml-1 text-orange-600">
                （仅显示前 {{ detail.rows.length }} 条）
              </span>
            </div>
            <ElTag v-if="hasAction('complete')" size="small" type="info">
              ECN 事项可标记完成 / 指派
            </ElTag>
            <ElTag v-else-if="hasAction('approve')" size="small" type="warning">
              超领可就地批准 / 驳回
            </ElTag>
            <ElTag v-else-if="hasAction('push_approve')" size="small" type="success">
              波次可就地推审核
            </ElTag>
          </div>

          <ElTable :data="detail.rows" border size="small" max-height="calc(100vh - 220px)">
            <ElTableColumn
              v-for="(col, index) in detail.columns"
              :key="col"
              :label="col"
              :min-width="index === 0 ? 200 : 100"
            >
              <template #default="{ row }">
                <span
                  :class="[
                    index === 3 && Number(row.cells[index]) < 0 ? 'text-red-600' : '',
                    // ECN 明细最后一列是处理人：未指派的高亮，这是最需要被看见的一行
                    hasAction('complete') &&
                    index === detail.columns.length - 1 &&
                    row.cells[index] === '未指派'
                      ? 'font-medium text-orange-600'
                      : '',
                  ]"
                >
                  {{ row.cells[index] }}
                </span>
              </template>
            </ElTableColumn>
            <ElTableColumn
              v-if="hasAnyInlineAction()"
              label="操作"
              :width="hasAction('approve') || hasAction('push_approve') ? 160 : 120"
              align="center"
            >
              <template #default="{ row }">
                <template v-if="hasAction('complete')">
                  <ElButton
                    link
                    type="primary"
                    size="small"
                    :loading="completing === row.id"
                    @click="completeRow(row)"
                  >
                    完成
                  </ElButton>
                  <ElButton link type="warning" size="small" @click="openAssign(row)">
                    指派
                  </ElButton>
                </template>
                <template v-if="hasAction('approve')">
                  <ElButton
                    link
                    type="primary"
                    size="small"
                    :loading="acting === `approve:${row.id}`"
                    @click="approveOverIssueRow(row)"
                  >
                    批准
                  </ElButton>
                  <ElButton
                    link
                    type="danger"
                    size="small"
                    :loading="acting === `reject:${row.id}`"
                    @click="rejectOverIssueRow(row)"
                  >
                    驳回
                  </ElButton>
                </template>
                <template v-if="hasAction('push_approve')">
                  <ElButton
                    link
                    type="primary"
                    size="small"
                    :loading="acting === `push:${row.id}`"
                    @click="pushWaveRow(row)"
                  >
                    推审核
                  </ElButton>
                </template>
              </template>
            </ElTableColumn>
            <template #empty>
              <span class="text-gray-400">没有待处理记录</span>
            </template>
          </ElTable>

          <div class="mt-3 text-xs text-gray-400">
            库存与账款需到对应单据处理；超领批准/驳回、波次推审核与业务页同口径，不绕开校验改数。
          </div>
        </template>
        <div v-else-if="!detailLoading" class="text-sm text-gray-400">暂无数据</div>
      </div>

      <template #footer>
        <ElButton :loading="exporting" @click="exportDetail">导出 CSV</ElButton>
        <ElButton @click="detailVisible = false">关闭</ElButton>
        <ElButton type="primary" @click="goHandle">去处理</ElButton>
      </template>
    </ElDrawer>
  </Page>
</template>

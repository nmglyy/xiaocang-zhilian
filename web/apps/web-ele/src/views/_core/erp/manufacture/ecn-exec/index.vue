<script lang="ts" setup>
import { computed, onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElAlert,
  ElButton,
  ElDialog,
  ElDrawer,
  ElMessage,
  ElOption,
  ElProgress,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  type EcnExecHandlerOption,
  type EcnExecItem,
  type EcnExecOverview,
  type EcnExecOverviewRow,
  assignEcnExecApi,
  exportEcnExecOverviewApi,
  getEcnExecChecklistApi,
  getEcnExecHandlersApi,
  getEcnExecOverviewApi,
  updateEcnExecItemApi,
} from '#/api/core/erp-manufacture';
import { triggerBlobDownload } from '#/api/core/erp-writeoff';

defineOptions({ name: 'ErpEcnExec' });

const loading = ref(false);
const data = ref<EcnExecOverview | null>(null);
const staleDays = ref(7);
const onlyPending = ref(true);

const summary = computed(
  () =>
    data.value?.summary ?? {
      ecn_total: 0,
      ecn_with_pending: 0,
      items_total: 0,
      pending: 0,
      done: 0,
      na: 0,
      stale_ecn: 0,
      stale_days: 7,
      unassigned_pending: 0,
    },
);

async function load() {
  loading.value = true;
  try {
    data.value = await getEcnExecOverviewApi({
      stale_days: staleDays.value,
      only_pending: onlyPending.value,
    });
  } catch (error) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

// ---------- 明细抽屉 ----------

const drawerVisible = ref(false);
const currentRow = ref<EcnExecOverviewRow | null>(null);
const items = ref<EcnExecItem[]>([]);
const itemsLoading = ref(false);

/** 待处理排前面：打开抽屉的目的就是处理未完成项。 */
const sortedItems = computed(() =>
  [...items.value].sort((a, b) => {
    const weight = (s: string) => (s === 'pending' ? 0 : s === 'done' ? 1 : 2);
    return weight(a.status) - weight(b.status);
  }),
);

const pendingItems = computed(() =>
  items.value.filter((item) => item.status === 'pending'),
);

async function openDetail(row: EcnExecOverviewRow) {
  currentRow.value = row;
  drawerVisible.value = true;
  await loadItems();
}

async function loadItems() {
  if (!currentRow.value) return;
  itemsLoading.value = true;
  try {
    const res = await getEcnExecChecklistApi(currentRow.value.ecn_id);
    items.value = res.items || [];
  } finally {
    itemsLoading.value = false;
  }
}

async function markDone(item: EcnExecItem) {
  await updateEcnExecItemApi(item.id, { status: 'done' });
  await Promise.all([loadItems(), load()]);
}

function rowClass({ row }: { row: EcnExecOverviewRow }) {
  return row.is_stale ? 'bg-red-50/40' : '';
}

// ---------- S49：整单指派 ----------

const assignVisible = ref(false);
const assignRow = ref<EcnExecOverviewRow | null>(null);
const assignHandler = ref('');
const assigning = ref(false);
const handlerOptions = ref<EcnExecHandlerOption[]>([]);

async function openAssign(row: EcnExecOverviewRow) {
  assignRow.value = row;
  // 已有唯一处理人时默认选中，减少一次点击；多人或未指派则留空让用户选
  const owners = (row.handlers || []).filter((h) => !h.unassigned);
  assignHandler.value = owners.length === 1 ? owners[0]!.handler : '';
  assignVisible.value = true;
  if (!handlerOptions.value.length) {
    handlerOptions.value = await getEcnExecHandlersApi().catch(() => []);
  }
}

async function submitAssign() {
  if (!assignRow.value) return;
  assigning.value = true;
  try {
    const res = await assignEcnExecApi(
      assignRow.value.ecn_id,
      assignHandler.value || '',
    );
    ElMessage.success(
      res.updated > 0
        ? `已指派 ${res.updated} 个待处理事项`
        : '该变更单没有待处理事项',
    );
    assignVisible.value = false;
    await load();
  } catch {
    ElMessage.error('指派失败');
  } finally {
    assigning.value = false;
  }
}

// ---------- S52：导出（与页面同口径，含当前阈值与筛选） ----------
const exporting = ref(false);

async function exportOverview() {
  exporting.value = true;
  try {
    const blob = await exportEcnExecOverviewApi({
      stale_days: staleDays.value,
      only_pending: onlyPending.value,
    });
    triggerBlobDownload(blob, 'ecn-exec-overview.csv');
  } catch {
    ElMessage.error('导出失败');
  } finally {
    exporting.value = false;
  }
}

// S61：待办中心带参直达（?only_pending=1&stale_days=14）
// 口径跟统计走：待办说「14 天+」，落地筛选也是 14 天+；非法值忽略回落默认
const route = useRoute();

function applyRouteQuery() {
  const stale = Number(route.query.stale_days);
  if (Number.isFinite(stale) && stale >= 1 && stale <= 365) {
    staleDays.value = stale;
  }
  const onlyPendingQuery = route.query.only_pending;
  if (onlyPendingQuery != null) {
    onlyPending.value =
      onlyPendingQuery !== '0' && onlyPendingQuery !== 'false';
  }
}

onMounted(() => {
  applyRouteQuery();
  void load();
});
</script>

<template>
  <Page title="ECN 执行看板" description="跨变更单查看执行清单收尾情况，挂得最久的排在最前">
    <div class="mb-3 grid grid-cols-2 gap-3 md:grid-cols-4">
      <div class="rounded border border-gray-200 p-3">
        <div class="text-xs text-gray-500">有执行清单的 ECN</div>
        <div class="mt-1 text-xl font-semibold">{{ summary.ecn_total }}</div>
      </div>
      <div class="rounded border border-gray-200 p-3">
        <div class="text-xs text-gray-500">未收尾 ECN</div>
        <div class="mt-1 text-xl font-semibold text-orange-600">
          {{ summary.ecn_with_pending }}
        </div>
      </div>
      <div class="rounded border border-gray-200 p-3">
        <div class="text-xs text-gray-500">待处理事项</div>
        <div class="mt-1 text-xl font-semibold">{{ summary.pending }}</div>
      </div>
      <div class="rounded border border-gray-200 p-3">
        <div class="text-xs text-gray-500">超期 ECN（≥{{ summary.stale_days }} 天）</div>
        <div class="mt-1 text-xl font-semibold text-red-600">
          {{ summary.stale_ecn }}
        </div>
      </div>
    </div>

    <div class="mb-3 flex flex-wrap items-center gap-2">
      <span class="text-xs text-gray-500">超期阈值</span>
      <ElSelect v-model="staleDays" class="w-24" size="small" @change="load">
        <ElOption :value="3" label="3 天" />
        <ElOption :value="7" label="7 天" />
        <ElOption :value="14" label="14 天" />
        <ElOption :value="30" label="30 天" />
      </ElSelect>
      <div class="flex items-center gap-2 text-xs text-gray-500">
        <span>只看未收尾</span>
        <ElSwitch v-model="onlyPending" size="small" @change="load" />
      </div>
      <ElButton size="small" type="primary" @click="load">刷新</ElButton>
      <ElButton
        size="small"
        :loading="exporting"
        @click="exportOverview"
      >
        导出 CSV
      </ElButton>
    </div>

    <div v-if="data && data.by_category.length" class="mb-3 flex flex-wrap gap-2">
      <ElTag
        v-for="cat in data.by_category"
        :key="cat.category"
        size="small"
        :type="cat.pending > 0 ? 'warning' : 'success'"
      >
        {{ cat.category_display }}：待处理 {{ cat.pending }} / 共 {{ cat.total }}
      </ElTag>
    </div>

    <div
      v-if="data && data.by_handler.length"
      class="mb-3 rounded border border-gray-200"
    >
      <div class="flex items-center justify-between border-b border-gray-100 px-3 py-2">
        <div class="flex items-center gap-2">
          <span class="text-sm font-semibold">按处理人分</span>
          <span class="text-xs text-gray-400">只统计待处理项；无人认领的排最前</span>
        </div>
        <span v-if="summary.unassigned_pending > 0" class="text-xs text-orange-600">
          未指派 {{ summary.unassigned_pending }} 项
        </span>
      </div>
      <ElTable :data="data.by_handler" size="small" max-height="240">
        <ElTableColumn label="处理人" min-width="120">
          <template #default="{ row }">
            <span :class="row.unassigned ? 'font-medium text-orange-600' : ''">
              {{ row.handler_display }}
            </span>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="pending" label="待处理" width="90" align="right" />
        <ElTableColumn label="其中超期" width="100" align="right">
          <template #default="{ row }">
            <span :class="row.stale > 0 ? 'text-red-600' : 'text-gray-400'">
              {{ row.stale }}
            </span>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="ecn_count" label="涉及变更" width="100" align="right" />
        <ElTableColumn label="最久滞留" width="110" align="right">
          <template #default="{ row }">{{ row.oldest_pending_days }} 天</template>
        </ElTableColumn>
        <ElTableColumn label="占比" min-width="150">
          <template #default="{ row }">
            <div class="flex items-center gap-2">
              <div class="h-2 flex-1 rounded bg-gray-100">
                <div
                  class="h-2 rounded"
                  :class="row.unassigned ? 'bg-orange-400' : 'bg-blue-400'"
                  :style="{ width: `${row.share}%` }"
                ></div>
              </div>
              <span class="text-xs text-gray-500">{{ row.share }}%</span>
            </div>
          </template>
        </ElTableColumn>
      </ElTable>
    </div>

    <ElAlert
      v-if="summary.stale_ecn > 0"
      type="warning"
      :closable="false"
      show-icon
      class="mb-3"
      :title="`有 ${summary.stale_ecn} 张变更单的执行清单超过 ${summary.stale_days} 天未收尾`"
      description="清单项按创建时间计算滞留天数。若变更已实际执行完毕，请在明细里标记「完成」或「不适用」，否则看板会一直提示。"
    />

    <ElTable
      v-loading="loading"
      :data="data?.rows || []"
      :row-class-name="rowClass"
      border
      size="small"
    >
      <ElTableColumn prop="ecn_number" label="变更单号" width="150">
        <template #default="{ row }">
          <ElButton link type="primary" @click="openDetail(row)">
            {{ row.ecn_number }}
          </ElButton>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="product_number" label="产成品" width="140" />
      <ElTableColumn prop="ecn_status_display" label="状态" width="90" />
      <ElTableColumn label="收尾进度" min-width="160">
        <template #default="{ row }">
          <ElProgress
            :percentage="row.progress"
            :stroke-width="8"
            :status="row.progress === 100 ? 'success' : undefined"
          />
        </template>
      </ElTableColumn>
      <ElTableColumn label="待处理" width="90" align="right">
        <template #default="{ row }">
          <span :class="row.pending > 0 ? 'font-medium text-orange-600' : 'text-gray-400'">
            {{ row.pending }}
          </span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="最久滞留" width="110" align="right">
        <template #default="{ row }">
          <span v-if="row.oldest_pending_days === null" class="text-gray-400">-</span>
          <span v-else :class="row.is_stale ? 'font-medium text-red-600' : ''">
            {{ row.oldest_pending_days }} 天
          </span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="处理人" min-width="160">
        <template #default="{ row }">
          <div class="flex flex-wrap gap-1">
            <ElTag
              v-for="chip in row.handlers"
              :key="chip.handler || 'none'"
              size="small"
              :type="chip.unassigned ? 'warning' : 'info'"
            >
              {{ chip.handler_display }} · {{ chip.pending }}
            </ElTag>
            <span v-if="!row.handlers.length" class="text-xs text-gray-400">-</span>
          </div>
        </template>
      </ElTableColumn>
      <ElTableColumn label="操作" width="130" align="center">
        <template #default="{ row }">
          <ElButton link type="primary" @click="openDetail(row)">处理</ElButton>
          <ElButton
            link
            type="warning"
            :disabled="row.pending === 0"
            @click="openAssign(row)"
          >
            指派
          </ElButton>
        </template>
      </ElTableColumn>
      <template #empty>
        <span class="text-gray-400">
          {{ onlyPending ? '所有执行清单都已收尾' : '尚无执行清单，ECN 生效后会自动生成' }}
        </span>
      </template>
    </ElTable>

    <ElDrawer
      v-model="drawerVisible"
      :title="`执行清单 · ${currentRow?.ecn_number ?? ''}`"
      size="620px"
      destroy-on-close
    >
      <div v-loading="itemsLoading">
        <div class="mb-3 text-sm text-gray-500">
          {{ currentRow?.product_number }} · 待处理 {{ pendingItems.length }} /
          {{ items.length }}
        </div>

        <ElAlert
          v-if="!itemsLoading && items.length === 0"
          type="info"
          :closable="false"
          show-icon
          title="该变更单没有执行清单"
          description="清单在 ECN 生效时自动生成；若变更是历史数据，可在 ECN 页面点「生成 / 刷新」。"
        />

        <div
          v-for="item in sortedItems"
          :key="item.id"
          class="mb-2 rounded border border-gray-200 px-3 py-2"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-2">
                <ElTag
                  :type="
                    item.status === 'done'
                      ? 'success'
                      : item.status === 'na'
                        ? 'info'
                        : 'warning'
                  "
                  size="small"
                >
                  {{ item.status_display }}
                </ElTag>
                <span class="text-xs text-gray-400">{{ item.category_display }}</span>
                <span class="text-sm font-medium">{{ item.title }}</span>
              </div>
              <div v-if="item.detail" class="mt-1 text-xs text-gray-500">
                {{ item.detail }}
              </div>
              <div
                v-if="item.status === 'pending' && item.handler"
                class="mt-1 text-xs text-blue-600"
              >
                处理人 {{ item.handler }}
              </div>
              <div v-if="item.done_at" class="mt-1 text-xs text-gray-400">
                完成于 {{ item.done_at }}{{ item.handler ? ` · ${item.handler}` : '' }}
              </div>
            </div>
            <ElButton
              v-if="item.status === 'pending'"
              link
              type="success"
              size="small"
              @click="markDone(item)"
            >
              完成
            </ElButton>
          </div>
        </div>
      </div>
    </ElDrawer>

    <ElDialog v-model="assignVisible" title="指派处理人" width="440px">
      <div class="mb-4 text-sm text-gray-600">
        变更单
        <span class="font-medium text-gray-800">{{ assignRow?.ecn_number }}</span>
        下
        <span class="font-medium text-orange-600">{{ assignRow?.pending ?? 0 }}</span>
        个待处理事项将一起指派。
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
        候选人为有 ECN 菜单授权的启用用户。只改待处理项，已完成项的「谁做的」不会被覆盖。
      </div>
      <template #footer>
        <ElButton @click="assignVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="assigning" @click="submitAssign">
          确定
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

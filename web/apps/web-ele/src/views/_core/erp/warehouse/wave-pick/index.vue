<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue';

import { useRoute } from 'vue-router';

import { Page } from '@vben/common-ui';
import { Plus, Refresh } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  getSalesOutListApi,
  type SalesOut,
} from '#/api/core/sales';
import { getWarehouseOptionsApi } from '#/api/core/erp-base';
import {
  cancelWavePickApi,
  createWavePickApi,
  getWavePickDetailApi,
  getWavePickListApi,
  pickWaveLineApi,
  pushWaveOrdersApi,
  releaseWavePickApi,
  type WavePick,
  type WavePickListRow,
  type WavePickLine,
} from '#/api/core/wave-pick';
import { requestClient } from '#/api/request';
import { triggerBlobDownload } from '#/api/core/erp-writeoff';

defineOptions({ name: 'ErpWavePick' });

const STATUS_OPTIONS = [
  { label: '草稿', value: 'draft' },
  { label: '已释放', value: 'released' },
  { label: '已完成', value: 'completed' },
  { label: '已取消', value: 'cancelled' },
];

const statusTagType = (status: string) =>
  status === 'released'
    ? 'warning'
    : status === 'completed'
      ? 'success'
      : status === 'cancelled'
        ? 'info'
        : 'primary';

const filters = reactive({ keyword: '', status: '', warehouse_id: '' });
const rows = ref<WavePickListRow[]>([]);
const loading = ref(false);

const warehouses = ref<{ id: string; name: string }[]>([]);

async function loadList() {
  loading.value = true;
  try {
    rows.value = await getWavePickListApi({
      keyword: filters.keyword.trim() || undefined,
      status: filters.status || undefined,
      warehouse_id: filters.warehouse_id || undefined,
    });
  } finally {
    loading.value = false;
  }
}

// ---------- 详情抽屉 ----------

const detailVisible = ref(false);
const detail = ref<null | WavePick>(null);
const detailLoading = ref(false);
const pickingQuantity = ref<Record<string, number>>({});

async function openDetail(row: { id: string }) {
  detailVisible.value = true;
  detailLoading.value = true;
  try {
    detail.value = await getWavePickDetailApi(row.id);
  } finally {
    detailLoading.value = false;
  }
}

async function releaseCurrent() {
  if (!detail.value) return;
  const ok = await ElMessageBox.confirm(
    '释放后拣货员即可开始按行拣货。',
    '释放波次',
    { confirmButtonText: '释放', cancelButtonText: '取消', type: 'warning' },
  ).catch(() => null);
  if (!ok) return;
  detail.value = await releaseWavePickApi(detail.value.id);
  ElMessage.success('已释放');
  await loadList();
}

async function cancelCurrent() {
  if (!detail.value) return;
  const ok = await ElMessageBox.confirm(
    '取消后出库单回到可再入波次状态，已录的拣货进度保留在原波次。',
    '取消波次',
    { confirmButtonText: '取消波次', cancelButtonText: '返回', type: 'warning' },
  ).catch(() => null);
  if (!ok) return;
  detail.value = await cancelWavePickApi(detail.value.id);
  ElMessage.success('已取消');
  await loadList();
}

async function recordPick(line: WavePickLine) {
  if (!detail.value) return;
  const qty = pickingQuantity.value[line.id];
  if (qty == null || qty < 0) {
    ElMessage.warning('请填写实拣数量');
    return;
  }
  detail.value = await pickWaveLineApi(line.id, qty);
  ElMessage.success(`已记录：${line.goods_number}`);
  await loadList();
}

// S64：拣货单导出（按 FEFO 展开批次 + 缺口标记），打印给拣货员
const exporting = ref(false);
async function exportCsv() {
  if (!detail.value || exporting.value) return;
  exporting.value = true;
  try {
    const blob = await requestClient.get<Blob>(
      `/api/core/wave-pick/${detail.value.id}/export`,
      { responseType: 'blob' },
    );
    triggerBlobDownload(blob, `${detail.value.number}-拣货单.csv`);
  } catch {
    ElMessage.error('导出失败');
  } finally {
    exporting.value = false;
  }
}

// S65：把 pending 成员批量推审核（部分成功、逐单回报）
const pushing = ref(false);
async function pushApprove() {
  if (!detail.value || pushing.value) return;
  const ok = await ElMessageBox.confirm(
    '把波次内待审核的出库单批量推到「已审核」（审核即扣库存）。库存不足的单会失败并保留待审核。',
    '批量推审核',
    { confirmButtonText: '推审核', cancelButtonText: '取消', type: 'warning' },
  ).catch(() => null);
  if (!ok) return;
  pushing.value = true;
  try {
    const result = await pushWaveOrdersApi(detail.value.id);
    detail.value = result.wave;
    const lines = [`通过 ${result.pushed}`, `跳过 ${result.skipped}`];
    if (result.failed > 0) {
      lines.push(`失败 ${result.failed}`);
      for (const r of result.results.filter((x) => !x.ok)) {
        lines.push(`${r.number}：${r.message}`);
      }
    }
    if (result.failed > 0) {
      ElMessage.warning(lines.join('；'));
    } else {
      ElMessage.success(lines.join('；'));
    }
    await loadList();
  } finally {
    pushing.value = false;
  }
}

// ---------- 新建波次 ----------

const createVisible = ref(false);
const creating = ref(false);
const createForm = reactive({ warehouse_id: '', remark: '' });
const candidates = ref<SalesOut[]>([]);
const candidatesLoading = ref(false);
const selectedOuts = ref<SalesOut[]>([]);

async function openCreate() {
  Object.assign(createForm, { warehouse_id: '', remark: '' });
  candidates.value = [];
  selectedOuts.value = [];
  createVisible.value = true;
}

async function loadCandidates() {
  candidates.value = [];
  selectedOuts.value = [];
  if (!createForm.warehouse_id) return;
  candidatesLoading.value = true;
  try {
    // 草稿 + 待审核都可能要拣；已审核（扣过库存）的不再是拣货问题
    const merged = await Promise.all(
      ['draft', 'pending'].map((status) =>
        getSalesOutListApi({
          page: 1,
          pageSize: 100,
          status,
          warehouse_id: createForm.warehouse_id,
        }).catch(() => ({ items: [], total: 0 })),
      ),
    );
    candidates.value = merged.flatMap((r) => r.items || []);
  } finally {
    candidatesLoading.value = false;
  }
}

async function submitCreate() {
  if (!createForm.warehouse_id) {
    ElMessage.warning('请选择仓库');
    return;
  }
  if (!selectedOuts.value.length) {
    ElMessage.warning('请勾选要进波次的出库单');
    return;
  }
  creating.value = true;
  try {
    const wave = await createWavePickApi({
      warehouse_id: createForm.warehouse_id,
      sales_out_ids: selectedOuts.value.map((o) => o.id),
      remark: createForm.remark || undefined,
    });
    ElMessage.success(`已创建波次 ${wave.number}（${wave.total_lines} 行）`);
    createVisible.value = false;
    await loadList();
  } catch (e) {
    console.error(e);
  } finally {
    creating.value = false;
  }
}

// S67：待办中心带参直达（?status=released|completed），参数白名单：
// 非法值忽略回落默认，防止 query 注入破坏页面状态
const route = useRoute();
function applyRouteQuery() {
  const status = String(route.query.status ?? '');
  if (STATUS_OPTIONS.some((s) => s.value === status)) {
    filters.status = status;
  }
}

onMounted(async () => {
  applyRouteQuery();
  warehouses.value = await getWarehouseOptionsApi().catch(() => []);
  await loadList();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" class="mb-3">
      <div class="flex flex-wrap items-center gap-2">
        <ElSelect
          v-model="filters.warehouse_id"
          placeholder="全部仓库"
          clearable
          filterable
          class="w-44"
          size="small"
          @change="loadList"
        >
          <ElOption
            v-for="w in warehouses"
            :key="w.id"
            :label="w.name"
            :value="w.id"
          />
        </ElSelect>
        <ElSelect
          v-model="filters.status"
          placeholder="全部状态"
          clearable
          class="w-32"
          size="small"
          @change="loadList"
        >
          <ElOption
            v-for="s in STATUS_OPTIONS"
            :key="s.value"
            :label="s.label"
            :value="s.value"
          />
        </ElSelect>
        <ElInput
          v-model="filters.keyword"
          placeholder="波次编号"
          clearable
          class="w-48"
          size="small"
          @keyup.enter="loadList"
          @clear="loadList"
        />
        <ElButton size="small" type="primary" @click="loadList">查询</ElButton>
        <ElButton
          size="small"
          :icon="Refresh"
          :loading="loading"
          @click="loadList"
        />
        <ElButton size="small" type="primary" :icon="Plus" @click="openCreate">
          新建波次
        </ElButton>
      </div>
    </ElCard>

    <ElTable v-loading="loading" :data="rows" border stripe size="small">
      <ElTableColumn prop="number" label="波次编号" width="150" />
      <ElTableColumn prop="warehouse_name" label="仓库" width="130" />
      <ElTableColumn prop="order_count" label="出库单数" width="90" align="center" />
      <ElTableColumn label="拣货进度" width="120" align="center">
        <template #default="{ row }">
          <span :class="row.picked_lines >= row.total_lines ? 'text-green-600' : ''">
            {{ row.picked_lines }}/{{ row.total_lines }}
          </span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="状态" width="100" align="center">
        <template #default="{ row }">
          <ElTag :type="statusTagType(row.status)" size="small">
            {{ row.status_display || row.status }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="remark" label="备注" min-width="160" show-overflow-tooltip />
      <ElTableColumn label="操作" width="90" align="center" fixed="right">
        <template #default="{ row }">
          <ElButton link type="primary" @click="openDetail(row)">详情</ElButton>
        </template>
      </ElTableColumn>
    </ElTable>

    <ElDialog
      v-model="createVisible"
      title="新建波次拣货"
      width="760px"
      destroy-on-close
    >
      <ElForm label-width="90px">
        <ElFormItem label="仓库" required>
          <ElSelect
            v-model="createForm.warehouse_id"
            filterable
            class="w-64"
            placeholder="选择出库仓库"
            @change="loadCandidates"
          >
            <ElOption
              v-for="w in warehouses"
              :key="w.id"
              :label="w.name"
              :value="w.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="createForm.remark" maxlength="200" />
        </ElFormItem>
      </ElForm>
      <ElTable
        v-loading="candidatesLoading"
        :data="candidates"
        border
        stripe
        size="small"
        max-height="320"
        @selection-change="selectedOuts = $event"
      >
        <ElTableColumn type="selection" width="42" />
        <ElTableColumn prop="number" label="出库单号" width="150" />
        <ElTableColumn prop="client_name" label="客户" min-width="140" show-overflow-tooltip />
        <ElTableColumn prop="total_amount" label="金额" width="110" align="right" />
        <ElTableColumn label="状态" width="90" align="center">
          <template #default="{ row }">
            <ElTag size="small">{{ row.status_display || row.status }}</ElTag>
          </template>
        </ElTableColumn>
      </ElTable>
      <div class="mt-2 text-xs text-gray-500">
        已选 {{ selectedOuts.length }} 张；同一商品跨单会合并成一行拣货任务，批次建议按 FEFO 一次性分配。
      </div>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="creating" @click="submitCreate">
          创建波次
        </ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="detailVisible"
      :title="detail ? `波次 ${detail.number}` : '波次详情'"
      width="880px"
      destroy-on-close
    >
      <template v-if="detail">
        <div class="mb-3 flex flex-wrap items-center gap-3 text-sm">
          <ElTag :type="statusTagType(detail.status)">
            {{ detail.status_display }}
          </ElTag>
          <span>仓库：{{ detail.warehouse_name }}</span>
          <span>出库单：{{ detail.order_count }} 张</span>
          <span>
            拣货进度：
            <b
              :class="
                detail.picked_lines >= detail.total_lines
                  ? 'text-green-600'
                  : 'text-orange-600'
              "
            >
              {{ detail.picked_lines }}/{{ detail.total_lines }}
            </b>
          </span>
          <ElButton
            size="small"
            :loading="exporting"
            @click="exportCsv"
          >
            导出拣货单
          </ElButton>
          <template v-if="detail.status === 'draft'">
            <ElButton size="small" type="primary" @click="releaseCurrent">
              释放波次
            </ElButton>
          </template>
          <template
            v-if="detail.status === 'released' || detail.status === 'completed'"
          >
            <ElButton
              size="small"
              type="primary"
              :loading="pushing"
              @click="pushApprove"
            >
              推审核
            </ElButton>
          </template>
          <template v-if="detail.status === 'draft' || detail.status === 'released'">
            <ElButton size="small" type="danger" @click="cancelCurrent">
              取消波次
            </ElButton>
          </template>
        </div>

        <div class="mb-1 text-xs font-medium text-gray-500">
          拣货行（按建议库位编码走货；未分位排后）
        </div>
        <ElTable :data="detail.lines" border stripe size="small" max-height="300">
          <ElTableColumn label="建议库位" width="120">
            <template #default="{ row }">
              <span v-if="row.primary_location_code" class="font-medium">
                {{ row.primary_location_code }}
                <span
                  v-if="(row.locations?.length || 0) > 1"
                  class="ml-1 text-xs text-gray-400"
                >
                  +{{ (row.locations?.length || 1) - 1 }}
                </span>
              </span>
              <span v-else class="text-gray-400">未分位</span>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="goods_number" label="商品编号" width="120" />
          <ElTableColumn prop="goods_name" label="商品名称" min-width="140" show-overflow-tooltip />
          <ElTableColumn prop="unit_name" label="单位" width="60" align="center" />
          <ElTableColumn prop="quantity" label="需求数量" width="90" align="right" />
          <ElTableColumn label="批次建议（FEFO）" min-width="220">
            <template #default="{ row }">
              <template v-if="row.batch_suggestions.length">
                <ElTag
                  v-for="s in row.batch_suggestions"
                  :key="s.batch_id"
                  size="small"
                  class="mr-1"
                >
                  {{ s.batch_number }} × {{ s.quantity }}
                  <template v-if="s.expiration_date">
                    （{{ s.expiration_date.slice(0, 10) }}）
                  </template>
                </ElTag>
                <div
                  v-if="Number(row.shortfall) > 0"
                  class="mt-1 text-xs text-red-500"
                >
                  缺口 {{ row.shortfall }}：库存不足，审核该单时会拦截
                </div>
              </template>
              <span v-else class="text-gray-400">非批次商品</span>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="picked_quantity" label="实拣" width="80" align="right" />
          <ElTableColumn v-if="detail.status === 'released'" label="记录拣货" width="170">
            <template #default="{ row }">
              <div class="flex items-center gap-1">
                <ElInputNumber
                  v-model="pickingQuantity[row.id]"
                  size="small"
                  :min="0"
                  :max="Number(row.quantity)"
                  controls-position="right"
                  style="width: 110px"
                />
                <ElButton
                  size="small"
                  type="primary"
                  link
                  @click="recordPick(row)"
                >
                  记录
                </ElButton>
              </div>
            </template>
          </ElTableColumn>
        </ElTable>

        <div class="mb-1 mt-4 text-xs font-medium text-gray-500">波次成员出库单</div>
        <ElTable :data="detail.orders" border stripe size="small" max-height="220">
          <ElTableColumn prop="number" label="出库单号" width="150" />
          <ElTableColumn prop="client_name" label="客户" min-width="140" show-overflow-tooltip />
          <ElTableColumn prop="total_amount" label="金额" width="110" align="right" />
          <ElTableColumn label="出库单状态" width="110" align="center">
            <template #default="{ row }">
              <ElTag size="small">{{ row.status_display || row.status }}</ElTag>
            </template>
          </ElTableColumn>
        </ElTable>
        <div class="mt-2 text-xs text-gray-400">
          波次不扣库存：出库单仍按原流程审核，审核时才扣减库存与批次。建议库位取自库位存量，按编码排序便于走货（非最优路径算法）。
        </div>
      </template>
    </ElDialog>
  </Page>
</template>

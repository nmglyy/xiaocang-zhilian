<script lang="ts" setup>
import type {
  CrmBoardStage,
  CrmOpportunity,
  CrmOpportunityCreateInput,
  CrmStage,
  CrmStageCreateInput,
} from '#/api/core/crm';

import { computed, onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';
import { Plus, Search } from '@vben/icons';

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
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTabPane,
  ElTabs,
  ElTag,
} from 'element-plus';

import {
  createCrmOpportunityApi,
  getCrmOpportunityBoardApi,
  getCrmOpportunityDetailApi,
  getCrmOpportunityListApi,
  getCrmStageListApi,
  loseCrmOpportunityApi,
  getCrmLostReasonListApi,
  moveCrmOpportunityApi,
  getCrmCreditAlertApi,
  updateCrmOpportunityApi,
  updateCrmStageApi,
  winCrmOpportunityApi,
} from '#/api/core/crm';

import CrmClientSelect from '../components/crm-client-select.vue';
import CrmDetailDrawer from '../components/crm-detail-drawer.vue';

defineOptions({ name: 'CrmOpportunity' });

const router = useRouter();

const detailVisible = ref(false);
const detailRecord = ref<CrmOpportunity | null>(null);

const STATUS_LABELS: Record<string, string> = {
  open: '进行中',
  won: '赢单',
  lost: '输单',
};

const viewMode = ref<'list' | 'board'>('list');
const list = ref<CrmOpportunity[]>([]);
const boardStages = ref<CrmBoardStage[]>([]);
const stages = ref<CrmStage[]>([]);
const loading = ref(false);
const boardLoading = ref(false);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);
const keyword = ref('');
const statusFilter = ref<string>('open');

const createVisible = ref(false);
const moveVisible = ref(false);
const stageVisible = ref(false);
const saving = ref(false);
const stageSaving = ref(false);
const movingOpp = ref<CrmOpportunity | null>(null);
const moveStageId = ref<string>();
const moveAmount = ref(0);
const moveNextFollow = ref('');
const form = reactive<CrmOpportunityCreateInput>({
  name: '',
  client_id: '',
  stage_id: undefined,
  amount: 0,
  remark: '',
});

const stageDrafts = ref<
  Array<{
    id: string;
    code: string;
    name: string;
    win_rate: number;
    is_won: boolean;
    is_lost: boolean;
    is_active: boolean;
    require_amount: boolean;
    require_next_follow: boolean;
    min_amount: number | null;
    sort: number;
  }>
>([]);

const moveTargetStage = computed(() =>
  stages.value.find((s) => s.id === moveStageId.value),
);

const moveGateHints = computed(() => {
  const s = moveTargetStage.value;
  if (!s) return [] as string[];
  const hints: string[] = [];
  if (s.require_amount) hints.push('需填写预计金额');
  if (s.min_amount != null && Number(s.min_amount) > 0) {
    hints.push(`金额 ≥ ${s.min_amount}`);
  }
  if (s.require_next_follow) hints.push('需设置下次跟进时间');
  return hints;
});

async function fetchList() {
  try {
    loading.value = true;
    const res = await getCrmOpportunityListApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      keyword: keyword.value.trim() || undefined,
      status: statusFilter.value,
    });
    list.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载商机失败');
  } finally {
    loading.value = false;
  }
}

async function fetchBoard() {
  try {
    boardLoading.value = true;
    const res = await getCrmOpportunityBoardApi();
    boardStages.value = res?.stages || (res as any)?.data?.stages || [];
  } catch {
    boardStages.value = [];
    ElMessage.error('加载看板失败');
  } finally {
    boardLoading.value = false;
  }
}

async function fetchStages() {
  try {
    stages.value = (await getCrmStageListApi()) || [];
  } catch {
    stages.value = [];
  }
}

function openCreate() {
  Object.assign(form, {
    name: '',
    client_id: '',
    stage_id: stages.value.find((s) => !s.is_won && !s.is_lost)?.id,
    amount: 0,
    remark: '',
  });
  createVisible.value = true;
}

async function handleCreate() {
  if (!form.name.trim() || !form.client_id) {
    ElMessage.warning('请填写商机名称并选择客户');
    return;
  }
  try {
    saving.value = true;
    await createCrmOpportunityApi({
      ...form,
      name: form.name.trim(),
      client_id: form.client_id,
    });
    ElMessage.success('创建成功');
    createVisible.value = false;
    await refresh();
  } catch {
    ElMessage.error('创建失败');
  } finally {
    saving.value = false;
  }
}

function openMove(row: CrmOpportunity) {
  const openStages = stages.value.filter((s) => !s.is_won && !s.is_lost && s.is_active);
  if (!openStages.length) {
    ElMessage.warning('暂无可用阶段');
    return;
  }
  movingOpp.value = row;
  moveStageId.value = openStages.find((s) => s.id !== row.stage_id)?.id || openStages[0]?.id;
  moveAmount.value = Number(row.amount || 0);
  moveNextFollow.value = row.next_follow_at
    ? String(row.next_follow_at).replace(' ', 'T').slice(0, 19)
    : '';
  moveVisible.value = true;
}

function openDetail(row: CrmOpportunity) {
  detailRecord.value = row;
  detailVisible.value = true;
}

async function openBoardDetail(item: { id: string }) {
  try {
    detailRecord.value = await getCrmOpportunityDetailApi(item.id);
    detailVisible.value = true;
  } catch {
    ElMessage.error('加载商机详情失败');
  }
}

async function handleMove() {
  if (!movingOpp.value || !moveStageId.value) {
    ElMessage.warning('请选择目标阶段');
    return;
  }
  const target = moveTargetStage.value;
  if (target?.require_amount && Number(moveAmount.value || 0) <= 0) {
    ElMessage.warning(`进入「${target.name}」需填写预计金额`);
    return;
  }
  if (
    target?.min_amount != null &&
    Number(moveAmount.value || 0) < Number(target.min_amount)
  ) {
    ElMessage.warning(`进入「${target.name}」金额需 ≥ ${target.min_amount}`);
    return;
  }
  if (target?.require_next_follow && !moveNextFollow.value.trim()) {
    ElMessage.warning(`进入「${target.name}」需设置下次跟进时间`);
    return;
  }
  try {
    saving.value = true;
    const opp = movingOpp.value;
    if (opp.client_id) {
      try {
        const alert = await getCrmCreditAlertApi(String(opp.client_id));
        if (alert?.over_credit && alert.message) {
          await ElMessageBox.confirm(`${alert.message}\n仍要推进阶段吗？`, '信用预警', {
            type: 'warning',
            confirmButtonText: '继续推进',
            cancelButtonText: '取消',
          });
        }
      } catch (e: any) {
        if (e === 'cancel' || e?.action === 'cancel') return;
      }
    }
    await updateCrmOpportunityApi(opp.id, {
      name: opp.name,
      client_id: String(opp.client_id || ''),
      stage_id: opp.stage_id || undefined,
      amount: Number(moveAmount.value || 0),
      remark: opp.remark || undefined,
      next_follow_at: moveNextFollow.value.trim() || undefined,
    });
    await moveCrmOpportunityApi(opp.id, moveStageId.value);
    ElMessage.success('已推进');
    moveVisible.value = false;
    await refresh();
  } catch (e: any) {
    ElMessage.error(e?.message || '推进失败（请检查阶段门槛）');
  } finally {
    saving.value = false;
  }
}

function openStageConfig() {
  stageDrafts.value = stages.value.map((s) => ({
    id: s.id,
    code: s.code,
    name: s.name,
    win_rate: Number(s.win_rate || 0),
    is_won: !!s.is_won,
    is_lost: !!s.is_lost,
    is_active: s.is_active !== false,
    require_amount: !!s.require_amount,
    require_next_follow: !!s.require_next_follow,
    min_amount: s.min_amount == null || s.min_amount === '' ? null : Number(s.min_amount),
    sort: Number(s.sort || 0),
  }));
  stageVisible.value = true;
}

async function handleSaveStages() {
  try {
    stageSaving.value = true;
    for (const row of stageDrafts.value) {
      const payload: CrmStageCreateInput = {
        code: row.code,
        name: row.name,
        win_rate: row.win_rate,
        is_won: row.is_won,
        is_lost: row.is_lost,
        is_active: row.is_active,
        require_amount: row.require_amount,
        require_next_follow: row.require_next_follow,
        min_amount: row.min_amount,
        sort: row.sort,
      };
      await updateCrmStageApi(row.id, payload);
    }
    ElMessage.success('阶段门槛已保存');
    stageVisible.value = false;
    await fetchStages();
    if (viewMode.value === 'board') await fetchBoard();
  } catch {
    ElMessage.error('保存阶段配置失败');
  } finally {
    stageSaving.value = false;
  }
}

async function handleWin(row: CrmOpportunity) {
  try {
    if (row.client_id) {
      try {
        const alert = await getCrmCreditAlertApi(String(row.client_id));
        if (alert?.over_credit && alert.message) {
          await ElMessageBox.confirm(`${alert.message}\n仍要标记赢单吗？`, '信用预警', {
            type: 'warning',
            confirmButtonText: '继续赢单',
            cancelButtonText: '取消',
          });
        } else {
          await ElMessageBox.confirm(`确认将商机「${row.name}」标记为赢单？`, '赢单确认', {
            type: 'success',
            confirmButtonText: '确定',
            cancelButtonText: '取消',
          });
        }
      } catch (e: any) {
        if (e === 'cancel' || e?.action === 'cancel') return;
        await ElMessageBox.confirm(`确认将商机「${row.name}」标记为赢单？`, '赢单确认', {
          type: 'success',
          confirmButtonText: '确定',
          cancelButtonText: '取消',
        });
      }
    } else {
      await ElMessageBox.confirm(`确认将商机「${row.name}」标记为赢单？`, '赢单确认', {
        type: 'success',
        confirmButtonText: '确定',
        cancelButtonText: '取消',
      });
    }
    await winCrmOpportunityApi(row.id, {});
    ElMessage.success('赢单成功');
    await refresh();
  } catch {
    // cancel
  }
}

const loseVisible = ref(false);
const loseRow = ref<CrmOpportunity | null>(null);
const lostReasons = ref<Array<{ code: string; name: string }>>([]);
const loseForm = reactive({ code: '', note: '' });

async function handleLose(row: CrmOpportunity) {
  loseRow.value = row;
  loseForm.code = '';
  loseForm.note = '';
  loseVisible.value = true;
  if (!lostReasons.value.length) {
    try {
      lostReasons.value = (await getCrmLostReasonListApi()) || [];
    } catch {
      lostReasons.value = [];
    }
  }
}

async function confirmLose() {
  if (!loseRow.value) return;
  if (!loseForm.code && !loseForm.note.trim()) {
    ElMessage.warning('请选择或填写输单原因');
    return;
  }
  try {
    saving.value = true;
    await loseCrmOpportunityApi(loseRow.value.id, {
      lost_reason_code: loseForm.code || undefined,
      lost_reason: loseForm.note.trim() || undefined,
    });
    ElMessage.success('已标记输单');
    loseVisible.value = false;
    await refresh();
  } catch {
    ElMessage.error('输单失败');
  } finally {
    saving.value = false;
  }
}

async function refresh() {
  if (viewMode.value === 'list') {
    await fetchList();
  } else {
    await fetchBoard();
  }
}

function handleViewChange(mode: string | number) {
  viewMode.value = mode as 'list' | 'board';
  refresh();
}

function handleSearch() {
  currentPage.value = 1;
  fetchList();
}

function handlePageChange(page: number) {
  currentPage.value = page;
  fetchList();
}

function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchList();
}

function statusType(status: string) {
  if (status === 'won') return 'success';
  if (status === 'lost') return 'danger';
  return 'primary';
}

function gateLabel(row: {
  require_amount?: boolean;
  require_next_follow?: boolean;
  min_amount?: number | null;
}) {
  const parts: string[] = [];
  if (row.require_amount) parts.push('金额');
  if (row.min_amount != null && Number(row.min_amount) > 0) parts.push(`≥${row.min_amount}`);
  if (row.require_next_follow) parts.push('下次跟进');
  return parts.length ? parts.join(' / ') : '无';
}

onMounted(async () => {
  await fetchStages();
  await fetchList();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElTabs v-model="viewMode" @tab-change="handleViewChange">
          <ElTabPane label="列表" name="list" />
          <ElTabPane label="看板" name="board" />
        </ElTabs>
      </div>

      <div class="mb-4 flex flex-wrap items-center gap-3">
        <template v-if="viewMode === 'list'">
          <ElSelect
            v-model="statusFilter"
            clearable
            placeholder="状态"
            style="width: 120px"
            @change="handleSearch"
          >
            <ElOption
              v-for="(label, value) in STATUS_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </ElSelect>
          <ElInput
            v-model="keyword"
            clearable
            placeholder="商机 / 客户名"
            style="width: 220px"
            :prefix-icon="Search"
            @keyup.enter="handleSearch"
          />
          <ElButton type="primary" @click="handleSearch">查询</ElButton>
        </template>
        <ElButton v-else type="primary" @click="fetchBoard">刷新看板</ElButton>
        <ElButton :icon="Plus" type="primary" @click="openCreate">新建商机</ElButton>
        <ElButton @click="openStageConfig">阶段门槛</ElButton>
      </div>

      <template v-if="viewMode === 'list'">
        <ElTable v-loading="loading" :data="list" stripe style="width: 100%">
          <ElTableColumn type="index" label="序号" width="60" />
          <ElTableColumn prop="name" label="商机名称" min-width="150">
            <template #default="{ row }">
              <ElButton link type="primary" @click="openDetail(row)">
                {{ row.name }}
              </ElButton>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="client_name" label="客户" min-width="120" />
          <ElTableColumn prop="stage_name" label="阶段" width="110" />
          <ElTableColumn prop="amount" label="金额" width="110" align="right" />
          <ElTableColumn prop="win_rate" label="赢单率%" width="90" align="right" />
          <ElTableColumn label="状态" width="90" align="center">
            <template #default="{ row }">
              <ElTag :type="statusType(row.status)">
                {{ STATUS_LABELS[row.status] || row.status }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="owner_name" label="负责人" min-width="100" />
          <ElTableColumn label="操作" fixed="right" width="240" align="center">
            <template #default="{ row }">
              <ElButton link type="primary" @click="openDetail(row)">详情</ElButton>
              <template v-if="row.status === 'open'">
                <ElButton link type="primary" @click="openMove(row)">推进</ElButton>
                <ElButton
                  link
                  type="primary"
                  @click="
                    router.push({
                      path: '/crm/quote',
                      query: { opportunity_id: row.id, client_id: row.client_id || '' },
                    })
                  "
                >
                  报价
                </ElButton>
                <ElButton link type="success" @click="handleWin(row)">赢单</ElButton>
                <ElButton link type="danger" @click="handleLose(row)">输单</ElButton>
              </template>
            </template>
          </ElTableColumn>
        </ElTable>

        <div class="mt-4 flex justify-end">
          <el-pagination
            :current-page="currentPage"
            :page-size="pageSize"
            :page-sizes="[10, 20, 50, 100]"
            :total="total"
            background
            layout="total, sizes, prev, pager, next, jumper"
            @current-change="handlePageChange"
            @size-change="handleSizeChange"
          />
        </div>
      </template>

      <div v-else v-loading="boardLoading" class="flex gap-3 overflow-x-auto pb-2">
        <ElCard
          v-for="stage in boardStages"
          :key="stage.id"
          shadow="hover"
          class="min-w-[260px] w-[260px] shrink-0"
        >
          <template #header>
            <div class="flex items-center justify-between">
              <span class="font-medium">{{ stage.name }}</span>
              <ElTag size="small">{{ stage.items?.length || 0 }}</ElTag>
            </div>
          </template>
          <div
            v-for="item in stage.items"
            :key="item.id"
            class="mb-2 cursor-pointer rounded border border-gray-100 p-3 last:mb-0 hover:border-blue-200 hover:bg-blue-50/40"
            @click="openBoardDetail(item)"
          >
            <div class="mb-1 font-medium">{{ item.name }}</div>
            <div class="text-sm text-gray-500">{{ item.client_name || '-' }}</div>
            <div class="mt-1 flex justify-between text-sm">
              <span>¥{{ item.amount }}</span>
              <span>{{ item.owner_name || '-' }}</span>
            </div>
          </div>
          <div v-if="!stage.items?.length" class="py-6 text-center text-sm text-gray-400">
            暂无商机
          </div>
        </ElCard>
      </div>
    </ElCard>

    <ElDialog v-model="createVisible" title="新建商机" width="520px" destroy-on-close>
      <ElForm label-width="100px">
        <ElFormItem label="商机名称" required>
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="客户" required>
          <CrmClientSelect v-model="form.client_id" />
        </ElFormItem>
        <ElFormItem label="阶段">
          <ElSelect v-model="form.stage_id" clearable style="width: 100%">
            <ElOption
              v-for="s in stages.filter((x) => !x.is_won && !x.is_lost)"
              :key="s.id"
              :label="s.name"
              :value="s.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="预计金额">
          <ElInputNumber v-model="form.amount" :min="0" :precision="2" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleCreate">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="moveVisible" title="推进商机阶段" width="480px" destroy-on-close>
      <ElForm label-width="100px">
        <ElFormItem label="目标阶段" required>
          <ElSelect v-model="moveStageId" style="width: 100%">
            <ElOption
              v-for="s in stages.filter((x) => !x.is_won && !x.is_lost && x.is_active)"
              :key="s.id"
              :label="`${s.name}${gateLabel(s) !== '无' ? `（${gateLabel(s)}）` : ''}`"
              :value="s.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="moveGateHints.length" label="门槛">
          <div class="text-sm text-amber-600">{{ moveGateHints.join('；') }}</div>
        </ElFormItem>
        <ElFormItem label="预计金额">
          <ElInputNumber v-model="moveAmount" :min="0" :precision="2" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="下次跟进">
          <ElInput v-model="moveNextFollow" placeholder="YYYY-MM-DDTHH:mm:ss" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="moveVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleMove">确认</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="stageVisible" title="商机阶段门槛配置" width="920px" destroy-on-close>
      <div class="mb-3 text-sm text-gray-500">
        推进到某阶段时，若开启门槛则校验金额 / 最低金额 / 下次跟进时间。赢单、输单阶段一般无需门槛。
      </div>
      <ElTable :data="stageDrafts" size="small" border max-height="460">
        <ElTableColumn prop="name" label="阶段" min-width="110" />
        <ElTableColumn prop="code" label="编码" width="100" />
        <ElTableColumn label="排序" width="90">
          <template #default="{ row }">
            <ElInputNumber v-model="row.sort" :step="1" controls-position="right" class="!w-full" />
          </template>
        </ElTableColumn>
        <ElTableColumn label="赢单率%" width="100">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.win_rate"
              :min="0"
              :max="100"
              :precision="0"
              controls-position="right"
              class="!w-full"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="启用" width="70" align="center">
          <template #default="{ row }">
            <ElSwitch v-model="row.is_active" />
          </template>
        </ElTableColumn>
        <ElTableColumn label="需金额" width="80" align="center">
          <template #default="{ row }">
            <ElSwitch v-model="row.require_amount" :disabled="row.is_won || row.is_lost" />
          </template>
        </ElTableColumn>
        <ElTableColumn label="最低金额" width="120">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.min_amount"
              :min="0"
              :precision="2"
              :disabled="row.is_won || row.is_lost"
              controls-position="right"
              class="!w-full"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="需下次跟进" width="100" align="center">
          <template #default="{ row }">
            <ElSwitch v-model="row.require_next_follow" :disabled="row.is_won || row.is_lost" />
          </template>
        </ElTableColumn>
        <ElTableColumn label="标记" width="100" align="center">
          <template #default="{ row }">
            <ElTag v-if="row.is_won" type="success" size="small">赢单</ElTag>
            <ElTag v-else-if="row.is_lost" type="danger" size="small">输单</ElTag>
            <span v-else class="text-gray-400">过程</span>
          </template>
        </ElTableColumn>
      </ElTable>
      <template #footer>
        <ElButton @click="stageVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="stageSaving" @click="handleSaveStages">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="loseVisible" title="输单原因" width="420px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="原因">
          <ElSelect v-model="loseForm.code" clearable placeholder="选择原因" style="width: 100%">
            <ElOption
              v-for="item in lostReasons"
              :key="item.code"
              :label="item.name"
              :value="item.code"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="补充说明">
          <ElInput v-model="loseForm.note" type="textarea" :rows="3" placeholder="可选" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="loseVisible = false">取消</ElButton>
        <ElButton type="danger" :loading="saving" @click="confirmLose">确认输单</ElButton>
      </template>
    </ElDialog>

    <CrmDetailDrawer
      v-model="detailVisible"
      entity-type="opportunity"
      :record="detailRecord"
      @refreshed="refresh"
    />
  </Page>
</template>

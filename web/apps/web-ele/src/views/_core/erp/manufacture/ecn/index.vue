<script lang="ts" setup>
import { computed, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElAlert,
  ElButton,
  ElDialog,
  ElDrawer,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElProgress,
  ElRadio,
  ElRadioGroup,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getBomListApi } from '#/api/core/erp-manufacture';
import { getBusinessProjectsAllApi } from '#/api/core/erp-project';
import { getAllGoodsApi } from '#/api/core/goods';
import { requestClient } from '#/api/request';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpEcn' });

interface EcnOrder {
  id: string;
  number: string;
  stage: string;
  stage_display?: string;
  product_id?: string;
  product_number?: string;
  from_bom_id?: string;
  from_bom_number?: string;
  from_bom_version?: string;
  to_bom_id?: string;
  to_bom_number?: string;
  to_bom_version?: string;
  project_id?: string;
  project_code?: string;
  project_name?: string;
  effective_date?: string;
  switch_strategy?: string;
  status: string;
  status_display?: string;
  reason: string;
  reject_reason?: string;
}

const visible = ref(false);
const promoteVisible = ref(false);
const impactVisible = ref(false);
const promoteRow = ref<EcnOrder | null>(null);
const impact = ref<any>(null);

interface EcnExecItem {
  id: string;
  category: string;
  category_display?: string;
  title: string;
  detail?: string;
  qty?: null | number;
  status: string;
  status_display?: string;
  handler?: string;
  done_at?: string;
  remark?: string;
  ref_number?: string;
}

const CATEGORY_ORDER = ['wo', 'material', 'product', 'doc', 'manual'];

const execVisible = ref(false);
const execLoading = ref(false);
const execRow = ref<EcnOrder | null>(null);
const execItems = ref<EcnExecItem[]>([]);
const execProgress = ref({
  total: 0,
  pending: 0,
  done: 0,
  na: 0,
  is_complete: false,
});

const execGroups = computed(() => {
  const groups: { key: string; label: string; items: EcnExecItem[] }[] = [];
  for (const key of CATEGORY_ORDER) {
    const items = execItems.value.filter((item) => item.category === key);
    if (items.length) {
      groups.push({
        key,
        label: items[0]?.category_display || key,
        items,
      });
    }
  }
  return groups;
});

const execPercent = computed(() => {
  const total = execProgress.value.total || 0;
  if (!total) return 0;
  const handled = execProgress.value.done + execProgress.value.na;
  return Math.round((handled / total) * 100);
});

async function loadExec() {
  if (!execRow.value) return;
  execLoading.value = true;
  try {
    const data: any = await requestClient.get(
      `/api/core/ecn/${execRow.value.id}/exec-checklist`,
    );
    execItems.value = data.items || [];
    if (data.progress) execProgress.value = data.progress;
  } finally {
    execLoading.value = false;
  }
}

async function openExec(row: EcnOrder) {
  execRow.value = row;
  execVisible.value = true;
  await loadExec();
}

async function generateExec() {
  if (!execRow.value) return;
  const data: any = await requestClient.post(
    `/api/core/ecn/${execRow.value.id}/exec-checklist/generate`,
  );
  execItems.value = data.items || [];
  if (data.progress) execProgress.value = data.progress;
  ElMessage.success(
    data.created ? `已生成 ${data.created} 项执行清单` : '清单已是最新，无新增项',
  );
}

async function setExecStatus(item: EcnExecItem, status: string) {
  await requestClient.put(`/api/core/ecn/exec-item/${item.id}`, { status });
  await loadExec();
}
const bomOptions = ref<{ label: string; value: string; product_id: string }[]>(
  [],
);
const goodsOptions = ref<{ label: string; value: string }[]>([]);
const projectOptions = ref<{ label: string; value: string }[]>([]);

const form = reactive({
  stage: 'ecr' as 'ecr' | 'ecn',
  product_id: '',
  from_bom_id: '',
  to_bom_id: '',
  project_id: '',
  switch_strategy: 'natural',
  reason: '',
  remark: '',
});

const promoteForm = reactive({
  from_bom_id: '',
  to_bom_id: '',
  switch_strategy: 'natural',
});

const filteredBoms = computed(() => {
  if (!form.product_id) return bomOptions.value;
  return bomOptions.value.filter((b) => b.product_id === form.product_id);
});

async function fetchList(params: any) {
  const list =
    (await requestClient.get<EcnOrder[]>('/api/core/ecn', {
      params: {
        stage: params.form?.stage || undefined,
        status: params.form?.status || undefined,
      },
    })) || [];
  const number = (params.form?.number || '').trim().toLowerCase();
  const rows = number
    ? list.filter((r) => String(r.number || '').toLowerCase().includes(number))
    : list;
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '单号', width: 130 },
      {
        key: 'stage',
        title: '阶段',
        width: 80,
        align: 'center',
        slots: { default: 'cell-stage' },
      },
      { key: 'product_number', title: '产品', width: 120 },
      {
        key: 'from_bom',
        title: '旧版',
        minWidth: 120,
        slots: { default: 'cell-from_bom' },
      },
      {
        key: 'to_bom',
        title: '新版',
        minWidth: 120,
        slots: { default: 'cell-to_bom' },
      },
      {
        key: 'project',
        title: '项目',
        minWidth: 120,
        slots: { default: 'cell-project' },
      },
      { key: 'reason', title: '原因', minWidth: 140 },
      {
        key: 'status',
        title: '状态',
        width: 100,
        align: 'center',
        slots: { default: 'cell-status' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 280,
        fixed: true,
        align: 'center',
        slots: { default: 'cell-actions' },
      },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    proxyConfig: {
      autoLoad: true,
      ajax: { query: fetchList },
    },
    pagerConfig: { enabled: true, pageSize: 20 },
    toolbarConfig: {
      search: true,
      refresh: true,
      zoom: true,
      custom: true,
    },
  },
  formOptions: {
    schema: [
      {
        fieldName: 'number',
        label: '单号',
        component: 'Input',
        componentProps: { placeholder: '单号', clearable: true },
      },
      {
        fieldName: 'stage',
        label: '阶段',
        component: 'Select',
        componentProps: {
          clearable: true,
          options: [
            { label: 'ECR', value: 'ecr' },
            { label: 'ECN', value: 'ecn' },
          ],
        },
      },
      {
        fieldName: 'status',
        label: '状态',
        component: 'Select',
        componentProps: {
          clearable: true,
          options: [
            { label: '草稿', value: 'draft' },
            { label: '已提交', value: 'submitted' },
            { label: '已批准', value: 'approved' },
            { label: '已驳回', value: 'rejected' },
            { label: '已生效', value: 'posted' },
            { label: '作废', value: 'void' },
          ],
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

function statusType(s: string) {
  if (s === 'posted' || s === 'approved') return 'success';
  if (s === 'submitted') return 'warning';
  if (s === 'rejected' || s === 'void') return 'info';
  return '';
}

function openCreate() {
  Object.assign(form, {
    stage: 'ecr',
    product_id: '',
    from_bom_id: '',
    to_bom_id: '',
    project_id: '',
    switch_strategy: 'natural',
    reason: '',
    remark: '',
  });
  visible.value = true;
}

async function submit() {
  if (!form.reason) {
    ElMessage.warning('请填写变更原因');
    return;
  }
  if (form.stage === 'ecn') {
    if (!form.from_bom_id || !form.to_bom_id) {
      ElMessage.warning('ECN 须选择旧/新 BOM');
      return;
    }
    if (form.from_bom_id === form.to_bom_id) {
      ElMessage.warning('新旧 BOM 不能相同');
      return;
    }
  } else if (!form.product_id && !form.from_bom_id) {
    ElMessage.warning('ECR 请选择产品或旧版 BOM');
    return;
  }
  try {
    await requestClient.post('/api/core/ecn', {
      stage: form.stage,
      product_id: form.product_id || undefined,
      from_bom_id: form.from_bom_id || undefined,
      to_bom_id: form.to_bom_id || undefined,
      project_id: form.project_id || undefined,
      switch_strategy: form.switch_strategy,
      reason: form.reason,
      remark: form.remark || undefined,
    });
    ElMessage.success('已创建');
    visible.value = false;
    gridApi.reload();
  } catch (e) {
    console.error(e);
  }
}

async function showImpact(row: EcnOrder) {
  impact.value = await requestClient.get(`/api/core/ecn/${row.id}/impact`);
  impactVisible.value = true;
}

async function submitEcr(row: EcnOrder) {
  await requestClient.post(`/api/core/ecn/${row.id}/submit`);
  ElMessage.success('已提交');
  gridApi.reload();
}

async function approveEcr(row: EcnOrder) {
  await requestClient.post(`/api/core/ecn/${row.id}/approve`);
  ElMessage.success('已批准');
  gridApi.reload();
}

async function rejectEcr(row: EcnOrder) {
  const { value } = await ElMessageBox.prompt('驳回原因（可选）', '驳回 ECR', {
    confirmButtonText: '驳回',
    cancelButtonText: '取消',
  }).catch(() => ({ value: null }));
  if (value === null) return;
  await requestClient.post(`/api/core/ecn/${row.id}/reject`, {
    reason: value || undefined,
  });
  ElMessage.success('已驳回');
  gridApi.reload();
}

function openPromote(row: EcnOrder) {
  promoteRow.value = row;
  Object.assign(promoteForm, {
    from_bom_id: row.from_bom_id || '',
    to_bom_id: row.to_bom_id || '',
    switch_strategy: row.switch_strategy || 'natural',
  });
  promoteVisible.value = true;
}

async function doPromote() {
  if (!promoteRow.value) return;
  if (!promoteForm.from_bom_id || !promoteForm.to_bom_id) {
    ElMessage.warning('请选择新旧 BOM');
    return;
  }
  await requestClient.post(`/api/core/ecn/${promoteRow.value.id}/to-ecn`, {
    ...promoteForm,
  });
  ElMessage.success('已转为 ECN 草稿');
  promoteVisible.value = false;
  gridApi.reload();
}

async function postEcn(row: EcnOrder) {
  const data = await requestClient.get(`/api/core/ecn/${row.id}/impact`);
  const hints = (data?.hints || []).join('\n');
  try {
    await ElMessageBox.confirm(
      `${hints}\n\n确认生效？新版启用、旧版冻结，在制工单不自动切换。`,
      'ECN 影响面确认',
      { type: 'warning', confirmButtonText: '确认生效' },
    );
  } catch {
    return;
  }
  try {
    await requestClient.post(`/api/core/ecn/${row.id}/post`);
    ElMessage.success('已生效');
    gridApi.reload();
  } catch (e) {
    console.error(e);
  }
}

async function voidRow(row: EcnOrder) {
  await requestClient.post(`/api/core/ecn/${row.id}/void`, {});
  ElMessage.success('已作废');
  gridApi.reload();
}

onMounted(async () => {
  const boms = await getBomListApi({ page: 1, size: 500 }).catch(() => []);
  bomOptions.value = (boms || []).map((b: any) => ({
    label:
      `${b.number} / ${b.version} · ${b.product_number || ''} ${b.product_name || ''}`.trim(),
    value: b.id,
    product_id: b.product_id,
  }));
  const goods = (await getAllGoodsApi().catch(() => [])) || [];
  goodsOptions.value = goods.map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
  const projects = (await getBusinessProjectsAllApi().catch(() => [])) || [];
  projectOptions.value = (projects as any[]).map((p) => ({
    label: `${p.code || ''} ${p.name || ''}`.trim(),
    value: p.id,
  }));
});
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建</ElButton>
      </template>
      <template #cell-stage="{ row }">
        <ElTag :type="row.stage === 'ecr' ? 'warning' : 'primary'" size="small">
          {{ row.stage_display || row.stage }}
        </ElTag>
      </template>
      <template #cell-from_bom="{ row }">
        <span v-if="row.from_bom_number">
          {{ row.from_bom_number }} / {{ row.from_bom_version }}
        </span>
        <span v-else class="text-muted">—</span>
      </template>
      <template #cell-to_bom="{ row }">
        <span v-if="row.to_bom_number">
          {{ row.to_bom_number }} / {{ row.to_bom_version }}
        </span>
        <span v-else class="text-muted">—</span>
      </template>
      <template #cell-project="{ row }">
        <span v-if="row.project_name">{{ row.project_code }} {{ row.project_name }}</span>
        <span v-else class="text-muted">—</span>
      </template>
      <template #cell-status="{ row }">
        <ElTag :type="statusType(row.status)" size="small">
          {{ row.status_display || row.status }}
        </ElTag>
      </template>
      <template #cell-actions="{ row }">
        <ElButton link type="info" @click="showImpact(row)">影响面</ElButton>
        <ElButton
          v-if="row.stage === 'ecr' && (row.status === 'draft' || row.status === 'rejected')"
          link
          type="primary"
          @click="submitEcr(row)"
        >
          提交
        </ElButton>
        <ElButton
          v-if="row.stage === 'ecr' && row.status === 'submitted'"
          link
          type="success"
          @click="approveEcr(row)"
        >
          批准
        </ElButton>
        <ElButton
          v-if="row.stage === 'ecr' && row.status === 'submitted'"
          link
          type="warning"
          @click="rejectEcr(row)"
        >
          驳回
        </ElButton>
        <ElButton
          v-if="row.stage === 'ecr' && row.status === 'approved'"
          link
          type="primary"
          @click="openPromote(row)"
        >
          转 ECN
        </ElButton>
        <ElButton
          v-if="row.stage === 'ecn' && row.status === 'draft'"
          link
          type="primary"
          @click="postEcn(row)"
        >
          生效
        </ElButton>
        <ElButton
          v-if="row.stage === 'ecn'"
          link
          type="success"
          @click="openExec(row)"
        >
          执行清单
        </ElButton>
        <ElButton
          v-if="row.status !== 'posted' && row.status !== 'void'"
          link
          type="danger"
          @click="voidRow(row)"
        >
          作废
        </ElButton>
      </template>
    </Grid>

    <ElDialog v-model="visible" title="新建工程变更" width="540px" destroy-on-close>
      <ElForm label-width="100px">
        <ElFormItem label="类型" required>
          <ElRadioGroup v-model="form.stage">
            <ElRadio value="ecr">ECR 申请</ElRadio>
            <ElRadio value="ecn">ECN 执行</ElRadio>
          </ElRadioGroup>
        </ElFormItem>
        <ElFormItem v-if="form.stage === 'ecr'" label="产品" required>
          <ElSelect
            v-model="form.product_id"
            filterable
            class="w-full"
            placeholder="选择产成品"
          >
            <ElOption
              v-for="g in goodsOptions"
              :key="g.value"
              :label="g.label"
              :value="g.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem :label="form.stage === 'ecn' ? '旧 BOM' : '旧 BOM(可选)'" :required="form.stage === 'ecn'">
          <ElSelect
            v-model="form.from_bom_id"
            filterable
            clearable
            class="w-full"
          >
            <ElOption
              v-for="b in form.stage === 'ecr' ? filteredBoms : bomOptions"
              :key="b.value"
              :label="b.label"
              :value="b.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem :label="form.stage === 'ecn' ? '新 BOM' : '新 BOM(可选)'" :required="form.stage === 'ecn'">
          <ElSelect
            v-model="form.to_bom_id"
            filterable
            clearable
            class="w-full"
          >
            <ElOption
              v-for="b in form.stage === 'ecr' ? filteredBoms : bomOptions"
              :key="b.value"
              :label="b.label"
              :value="b.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="研发项目">
          <ElSelect
            v-model="form.project_id"
            filterable
            clearable
            class="w-full"
            placeholder="可选"
          >
            <ElOption
              v-for="p in projectOptions"
              :key="p.value"
              :label="p.label"
              :value="p.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="form.stage === 'ecn'" label="切换策略">
          <ElRadioGroup v-model="form.switch_strategy">
            <ElRadio value="natural">自然切换</ElRadio>
            <ElRadio value="immediate">立即切换</ElRadio>
          </ElRadioGroup>
        </ElFormItem>
        <ElFormItem label="变更原因" required>
          <ElInput v-model="form.reason" type="textarea" />
        </ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="form.remark" /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="visible = false">取消</ElButton>
        <ElButton type="primary" @click="submit">确定</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="promoteVisible" title="ECR → ECN" width="520px" destroy-on-close>
      <ElForm label-width="100px">
        <ElFormItem label="旧 BOM" required>
          <ElSelect v-model="promoteForm.from_bom_id" filterable class="w-full">
            <ElOption
              v-for="b in bomOptions.filter(
                (x) =>
                  !promoteRow?.product_id || x.product_id === promoteRow.product_id,
              )"
              :key="b.value"
              :label="b.label"
              :value="b.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="新 BOM" required>
          <ElSelect v-model="promoteForm.to_bom_id" filterable class="w-full">
            <ElOption
              v-for="b in bomOptions.filter(
                (x) =>
                  !promoteRow?.product_id || x.product_id === promoteRow.product_id,
              )"
              :key="b.value"
              :label="b.label"
              :value="b.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="切换策略">
          <ElRadioGroup v-model="promoteForm.switch_strategy">
            <ElRadio value="natural">自然切换</ElRadio>
            <ElRadio value="immediate">立即切换</ElRadio>
          </ElRadioGroup>
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="promoteVisible = false">取消</ElButton>
        <ElButton type="primary" @click="doPromote">转为 ECN</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="impactVisible" title="变更影响面" width="640px" destroy-on-close>
      <template v-if="impact">
        <ElAlert
          v-for="(h, i) in impact.hints || []"
          :key="i"
          :title="h"
          type="warning"
          show-icon
          :closable="false"
          class="mb-2"
        />
        <p class="mb-2">
          在制工单 {{ impact.open_wo_count || 0 }} · 成品库存
          {{ impact.product_on_hand || 0 }} · 已发放图纸
          {{ impact.released_drawing_count || 0 }}
        </p>
        <ElTable :data="impact.open_work_orders || []" size="small" max-height="240">
          <ElTableColumn prop="number" label="工单号" width="140" />
          <ElTableColumn prop="status_display" label="状态" width="100" />
          <ElTableColumn prop="qty" label="计划量" width="100" />
        </ElTable>
      </template>
    </ElDialog>

    <ElDrawer v-model="execVisible" title="ECN 执行清单" size="640px" destroy-on-close>
      <div v-loading="execLoading">
        <div class="mb-3 flex items-center justify-between">
          <div class="text-sm text-gray-500">
            {{ execRow?.number }} · 已处理 {{ execProgress.done + execProgress.na }} /
            {{ execProgress.total }}
          </div>
          <ElButton size="small" @click="generateExec">生成 / 刷新</ElButton>
        </div>
        <ElProgress
          :percentage="execPercent"
          :stroke-width="10"
          :status="execProgress.is_complete ? 'success' : undefined"
          class="mb-4"
        />
        <ElAlert
          v-if="execProgress.total === 0"
          type="info"
          :closable="false"
          show-icon
          title="尚无执行事项"
          description="点击「生成 / 刷新」按影响面自动建清单（在制工单 / 旧料库存 / 产成品 / 文档）。ECN 生效时也会自动生成。"
        />

        <div v-for="group in execGroups" :key="group.key" class="mb-4">
          <div class="mb-2 text-xs font-medium text-gray-500">
            {{ group.label }}（{{ group.items.length }}）
          </div>
          <div
            v-for="item in group.items"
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
                  <span class="text-sm font-medium">{{ item.title }}</span>
                  <span v-if="item.qty !== null && item.qty !== undefined" class="text-xs text-gray-400">
                    ×{{ item.qty }}
                  </span>
                </div>
                <div v-if="item.detail" class="mt-1 text-xs text-gray-500">
                  {{ item.detail }}
                </div>
                <div v-if="item.done_at" class="mt-1 text-xs text-gray-400">
                  完成于 {{ item.done_at }}{{ item.handler ? ` · ${item.handler}` : '' }}
                </div>
              </div>
              <div class="flex shrink-0 items-center gap-1">
                <ElButton
                  v-if="item.status !== 'done'"
                  link
                  type="success"
                  size="small"
                  @click="setExecStatus(item, 'done')"
                >
                  完成
                </ElButton>
                <ElButton
                  v-if="item.status !== 'na'"
                  link
                  type="info"
                  size="small"
                  @click="setExecStatus(item, 'na')"
                >
                  不适用
                </ElButton>
                <ElButton
                  v-if="item.status !== 'pending'"
                  link
                  size="small"
                  @click="setExecStatus(item, 'pending')"
                >
                  重置
                </ElButton>
              </div>
            </div>
          </div>
        </div>
      </div>
    </ElDrawer>
  </Page>
</template>

<style scoped>
.w-full {
  width: 100%;
}
.text-muted {
  color: var(--el-text-color-secondary);
}
.mb-2 {
  margin-bottom: 8px;
}
</style>

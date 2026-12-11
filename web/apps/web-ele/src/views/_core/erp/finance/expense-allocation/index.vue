<script lang="ts" setup>
import type { AccountSubject } from '#/api/core/erp-ledger';

import { computed, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Refresh } from '@vben/icons';

import {
  ElButton,
  ElDatePicker,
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

import { getDeptTreeApi } from '#/api/core/dept';
import {
  createExpenseAllocationApi,
  getAllLedgerSubjectsApi,
  getExpenseAllocationsApi,
  getUnallocatedExpenseApi,
  postExpenseAllocationApi,
  voidExpenseAllocationApi,
} from '#/api/core/erp-ledger';
import {
  getBusinessProjectsAllApi,
  mapBusinessProjectsToSelectOptions,
} from '#/api/core/erp-project';

defineOptions({ name: 'ErpExpenseAllocation' });

type TargetOpt = { id: string; name: string };
type LineRow = { target_id: string; target_name: string; weight: number };

const loading = ref(false);
const rows = ref<any[]>([]);
const year = ref(new Date().getFullYear());
const month = ref(new Date().getMonth() + 1);

const createVisible = ref(false);
const subjects = ref<AccountSubject[]>([]);
const deptOptions = ref<TargetOpt[]>([]);
const projectOptions = ref<TargetOpt[]>([]);
const form = reactive({
  subject_id: '',
  dim: 'dept' as 'dept' | 'project',
  method: 'ratio' as 'ratio' | 'equal',
  total_amount: 0,
  alloc_date: new Date(),
  remark: '',
});
const lineRows = ref<LineRow[]>([{ target_id: '', target_name: '', weight: 1 }]);
const unallocatedHint = ref('');

const targetOptions = computed(() =>
  form.dim === 'project' ? projectOptions.value : deptOptions.value,
);

function flattenDepts(nodes: any[], out: TargetOpt[] = []) {
  for (const n of nodes || []) {
    if (n?.id) out.push({ id: String(n.id), name: n.name || n.title || String(n.id) });
    if (n?.children?.length) flattenDepts(n.children, out);
  }
  return out;
}

function formatDate(d: Date) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function money(v: any) {
  return Number(v || 0).toFixed(2);
}

function statusType(s: string) {
  if (s === 'posted') return 'success';
  if (s === 'void') return 'info';
  return 'warning';
}

async function loadData() {
  loading.value = true;
  try {
    const data = await getExpenseAllocationsApi(year.value, month.value);
    rows.value = Array.isArray(data) ? data : [];
  } catch (e) {
    console.error(e);
    ElMessage.error('加载分摊单失败');
  } finally {
    loading.value = false;
  }
}

async function ensureOptions() {
  const [subj, depts, projects] = await Promise.all([
    getAllLedgerSubjectsApi(true).catch(() => []),
    getDeptTreeApi().catch(() => []),
    getBusinessProjectsAllApi().catch(() => []),
  ]);
  subjects.value = (subj || []).filter(
    (s: AccountSubject) =>
      s.is_leaf && (s.subject_type === 'expense' || s.subject_type === 'cost'),
  );
  deptOptions.value = flattenDepts(Array.isArray(depts) ? depts : []);
  const mapped = mapBusinessProjectsToSelectOptions(
    Array.isArray(projects) ? projects : [],
  );
  projectOptions.value = mapped.options.map((o) => ({
    id: String(o.value),
    name: o.label,
  }));
}

async function openCreate() {
  await ensureOptions();
  form.subject_id = '';
  form.dim = 'dept';
  form.method = 'ratio';
  form.total_amount = 0;
  form.alloc_date = new Date();
  form.remark = '';
  lineRows.value = [{ target_id: '', target_name: '', weight: 1 }];
  unallocatedHint.value = '';
  createVisible.value = true;
}

async function fillUnallocated() {
  if (!form.subject_id) {
    ElMessage.warning('请先选择费用科目');
    return;
  }
  try {
    const data = await getUnallocatedExpenseApi({
      subject_id: form.subject_id,
      dim: form.dim,
      year: year.value,
      month: month.value,
    });
    const amt = Number(data?.unallocated_amount || 0);
    form.total_amount = amt > 0 ? amt : 0;
    unallocatedHint.value =
      amt > 0
        ? `检测到未挂${form.dim === 'dept' ? '部门' : '项目'}的费用净额 ${money(amt)}，已填入总额`
        : '本期无未分配费用发生额，请手工填写分摊总额';
  } catch (e) {
    console.error(e);
  }
}

function onTargetPick(row: LineRow, id: string) {
  row.target_id = id || '';
  row.target_name = targetOptions.value.find((x) => x.id === id)?.name || '';
}

function addLine() {
  lineRows.value.push({ target_id: '', target_name: '', weight: 1 });
}

function removeLine(idx: number) {
  if (lineRows.value.length <= 1) {
    ElMessage.warning('至少保留一行');
    return;
  }
  lineRows.value.splice(idx, 1);
}

async function submitCreate() {
  const lines = lineRows.value.filter((r) => r.target_id);
  if (!form.subject_id) {
    ElMessage.warning('请选择费用科目');
    return;
  }
  if (!form.total_amount || form.total_amount <= 0) {
    ElMessage.warning('分摊总额须大于 0');
    return;
  }
  if (lines.length < 1) {
    ElMessage.warning('请选择分摊对象');
    return;
  }
  try {
    const d = form.alloc_date;
    await createExpenseAllocationApi({
      subject_id: form.subject_id,
      dim: form.dim,
      method: form.method,
      total_amount: Number(form.total_amount),
      alloc_date: formatDate(d),
      year: year.value,
      month: month.value,
      remark: form.remark,
      lines: lines.map((r) => ({
        target_id: r.target_id,
        target_name: r.target_name,
        weight: Number(r.weight || 1),
      })),
    });
    ElMessage.success('分摊单已保存为草稿');
    createVisible.value = false;
    await loadData();
  } catch (e) {
    console.error(e);
  }
}

async function postRow(row: any) {
  try {
    await ElMessageBox.confirm(
      `确认将分摊单 ${row.number} 生成凭证？\n贷：${row.subject_name}（无辅助）\n借：按${row.dim_display}拆分`,
      '生成凭证',
      { type: 'warning' },
    );
    await postExpenseAllocationApi(row.id);
    ElMessage.success('已生成分摊凭证');
    await loadData();
  } catch (e: any) {
    if (e !== 'cancel') console.error(e);
  }
}

async function voidRow(row: any) {
  try {
    await ElMessageBox.confirm(`确认作废分摊单 ${row.number}？`, '提示', {
      type: 'warning',
    });
    await voidExpenseAllocationApi(row.id);
    ElMessage.success('已作废');
    await loadData();
  } catch (e: any) {
    if (e !== 'cancel') console.error(e);
  }
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <span class="text-sm">年</span>
        <ElInputNumber v-model="year" :min="2000" :max="2100" controls-position="right" />
        <span class="text-sm">月</span>
        <ElInputNumber v-model="month" :min="1" :max="12" controls-position="right" />
        <ElButton type="primary" @click="loadData">
          <Refresh class="mr-1 size-4" />
          查询
        </ElButton>
        <ElButton type="success" @click="openCreate">
          <Plus class="mr-1 size-4" />
          新建分摊
        </ElButton>
      </div>

      <div class="text-sm text-[var(--el-text-color-secondary)]">
        将公共费用（未挂部门/项目）按比例或平均摊到各部门/项目，并自动生成转账凭证。
      </div>

      <ElTable v-loading="loading" :data="rows" border stripe>
        <ElTableColumn prop="number" label="单号" width="150" />
        <ElTableColumn prop="alloc_date" label="日期" width="110" />
        <ElTableColumn label="科目" min-width="160">
          <template #default="{ row }">
            {{ row.subject_code }} {{ row.subject_name }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="dim_display" label="维度" width="90" />
        <ElTableColumn prop="method_display" label="方式" width="90" />
        <ElTableColumn label="总额" width="120" align="right">
          <template #default="{ row }">{{ money(row.total_amount) }}</template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="110">
          <template #default="{ row }">
            <ElTag :type="statusType(row.status)" size="small">
              {{ row.status_display || row.status }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="voucher_number" label="凭证号" width="150" />
        <ElTableColumn label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <ElButton
              v-if="row.status === 'draft'"
              link
              type="primary"
              @click="postRow(row)"
            >
              生成凭证
            </ElButton>
            <ElButton
              v-if="row.status !== 'void'"
              link
              type="danger"
              @click="voidRow(row)"
            >
              作废
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </div>

    <ElDialog v-model="createVisible" title="新建费用分摊" width="820px" destroy-on-close>
      <ElForm label-width="100px">
        <div class="grid grid-cols-2 gap-2">
          <ElFormItem label="费用科目" required>
            <ElSelect v-model="form.subject_id" filterable class="w-full">
              <ElOption
                v-for="s in subjects"
                :key="s.id"
                :label="`${s.code} ${s.name}`"
                :value="s.id"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="分摊日期" required>
            <ElDatePicker v-model="form.alloc_date" type="date" class="w-full" />
          </ElFormItem>
          <ElFormItem label="分摊维度" required>
            <ElSelect v-model="form.dim" class="w-full">
              <ElOption label="按部门" value="dept" />
              <ElOption label="按项目" value="project" />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="分摊方式" required>
            <ElSelect v-model="form.method" class="w-full">
              <ElOption label="按比例" value="ratio" />
              <ElOption label="平均分摊" value="equal" />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="分摊总额" required>
            <div class="flex w-full gap-2">
              <ElInputNumber
                v-model="form.total_amount"
                :min="0"
                :precision="2"
                controls-position="right"
                class="flex-1"
              />
              <ElButton @click="fillUnallocated">取未分配</ElButton>
            </div>
          </ElFormItem>
          <ElFormItem label="备注">
            <ElInput v-model="form.remark" />
          </ElFormItem>
        </div>
        <div
          v-if="unallocatedHint"
          class="mb-2 text-sm text-[var(--el-color-warning)]"
        >
          {{ unallocatedHint }}
        </div>
      </ElForm>

      <ElTable :data="lineRows" border size="small">
        <ElTableColumn :label="form.dim === 'dept' ? '部门' : '项目'" min-width="220">
          <template #default="{ row }">
            <ElSelect
              :model-value="row.target_id"
              filterable
              clearable
              class="w-full"
              @update:model-value="(v: string) => onTargetPick(row, v || '')"
            >
              <ElOption
                v-for="t in targetOptions"
                :key="t.id"
                :label="t.name"
                :value="t.id"
              />
            </ElSelect>
          </template>
        </ElTableColumn>
        <ElTableColumn v-if="form.method === 'ratio'" label="权重" width="140">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.weight"
              :min="0"
              :precision="4"
              controls-position="right"
              class="w-full"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="" width="70">
          <template #default="{ $index }">
            <ElButton link type="danger" @click="removeLine($index)">删</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
      <div class="mt-2">
        <ElButton @click="addLine">加一行</ElButton>
      </div>

      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">保存草稿</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

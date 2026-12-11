<script lang="ts" setup>
import type { Dept } from '#/api/core/dept';
import type { HrEmployeeOption } from '#/api/core/hr-employee';
import type { HrEmployeeTransfer } from '#/api/core/hr-transfer';
import type { Post } from '#/api/core/post';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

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

import { getSimpleDeptListApi } from '#/api/core/dept';
import { getHrEmployeeOptionsApi } from '#/api/core/hr-employee';
import {
  applyHrTransferApi,
  createHrTransferApi,
  getHrTransferListApi,
  voidHrTransferApi,
} from '#/api/core/hr-transfer';
import { getSimplePostListApi } from '#/api/core/post';

defineOptions({ name: 'HrTransfer' });

const loading = ref(false);
const rows = ref<HrEmployeeTransfer[]>([]);
const total = ref(0);
const empOptions = ref<HrEmployeeOption[]>([]);
const deptOptions = ref<Dept[]>([]);
const postOptions = ref<Post[]>([]);
const dlg = ref(false);

const form = reactive({
  employee_id: '',
  effective_date: new Date().toISOString().slice(0, 10),
  dept_to_id: '' as string,
  post_to_id: '' as string,
  hourly_rate_to: undefined as number | undefined,
  grade_code_to: '',
  grade_name_to: '',
  remark: '',
  change_dept: true,
  change_post: false,
  change_rate: false,
  change_grade: false,
});

const statusLabel: Record<string, string> = {
  scheduled: '待生效',
  effective: '已生效',
  void: '作废',
};

const statusType: Record<string, 'info' | 'success' | 'danger'> = {
  scheduled: 'info',
  effective: 'success',
  void: 'danger',
};

async function load() {
  loading.value = true;
  try {
    const res = await getHrTransferListApi({ page: 1, pageSize: 50 });
    rows.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载调岗单失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  form.employee_id = '';
  form.effective_date = new Date().toISOString().slice(0, 10);
  form.dept_to_id = '';
  form.post_to_id = '';
  form.hourly_rate_to = undefined;
  form.grade_code_to = '';
  form.grade_name_to = '';
  form.remark = '';
  form.change_dept = true;
  form.change_post = false;
  form.change_rate = false;
  form.change_grade = false;
  dlg.value = true;
}

async function submit() {
  if (!form.employee_id || !form.effective_date) {
    ElMessage.warning('请选择员工与生效日期');
    return;
  }
  if (!form.change_dept && !form.change_post && !form.change_rate && !form.change_grade) {
    ElMessage.warning('请至少勾选一项变更');
    return;
  }
  const payload: Parameters<typeof createHrTransferApi>[0] = {
    employee_id: form.employee_id,
    effective_date: form.effective_date,
    remark: form.remark || undefined,
  };
  if (form.change_dept) payload.dept_to_id = form.dept_to_id || null;
  if (form.change_post) payload.post_to_id = form.post_to_id || null;
  if (form.change_rate) {
    if (form.hourly_rate_to === undefined || form.hourly_rate_to === null) {
      ElMessage.warning('请填写新小时费率');
      return;
    }
    payload.hourly_rate_to = form.hourly_rate_to;
  }
  if (form.change_grade) {
    payload.grade_code_to = form.grade_code_to || '';
    payload.grade_name_to = form.grade_name_to || '';
  }
  try {
    await createHrTransferApi(payload);
    ElMessage.success('已提交');
    dlg.value = false;
    await load();
  } catch {
    ElMessage.error('办理失败');
  }
}

async function applyRow(row: HrEmployeeTransfer) {
  if (!row.id) return;
  await ElMessageBox.confirm(`确认生效 ${row.number}？`, '生效');
  await applyHrTransferApi(row.id);
  ElMessage.success('已生效');
  await load();
}

async function voidRow(row: HrEmployeeTransfer) {
  if (!row.id) return;
  await ElMessageBox.confirm(
    row.status === 'effective'
      ? `确认作废 ${row.number}？将回滚员工档案至调岗前。`
      : `确认作废 ${row.number}？`,
    '作废',
  );
  await voidHrTransferApi(row.id);
  ElMessage.success('已作废');
  await load();
}

onMounted(async () => {
  empOptions.value = (await getHrEmployeeOptionsApi()) || [];
  try {
    deptOptions.value = (await getSimpleDeptListApi()) || [];
  } catch {
    deptOptions.value = [];
  }
  try {
    postOptions.value = (await getSimplePostListApi()) || [];
  } catch {
    postOptions.value = [];
  }
  await load();
});
</script>

<template>
  <Page title="调岗管理" description="H2-02：调部门/岗位/费率留痕；生效后档案变更，历史报工不改">
    <div class="mb-4">
      <ElButton type="primary" @click="openCreate">办理调岗</ElButton>
      <ElButton class="ml-2" @click="load">刷新</ElButton>
    </div>
    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="number" label="单号" width="130" />
      <ElTableColumn prop="employee_code" label="工号" width="100" />
      <ElTableColumn prop="employee_name" label="姓名" width="100" />
      <ElTableColumn label="部门" min-width="160">
        <template #default="{ row }">
          {{ row.dept_from_name || '—' }} → {{ row.dept_to_name || '—' }}
        </template>
      </ElTableColumn>
      <ElTableColumn label="岗位" min-width="140">
        <template #default="{ row }">
          {{ row.post_from_name || '—' }} → {{ row.post_to_name || '—' }}
        </template>
      </ElTableColumn>
      <ElTableColumn label="费率" width="120">
        <template #default="{ row }">
          {{ row.hourly_rate_from }} → {{ row.hourly_rate_to }}
        </template>
      </ElTableColumn>
      <ElTableColumn prop="effective_date" label="生效日" width="120" />
      <ElTableColumn label="状态" width="100">
        <template #default="{ row }">
          <ElTag :type="statusType[row.status] || 'info'">
            {{ statusLabel[row.status] || row.status }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="操作" width="160" fixed="right">
        <template #default="{ row }">
          <ElButton
            v-if="row.status === 'scheduled'"
            link
            type="primary"
            @click="applyRow(row)"
          >
            生效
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
    <div class="mt-2 text-sm text-gray-500">共 {{ total }} 条</div>

    <ElDialog v-model="dlg" title="办理调岗" width="560px">
      <ElForm label-width="110px">
        <ElFormItem label="员工" required>
          <ElSelect v-model="form.employee_id" filterable style="width: 100%">
            <ElOption
              v-for="e in empOptions"
              :key="e.id"
              :label="`${e.code} ${e.name}`"
              :value="e.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="生效日期" required>
          <ElDatePicker
            v-model="form.effective_date"
            type="date"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </ElFormItem>
        <ElFormItem label="变更部门">
          <div class="flex w-full items-center gap-2">
            <ElSelect v-model="form.change_dept" style="width: 100px">
              <ElOption :value="true" label="是" />
              <ElOption :value="false" label="否" />
            </ElSelect>
            <ElSelect
              v-model="form.dept_to_id"
              :disabled="!form.change_dept"
              clearable
              filterable
              placeholder="新部门"
              style="flex: 1"
            >
              <ElOption
                v-for="d in deptOptions"
                :key="d.id"
                :label="d.name"
                :value="d.id"
              />
            </ElSelect>
          </div>
        </ElFormItem>
        <ElFormItem label="变更岗位">
          <div class="flex w-full items-center gap-2">
            <ElSelect v-model="form.change_post" style="width: 100px">
              <ElOption :value="true" label="是" />
              <ElOption :value="false" label="否" />
            </ElSelect>
            <ElSelect
              v-model="form.post_to_id"
              :disabled="!form.change_post"
              clearable
              filterable
              placeholder="新岗位"
              style="flex: 1"
            >
              <ElOption
                v-for="p in postOptions"
                :key="p.id"
                :label="p.name"
                :value="p.id"
              />
            </ElSelect>
          </div>
        </ElFormItem>
        <ElFormItem label="变更费率">
          <div class="flex w-full items-center gap-2">
            <ElSelect v-model="form.change_rate" style="width: 100px">
              <ElOption :value="true" label="是" />
              <ElOption :value="false" label="否" />
            </ElSelect>
            <ElInputNumber
              v-model="form.hourly_rate_to"
              :disabled="!form.change_rate"
              :min="0"
              :precision="2"
              style="flex: 1"
            />
          </div>
        </ElFormItem>
        <ElFormItem label="变更职级">
          <div class="flex w-full flex-col gap-2">
            <ElSelect v-model="form.change_grade" style="width: 100px">
              <ElOption :value="true" label="是" />
              <ElOption :value="false" label="否" />
            </ElSelect>
            <ElInput
              v-model="form.grade_code_to"
              :disabled="!form.change_grade"
              placeholder="新职级编码"
            />
            <ElInput
              v-model="form.grade_name_to"
              :disabled="!form.change_grade"
              placeholder="新职级名称"
            />
          </div>
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dlg = false">取消</ElButton>
        <ElButton type="primary" @click="submit">提交</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

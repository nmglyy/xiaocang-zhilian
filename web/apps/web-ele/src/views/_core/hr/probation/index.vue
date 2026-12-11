<script lang="ts" setup>
import type { HrEmployeeOption } from '#/api/core/hr-employee';
import type { HrProbationConfirm } from '#/api/core/hr-probation';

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

import { getHrEmployeeListApi, getHrEmployeeOptionsApi } from '#/api/core/hr-employee';
import {
  createHrProbationApi,
  getHrProbationListApi,
  voidHrProbationApi,
} from '#/api/core/hr-probation';

defineOptions({ name: 'HrProbation' });

const loading = ref(false);
const rows = ref<HrProbationConfirm[]>([]);
const total = ref(0);
const empOptions = ref<HrEmployeeOption[]>([]);
const resultFilter = ref<string>();
const page = ref(1);
const pageSize = ref(20);
const dlg = ref(false);

const form = reactive({
  employee_id: '',
  effective_date: new Date().toISOString().slice(0, 10),
  result: 'pass',
  grade_name_to: '',
  hourly_rate_to: undefined as number | undefined,
  extend_months: 3,
  remark: '',
});

const resultLabel: Record<string, string> = {
  pass: '转正通过',
  extend: '延期试用',
  fail: '不通过',
};

async function loadProbationEmployees() {
  try {
    const res = await getHrEmployeeListApi({
      page: 1,
      pageSize: 200,
      status: 'probation',
    });
    empOptions.value = (res.items || []).map((e) => ({
      id: String(e.id),
      code: e.code,
      name: e.name,
      hourly_rate: Number(e.hourly_rate || 0),
    }));
  } catch {
    empOptions.value = (await getHrEmployeeOptionsApi()) || [];
  }
}

async function load() {
  loading.value = true;
  try {
    const res = await getHrProbationListApi({
      page: page.value,
      pageSize: pageSize.value,
      result: resultFilter.value || undefined,
    });
    rows.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载转正单失败');
  } finally {
    loading.value = false;
  }
}

async function openCreate() {
  await loadProbationEmployees();
  Object.assign(form, {
    employee_id: '',
    effective_date: new Date().toISOString().slice(0, 10),
    result: 'pass',
    grade_name_to: '',
    hourly_rate_to: undefined,
    extend_months: 3,
    remark: '',
  });
  dlg.value = true;
}

async function submit() {
  if (!form.employee_id || !form.effective_date) {
    ElMessage.warning('请选择员工与生效日期');
    return;
  }
  if (form.result === 'extend' && (!form.extend_months || form.extend_months <= 0)) {
    ElMessage.warning('延期须填写月数');
    return;
  }
  try {
    await createHrProbationApi({
      employee_id: form.employee_id,
      effective_date: form.effective_date,
      result: form.result,
      grade_name_to: form.grade_name_to || undefined,
      hourly_rate_to: form.hourly_rate_to,
      extend_months: form.result === 'extend' ? form.extend_months : 0,
      remark: form.remark || undefined,
    });
    ElMessage.success('已办理');
    dlg.value = false;
    await loadProbationEmployees();
    await load();
  } catch {
    ElMessage.error('办理失败（仅试用期员工可转正）');
  }
}

async function onVoid(row: HrProbationConfirm) {
  await ElMessageBox.confirm(`作废转正单「${row.number}」并尽量回滚员工状态？`, '提示', {
    type: 'warning',
  });
  await voidHrProbationApi(String(row.id));
  ElMessage.success('已作废');
  await load();
}

onMounted(async () => {
  await loadProbationEmployees();
  await load();
});
</script>

<template>
  <Page
    title="试用期转正"
    description="仅试用期员工可办理：通过→在职；延期→保持试用；不通过→离职。作废可回滚状态。"
  >
    <div class="mb-4 flex flex-wrap items-center gap-3">
      <ElSelect v-model="resultFilter" clearable placeholder="结论" style="width: 140px" @change="load">
        <ElOption label="转正通过" value="pass" />
        <ElOption label="延期试用" value="extend" />
        <ElOption label="不通过" value="fail" />
      </ElSelect>
      <ElButton type="primary" @click="load">查询</ElButton>
      <ElButton type="success" @click="openCreate">办理转正</ElButton>
    </div>

    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="number" label="单号" width="120" />
      <ElTableColumn prop="employee_code" label="工号" width="100" />
      <ElTableColumn prop="employee_name" label="姓名" width="100" />
      <ElTableColumn prop="effective_date" label="生效日" width="110" />
      <ElTableColumn label="结论" width="110">
        <template #default="{ row }">
          {{ resultLabel[row.result] || row.result }}
        </template>
      </ElTableColumn>
      <ElTableColumn prop="status_to" label="新状态" width="90" />
      <ElTableColumn prop="grade_name_to" label="职级" width="100" />
      <ElTableColumn prop="hourly_rate_to" label="费率" width="90" />
      <ElTableColumn prop="extend_months" label="延期月" width="80" />
      <ElTableColumn label="单据" width="90">
        <template #default="{ row }">
          <ElTag :type="row.status === 'void' ? 'info' : 'success'" size="small">
            {{ row.status === 'void' ? '作废' : '生效' }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <ElButton
            v-if="row.status === 'effective'"
            link
            type="danger"
            @click="onVoid(row)"
          >
            作废
          </ElButton>
        </template>
      </ElTableColumn>
    </ElTable>
    <div class="mt-2 text-sm text-gray-500">共 {{ total }} 条</div>

    <ElDialog v-model="dlg" title="办理试用期转正" width="520px" destroy-on-close>
      <ElForm label-width="110px">
        <ElFormItem label="员工" required>
          <ElSelect v-model="form.employee_id" filterable class="w-full">
            <ElOption
              v-for="e in empOptions"
              :key="e.id"
              :label="`${e.code} ${e.name}`"
              :value="e.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="生效日期" required>
          <ElDatePicker v-model="form.effective_date" value-format="YYYY-MM-DD" class="w-full" />
        </ElFormItem>
        <ElFormItem label="结论">
          <ElSelect v-model="form.result" class="w-full">
            <ElOption label="转正通过" value="pass" />
            <ElOption label="延期试用" value="extend" />
            <ElOption label="不通过" value="fail" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="form.result === 'pass'" label="转正职级">
          <ElInput v-model="form.grade_name_to" />
        </ElFormItem>
        <ElFormItem v-if="form.result === 'pass'" label="转正费率">
          <ElInputNumber v-model="form.hourly_rate_to" :min="0" :precision="2" class="w-full" />
        </ElFormItem>
        <ElFormItem v-if="form.result === 'extend'" label="延期月数">
          <ElInputNumber v-model="form.extend_months" :min="1" :max="24" class="w-full" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dlg = false">取消</ElButton>
        <ElButton type="primary" @click="submit">确认办理</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

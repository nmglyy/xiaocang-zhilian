<script lang="ts" setup>
import type { HrEmployeeOption } from '#/api/core/hr-employee';
import type { HrPerformanceResult } from '#/api/core/hr-performance';

import { computed, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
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

import { getHrEmployeeOptionsApi } from '#/api/core/hr-employee';
import {
  createHrPerformanceApi,
  getHrPerformanceListApi,
  voidHrPerformanceApi,
} from '#/api/core/hr-performance';

defineOptions({ name: 'HrPerformance' });

const loading = ref(false);
const rows = ref<HrPerformanceResult[]>([]);
const total = ref(0);
const empOptions = ref<HrEmployeeOption[]>([]);
const dlg = ref(false);
const yearFilter = ref(new Date().getFullYear());

const form = reactive({
  employee_id: '',
  period_year: new Date().getFullYear(),
  period_type: 'year',
  period_index: 0,
  grade: 'A',
  score: undefined as number | undefined,
  remark: '',
});

const periodLabel: Record<string, string> = {
  year: '年度',
  half: '半年度',
  quarter: '季度',
  month: '月度',
};

const yearOptions = computed(() => {
  const y = new Date().getFullYear();
  return [y - 1, y, y + 1];
});

const indexMax = computed(() => {
  if (form.period_type === 'half') return 2;
  if (form.period_type === 'quarter') return 4;
  if (form.period_type === 'month') return 12;
  return 0;
});

async function load() {
  loading.value = true;
  try {
    const res = await getHrPerformanceListApi({
      page: 1,
      pageSize: 50,
      period_year: yearFilter.value,
    });
    rows.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载绩效结果失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  form.employee_id = '';
  form.period_year = yearFilter.value;
  form.period_type = 'year';
  form.period_index = 0;
  form.grade = 'A';
  form.score = undefined;
  form.remark = '';
  dlg.value = true;
}

function onPeriodTypeChange() {
  form.period_index = form.period_type === 'year' ? 0 : 1;
}

async function submit() {
  if (!form.employee_id || !form.grade.trim()) {
    ElMessage.warning('请选择员工并填写等级');
    return;
  }
  try {
    await createHrPerformanceApi({
      employee_id: form.employee_id,
      period_year: form.period_year,
      period_type: form.period_type,
      period_index: form.period_index,
      grade: form.grade,
      score: form.score,
      remark: form.remark || undefined,
    });
    ElMessage.success('已登记');
    dlg.value = false;
    await load();
  } catch {
    ElMessage.error('登记失败');
  }
}

async function voidRow(row: HrPerformanceResult) {
  if (!row.id) return;
  await ElMessageBox.confirm(`作废 ${row.number}？`, '作废');
  await voidHrPerformanceApi(row.id);
  ElMessage.success('已作废');
  await load();
}

function periodText(row: HrPerformanceResult) {
  const base = `${row.period_year} ${periodLabel[row.period_type] || row.period_type}`;
  if (row.period_type === 'year' || !row.period_index) return base;
  return `${base} #${row.period_index}`;
}

onMounted(async () => {
  empOptions.value = (await getHrEmployeeOptionsApi()) || [];
  await load();
});
</script>

<template>
  <Page title="绩效结果" description="周期等级/分数登记，供薪酬参考与干部联查（非 OKR）">
    <div class="mb-4 flex flex-wrap items-center gap-3">
      <ElSelect v-model="yearFilter" style="width: 110px" @change="load">
        <ElOption v-for="y in yearOptions" :key="y" :label="`${y}年`" :value="y" />
      </ElSelect>
      <ElButton type="primary" @click="openCreate">登记结果</ElButton>
      <ElButton @click="load">刷新</ElButton>
    </div>

    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="number" label="单号" width="120" />
      <ElTableColumn prop="employee_code" label="工号" width="100" />
      <ElTableColumn prop="employee_name" label="姓名" width="100" />
      <ElTableColumn label="周期" min-width="140">
        <template #default="{ row }">{{ periodText(row) }}</template>
      </ElTableColumn>
      <ElTableColumn prop="grade" label="等级" width="90" />
      <ElTableColumn prop="score" label="分数" width="90" />
      <ElTableColumn label="状态" width="90">
        <template #default="{ row }">
          <ElTag :type="row.status === 'effective' ? 'success' : 'danger'">
            {{ row.status === 'effective' ? '生效' : '作废' }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="remark" label="备注" min-width="120" />
      <ElTableColumn label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <ElButton
            v-if="row.status === 'effective'"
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

    <ElDialog v-model="dlg" title="登记绩效结果" width="520px">
      <ElForm label-width="90px">
        <ElFormItem label="员工">
          <ElSelect v-model="form.employee_id" filterable style="width: 100%">
            <ElOption
              v-for="e in empOptions"
              :key="e.id"
              :label="`${e.code} ${e.name}`"
              :value="e.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="年度">
          <ElInputNumber v-model="form.period_year" :min="2000" :max="2100" />
        </ElFormItem>
        <ElFormItem label="周期">
          <ElSelect v-model="form.period_type" style="width: 140px" @change="onPeriodTypeChange">
            <ElOption
              v-for="(label, key) in periodLabel"
              :key="key"
              :label="label"
              :value="key"
            />
          </ElSelect>
          <ElInputNumber
            v-if="indexMax > 0"
            v-model="form.period_index"
            class="ml-2"
            :min="1"
            :max="indexMax"
          />
        </ElFormItem>
        <ElFormItem label="等级">
          <ElSelect v-model="form.grade" allow-create filterable style="width: 160px">
            <ElOption label="A" value="A" />
            <ElOption label="B" value="B" />
            <ElOption label="C" value="C" />
            <ElOption label="D" value="D" />
            <ElOption label="优秀" value="优秀" />
            <ElOption label="良好" value="良好" />
            <ElOption label="合格" value="合格" />
            <ElOption label="待改进" value="待改进" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="分数">
          <ElInputNumber v-model="form.score" :min="0" :precision="2" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dlg = false">取消</ElButton>
        <ElButton type="primary" @click="submit">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

<script lang="ts" setup>
import type { HrEmployeeOption } from '#/api/core/hr-employee';
import type { HrCadreAppointment } from '#/api/core/hr-cadre';
import type { HrPerformanceResult } from '#/api/core/hr-performance';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElDatePicker,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getHrEmployeeOptionsApi } from '#/api/core/hr-employee';
import {
  createHrCadreApi,
  getHrCadreListApi,
  voidHrCadreApi,
} from '#/api/core/hr-cadre';
import { getEmployeePerformanceListApi } from '#/api/core/hr-performance';

defineOptions({ name: 'HrCadre' });

const loading = ref(false);
const rows = ref<HrCadreAppointment[]>([]);
const total = ref(0);
const empOptions = ref<HrEmployeeOption[]>([]);
const dlg = ref(false);
const perfDlg = ref(false);
const perfRows = ref<HrPerformanceResult[]>([]);
const perfTitle = ref('');

const form = reactive({
  employee_id: '',
  action: 'appoint',
  effective_date: new Date().toISOString().slice(0, 10),
  title_from: '',
  title_to: '',
  dept_from_name: '',
  dept_to_name: '',
  decision_org: '',
  doc_ref: '',
  remark: '',
  sync_employee_title: false,
});

const actionLabel: Record<string, string> = {
  appoint: '任职',
  remove: '免职',
  transfer: '调任',
  promote: '提拔',
  demote: '降职',
  other: '其他',
};

async function load() {
  loading.value = true;
  try {
    const res = await getHrCadreListApi({ page: 1, pageSize: 50 });
    rows.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载任免失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  form.employee_id = '';
  form.action = 'appoint';
  form.title_from = '';
  form.title_to = '';
  form.dept_from_name = '';
  form.dept_to_name = '';
  form.decision_org = '';
  form.doc_ref = '';
  form.remark = '';
  form.sync_employee_title = false;
  dlg.value = true;
}

async function submit() {
  if (!form.employee_id || !form.effective_date) {
    ElMessage.warning('请选择员工与生效日期');
    return;
  }
  try {
    await createHrCadreApi({ ...form });
    ElMessage.success('已登记');
    dlg.value = false;
    await load();
  } catch {
    ElMessage.error('登记失败');
  }
}

async function voidRow(row: HrCadreAppointment) {
  if (!row.id) return;
  await ElMessageBox.confirm(`确认作废 ${row.number}？`, '作废');
  await voidHrCadreApi(row.id);
  ElMessage.success('已作废');
  await load();
}

async function showPerf(row: HrCadreAppointment) {
  if (!row.employee_id) return;
  perfTitle.value = `${row.employee_code || ''} ${row.employee_name || ''} 绩效`;
  try {
    perfRows.value = (await getEmployeePerformanceListApi(row.employee_id)) || [];
    perfDlg.value = true;
  } catch {
    ElMessage.error('绩效联查失败');
  }
}

onMounted(async () => {
  empOptions.value = (await getHrEmployeeOptionsApi()) || [];
  await load();
});
</script>

<template>
  <Page title="干部任免" description="国资薄做：任免事项登记与留痕，非全套干部系统">
    <div class="mb-4">
      <ElButton type="primary" @click="openCreate">登记任免</ElButton>
      <ElButton class="ml-2" @click="load">刷新</ElButton>
    </div>
    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="number" label="单号" width="130" />
      <ElTableColumn prop="employee_code" label="工号" width="100" />
      <ElTableColumn prop="employee_name" label="姓名" width="100" />
      <ElTableColumn label="类型" width="90">
        <template #default="{ row }">{{ actionLabel[row.action] || row.action }}</template>
      </ElTableColumn>
      <ElTableColumn prop="title_from" label="原职务" min-width="120" />
      <ElTableColumn prop="title_to" label="新职务" min-width="120" />
      <ElTableColumn prop="effective_date" label="生效日" width="120" />
      <ElTableColumn prop="decision_org" label="决定机关" min-width="120" />
      <ElTableColumn prop="doc_ref" label="文号" min-width="120" />
      <ElTableColumn label="状态" width="90">
        <template #default="{ row }">
          <ElTag :type="row.status === 'void' ? 'danger' : 'success'">
            {{ row.status === 'void' ? '作废' : '生效' }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="操作" width="160" fixed="right">
        <template #default="{ row }">
          <ElButton link type="primary" @click="showPerf(row)">绩效</ElButton>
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

    <ElDialog v-model="perfDlg" :title="perfTitle" width="640px">
      <ElTable :data="perfRows" border max-height="360">
        <ElTableColumn prop="period_year" label="年" width="80" />
        <ElTableColumn prop="period_type" label="周期" width="90" />
        <ElTableColumn prop="period_index" label="序号" width="70" />
        <ElTableColumn prop="grade" label="等级" width="90" />
        <ElTableColumn prop="score" label="分数" width="90" />
        <ElTableColumn prop="remark" label="备注" min-width="120" />
      </ElTable>
      <div v-if="!perfRows.length" class="mt-2 text-sm text-gray-500">暂无生效绩效</div>
    </ElDialog>

    <ElDialog v-model="dlg" title="登记任免" width="560px">
      <ElForm label-width="100px">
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
        <ElFormItem label="类型">
          <ElSelect v-model="form.action" style="width: 100%">
            <ElOption
              v-for="(label, key) in actionLabel"
              :key="key"
              :label="label"
              :value="key"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="生效日期">
          <ElDatePicker v-model="form.effective_date" value-format="YYYY-MM-DD" />
        </ElFormItem>
        <ElFormItem label="原职务">
          <ElInput v-model="form.title_from" />
        </ElFormItem>
        <ElFormItem label="新职务">
          <ElInput v-model="form.title_to" />
        </ElFormItem>
        <ElFormItem label="原部门">
          <ElInput v-model="form.dept_from_name" />
        </ElFormItem>
        <ElFormItem label="新部门">
          <ElInput v-model="form.dept_to_name" />
        </ElFormItem>
        <ElFormItem label="决定机关">
          <ElInput v-model="form.decision_org" />
        </ElFormItem>
        <ElFormItem label="文号">
          <ElInput v-model="form.doc_ref" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" />
        </ElFormItem>
        <ElFormItem label="回写职级名">
          <ElSwitch v-model="form.sync_employee_title" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dlg = false">取消</ElButton>
        <ElButton type="primary" @click="submit">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

<script lang="ts" setup>
import type { HrAttendanceDay } from '#/api/core/hr-attendance';
import type { HrEmployeeOption } from '#/api/core/hr-employee';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElDatePicker,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElUpload,
} from 'element-plus';

import {
  deleteHrAttendanceApi,
  downloadHrAttendanceTemplateApi,
  getHrAttendanceListApi,
  importHrAttendanceExcelApi,
  syncHrAttendanceOaApi,
  upsertHrAttendanceApi,
} from '#/api/core/hr-attendance';
import { getHrEmployeeOptionsApi } from '#/api/core/hr-employee';

defineOptions({ name: 'HrAttendance' });

const loading = ref(false);
const rows = ref<HrAttendanceDay[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = ref(20);
const employeeFilter = ref<string>();
const dateRange = ref<[string, string] | null>(null);
const empOptions = ref<HrEmployeeOption[]>([]);

const form = reactive({
  employee_id: '',
  work_date: '',
  available_hours: 8,
});

const oaDlg = ref(false);
const oaSyncing = ref(false);
const oaForm = reactive({
  provider: 'wecom' as 'wecom' | 'dingtalk',
  range: null as [string, string] | null,
});

async function loadOptions() {
  empOptions.value = (await getHrEmployeeOptionsApi()) || [];
}

async function load() {
  loading.value = true;
  try {
    const res = await getHrAttendanceListApi({
      page: page.value,
      pageSize: pageSize.value,
      employee_id: employeeFilter.value || undefined,
      date_from: dateRange.value?.[0],
      date_to: dateRange.value?.[1],
    });
    rows.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载出勤失败');
  } finally {
    loading.value = false;
  }
}

async function save() {
  if (!form.employee_id || !form.work_date) {
    ElMessage.warning('请选择员工与日期');
    return;
  }
  try {
    await upsertHrAttendanceApi({
      employee_id: form.employee_id,
      work_date: form.work_date,
      available_hours: form.available_hours,
    });
    ElMessage.success('已保存');
    await load();
  } catch {
    ElMessage.error('保存失败');
  }
}

async function remove(row: HrAttendanceDay) {
  if (!row.id) return;
  await ElMessageBox.confirm('确认删除该出勤日？', '提示');
  await deleteHrAttendanceApi(row.id);
  ElMessage.success('已删除');
  await load();
}

function triggerDownload(blob: Blob, filename: string) {
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  window.URL.revokeObjectURL(url);
}

async function downloadTemplate() {
  try {
    const blob = await downloadHrAttendanceTemplateApi();
    triggerDownload(blob, 'hr_attendance_template.xlsx');
  } catch {
    ElMessage.error('模板下载失败');
  }
}

async function onImport(option: { file: File }) {
  try {
    const res = await importHrAttendanceExcelApi(option.file);
    const failed = res?.failed || 0;
    ElMessage.success(
      `导入完成：新增 ${res?.created || 0}，更新 ${res?.updated || 0}` +
        (failed ? `，失败 ${failed}` : ''),
    );
    await load();
  } catch {
    ElMessage.error('导入失败');
  }
}

function openOaSync() {
  const today = new Date().toISOString().slice(0, 10);
  oaForm.provider = 'wecom';
  oaForm.range = [today, today];
  oaDlg.value = true;
}

async function submitOaSync() {
  if (!oaForm.range?.[0] || !oaForm.range?.[1]) {
    ElMessage.warning('请选择同步日期范围');
    return;
  }
  oaSyncing.value = true;
  try {
    const res = await syncHrAttendanceOaApi({
      provider: oaForm.provider,
      date_from: oaForm.range[0],
      date_to: oaForm.range[1],
    });
    ElMessage.success(
      `同步完成：新增 ${res?.created || 0}，更新 ${res?.updated || 0}，绑定 ${res?.bound_users || 0} 人`,
    );
    oaDlg.value = false;
    await load();
  } catch {
    ElMessage.error('同步失败（请检查企微/钉钉配置与员工绑定）');
  } finally {
    oaSyncing.value = false;
  }
}

onMounted(async () => {
  await loadOptions();
  await load();
});
</script>

<template>
  <Page
    title="出勤可报工时"
    description="按日维护可报工时；Excel 导入或从企微/钉钉打卡同步（不绑考勤硬件）"
  >
    <div class="mb-4 flex flex-wrap items-end gap-3">
      <ElSelect
        v-model="employeeFilter"
        clearable
        filterable
        placeholder="员工"
        style="width: 200px"
        @change="load"
      >
        <ElOption
          v-for="e in empOptions"
          :key="e.id"
          :label="`${e.code} ${e.name}`"
          :value="e.id"
        />
      </ElSelect>
      <ElDatePicker
        v-model="dateRange"
        type="daterange"
        value-format="YYYY-MM-DD"
        start-placeholder="起"
        end-placeholder="止"
        @change="load"
      />
      <ElButton type="primary" @click="load">查询</ElButton>
      <ElButton type="warning" @click="openOaSync">企微/钉钉同步</ElButton>
      <ElButton @click="downloadTemplate">下载导入模板</ElButton>
      <ElUpload :show-file-list="false" :http-request="onImport as any" accept=".xlsx">
        <ElButton type="success">导入 Excel</ElButton>
      </ElUpload>
    </div>

    <ElForm inline class="mb-4">
      <ElFormItem label="员工">
        <ElSelect v-model="form.employee_id" filterable style="width: 200px">
          <ElOption
            v-for="e in empOptions"
            :key="e.id"
            :label="`${e.code} ${e.name}`"
            :value="e.id"
          />
        </ElSelect>
      </ElFormItem>
      <ElFormItem label="日期">
        <ElDatePicker v-model="form.work_date" value-format="YYYY-MM-DD" />
      </ElFormItem>
      <ElFormItem label="可报工时">
        <ElInputNumber v-model="form.available_hours" :min="0" :max="24" :step="0.5" />
      </ElFormItem>
      <ElFormItem>
        <ElButton type="primary" @click="save">登记/覆盖</ElButton>
      </ElFormItem>
    </ElForm>

    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="work_date" label="日期" width="120" />
      <ElTableColumn prop="employee_code" label="工号" width="100" />
      <ElTableColumn prop="employee_name" label="姓名" width="120" />
      <ElTableColumn prop="available_hours" label="可报工时" width="110" />
      <ElTableColumn prop="remark" label="备注" min-width="160" />
      <ElTableColumn label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <ElButton link type="danger" @click="remove(row)">删除</ElButton>
        </template>
      </ElTableColumn>
    </ElTable>
    <div class="mt-2 text-sm text-gray-500">共 {{ total }} 条</div>

    <ElDialog v-model="oaDlg" title="从企微/钉钉同步打卡" width="480px">
      <div class="mb-3 text-xs text-gray-500">
        需先配置组织同步凭证，并将员工绑定系统账号（企微 UserId / 钉钉 ID）或手机号一致。
        两次及以上打卡按首末间隔计工时；仅一次打卡用默认可报工时。
      </div>
      <ElForm label-width="100px">
        <ElFormItem label="来源" required>
          <ElSelect v-model="oaForm.provider" style="width: 100%">
            <ElOption value="wecom" label="企业微信" />
            <ElOption value="dingtalk" label="钉钉" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="日期范围" required>
          <ElDatePicker
            v-model="oaForm.range"
            type="daterange"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="oaDlg = false">取消</ElButton>
        <ElButton type="primary" :loading="oaSyncing" @click="submitOaSync">同步</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

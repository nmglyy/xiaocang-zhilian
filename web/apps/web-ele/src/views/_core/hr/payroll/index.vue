<script lang="ts" setup>
import type { HrEmployeeOption } from '#/api/core/hr-employee';
import type { HrPayrollAccrual } from '#/api/core/hr-payroll';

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
  createHrPayrollApi,
  exportLaborPayrollDiffApi,
  getHrPayrollListApi,
  getLaborPayrollDiffApi,
  postHrPayrollApi,
  voidHrPayrollApi,
} from '#/api/core/hr-payroll';
import { applySocialToPayrollApi } from '#/api/core/hr-social-scheme';

defineOptions({ name: 'HrPayroll' });

const loading = ref(false);
const rows = ref<HrPayrollAccrual[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = ref(20);
const year = ref(new Date().getFullYear());
const month = ref(new Date().getMonth() + 1);
const empOptions = ref<HrEmployeeOption[]>([]);
const dlg = ref(false);
const diffDlg = ref(false);
const diffRows = ref<Array<Record<string, string>>>([]);
const diffTotal = reactive({ labor: '0', payroll: '0' });

const form = reactive({
  year: year.value,
  month: month.value,
  remark: '',
  lines: [
    {
      employee_id: '',
      amount: 0,
      social_personal: 0,
      social_company: 0,
      housing_personal: 0,
      housing_company: 0,
    },
  ] as Array<{
    employee_id: string;
    amount: number;
    social_personal: number;
    social_company: number;
    housing_personal: number;
    housing_company: number;
  }>,
});

function emptyLine() {
  return {
    employee_id: '',
    amount: 0,
    social_personal: 0,
    social_company: 0,
    housing_personal: 0,
    housing_company: 0,
  };
}

const statusMap: Record<string, { label: string; type: 'info' | 'success' | 'danger' }> = {
  draft: { label: '草稿', type: 'info' },
  posted: { label: '已过账', type: 'success' },
  void: { label: '已作废', type: 'danger' },
};

const yearOptions = computed(() => {
  const y = new Date().getFullYear();
  return [y - 1, y, y + 1];
});

async function load() {
  loading.value = true;
  try {
    const res = await getHrPayrollListApi({
      page: page.value,
      pageSize: pageSize.value,
      year: year.value,
      month: month.value,
    });
    rows.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载计提单失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  form.year = year.value;
  form.month = month.value;
  form.remark = '';
  form.lines = [emptyLine()];
  dlg.value = true;
}

function addLine() {
  form.lines.push(emptyLine());
}

async function submitCreate() {
  const lines = form.lines.filter((x) => x.employee_id && x.amount > 0);
  if (!lines.length) {
    ElMessage.warning('请至少录入一条有效明细');
    return;
  }
  try {
    await createHrPayrollApi({
      year: form.year,
      month: form.month,
      remark: form.remark || undefined,
      lines,
    });
    ElMessage.success('草稿已创建');
    dlg.value = false;
    await load();
  } catch {
    ElMessage.error('创建失败');
  }
}

async function applySocial(row: HrPayrollAccrual) {
  if (!row.id) return;
  await ElMessageBox.confirm(
    `按员工参保方案填充 ${row.number} 中四项均为 0 的明细？`,
    '按方案填充',
  );
  try {
    await applySocialToPayrollApi(row.id, false);
    ElMessage.success('已填充');
    await load();
  } catch {
    ElMessage.error('填充失败');
  }
}

async function postRow(row: HrPayrollAccrual) {
  if (!row.id) return;
  await ElMessageBox.confirm(`确认过账 ${row.number}？将生成 2211 凭证`, '过账');
  try {
    await postHrPayrollApi(row.id);
    ElMessage.success('已过账');
    await load();
  } catch {
    ElMessage.error('过账失败');
  }
}

async function voidRow(row: HrPayrollAccrual) {
  if (!row.id) return;
  await ElMessageBox.confirm(`确认作废 ${row.number}？`, '作废');
  await voidHrPayrollApi(row.id);
  ElMessage.success('已作废');
  await load();
}

async function showDiff() {
  try {
    const res = await getLaborPayrollDiffApi(year.value, month.value);
    diffRows.value = res.rows || [];
    diffTotal.labor = res.total_timesheet_labor;
    diffTotal.payroll = res.total_payroll;
    diffDlg.value = true;
  } catch {
    ElMessage.error('差异查询失败');
  }
}

async function exportDiff() {
  try {
    const res = await exportLaborPayrollDiffApi(year.value, month.value);
    if (res?.file_url) {
      window.open(res.file_url, '_blank');
    } else {
      ElMessage.success('已导出');
    }
  } catch {
    ElMessage.error('导出失败');
  }
}

onMounted(async () => {
  empOptions.value = (await getHrEmployeeOptionsApi()) || [];
  await load();
});
</script>

<template>
  <Page title="薪酬计提" description="期间计提 → 贷 2211（含单位社保/公积金）；可按方案填充">
    <div class="mb-4 flex flex-wrap items-center gap-3">
      <ElSelect v-model="year" style="width: 110px" @change="load">
        <ElOption v-for="y in yearOptions" :key="y" :label="`${y}年`" :value="y" />
      </ElSelect>
      <ElSelect v-model="month" style="width: 100px" @change="load">
        <ElOption v-for="m in 12" :key="m" :label="`${m}月`" :value="m" />
      </ElSelect>
      <ElButton type="primary" @click="openCreate">新建草稿</ElButton>
      <ElButton @click="showDiff">业人差异</ElButton>
      <ElButton @click="load">刷新</ElButton>
    </div>

    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="number" label="单号" width="140" />
      <ElTableColumn label="期间" width="100">
        <template #default="{ row }">
          {{ row.year }}-{{ String(row.month).padStart(2, '0') }}
        </template>
      </ElTableColumn>
      <ElTableColumn label="状态" width="100">
        <template #default="{ row }">
          <ElTag :type="statusMap[row.status]?.type || 'info'">
            {{ statusMap[row.status]?.label || row.status }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="total_amount" label="应发" width="100" />
      <ElTableColumn prop="personal_withholding" label="个人代扣" width="100" />
      <ElTableColumn prop="net_payable" label="实发" width="100" />
      <ElTableColumn prop="total_social_company" label="单位社保" width="100" />
      <ElTableColumn prop="total_housing_company" label="单位公积金" width="100" />
      <ElTableColumn prop="employer_burden" label="费用合计" width="100" />
      <ElTableColumn prop="voucher_id" label="凭证" min-width="160" show-overflow-tooltip />
      <ElTableColumn prop="remark" label="备注" min-width="120" />
      <ElTableColumn label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <ElButton
            v-if="row.status === 'draft'"
            link
            type="primary"
            @click="applySocial(row)"
          >
            按方案填充
          </ElButton>
          <ElButton
            v-if="row.status === 'draft'"
            link
            type="primary"
            @click="postRow(row)"
          >
            过账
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

    <ElDialog v-model="dlg" title="新建薪酬计提草稿" width="920px">
      <ElForm label-width="80px">
        <ElFormItem label="年">
          <ElInputNumber v-model="form.year" :min="2000" :max="2100" />
        </ElFormItem>
        <ElFormItem label="月">
          <ElInputNumber v-model="form.month" :min="1" :max="12" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" />
        </ElFormItem>
      </ElForm>
      <div class="mb-1 text-xs text-gray-500">
        社保可先填 0，保存后点「按方案填充」；单位社保/公积金进凭证费用侧
      </div>
      <div v-for="(line, idx) in form.lines" :key="idx" class="mb-2 flex flex-wrap gap-2">
        <ElSelect v-model="line.employee_id" filterable placeholder="员工" style="width: 180px">
          <ElOption
            v-for="e in empOptions"
            :key="e.id"
            :label="`${e.code} ${e.name}`"
            :value="e.id"
          />
        </ElSelect>
        <ElInputNumber v-model="line.amount" :min="0" :precision="2" placeholder="应发" />
        <ElInputNumber v-model="line.social_company" :min="0" :precision="2" placeholder="单位社保" />
        <ElInputNumber v-model="line.housing_company" :min="0" :precision="2" placeholder="单位公积金" />
        <ElInputNumber v-model="line.social_personal" :min="0" :precision="2" placeholder="个人社保" />
        <ElInputNumber v-model="line.housing_personal" :min="0" :precision="2" placeholder="个人公积金" />
      </div>
      <ElButton class="mb-2" @click="addLine">加一行</ElButton>
      <template #footer>
        <ElButton @click="dlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">保存草稿</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="diffDlg" title="业人差异" width="720px">
      <div class="mb-3 flex items-center justify-between text-sm">
        <span>报工人工合计 {{ diffTotal.labor }} / 计提合计 {{ diffTotal.payroll }}</span>
        <ElButton type="primary" size="small" @click="exportDiff">导出 Excel</ElButton>
      </div>
      <ElTable :data="diffRows" border max-height="400">
        <ElTableColumn prop="employee_code" label="工号" width="100" />
        <ElTableColumn prop="employee_name" label="姓名" width="100" />
        <ElTableColumn prop="timesheet_hours" label="报工时" width="90" />
        <ElTableColumn prop="timesheet_labor_cost" label="报工人工" width="110" />
        <ElTableColumn prop="payroll_amount" label="计提" width="110" />
        <ElTableColumn prop="diff" label="差异" width="110" />
      </ElTable>
    </ElDialog>
  </Page>
</template>

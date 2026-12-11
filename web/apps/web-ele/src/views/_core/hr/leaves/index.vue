<script lang="ts" setup>
import type { HrEmployeeOption } from '#/api/core/hr-employee';
import type { HrLeaveRecord } from '#/api/core/hr-leave';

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
  ElTag,
} from 'element-plus';

import { getHrEmployeeOptionsApi } from '#/api/core/hr-employee';
import {
  createHrLeaveApi,
  getHrLeaveListApi,
  syncHrLeaveFromOaApi,
  voidHrLeaveApi,
} from '#/api/core/hr-leave';

defineOptions({ name: 'HrLeave' });

const loading = ref(false);
const rows = ref<HrLeaveRecord[]>([]);
const total = ref(0);
const empOptions = ref<HrEmployeeOption[]>([]);
const employeeFilter = ref<string>();
const statusFilter = ref<string>();
const page = ref(1);
const pageSize = ref(20);

const form = reactive({
  employee_id: '',
  leave_date: new Date().toISOString().slice(0, 10),
  hours: 8,
  leave_type: 'personal',
});

const typeLabel: Record<string, string> = {
  annual: '年假',
  sick: '病假',
  personal: '事假',
  other: '其他',
};
const sourceLabel: Record<string, string> = {
  manual: '手工',
  wecom: '企微',
  dingtalk: '钉钉',
};

async function loadOptions() {
  empOptions.value = (await getHrEmployeeOptionsApi()) || [];
}

async function load() {
  loading.value = true;
  try {
    const res = await getHrLeaveListApi({
      page: page.value,
      pageSize: pageSize.value,
      employee_id: employeeFilter.value || undefined,
      status: statusFilter.value || undefined,
    });
    rows.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载请假失败');
  } finally {
    loading.value = false;
  }
}

async function save() {
  if (!form.employee_id || !form.leave_date) {
    ElMessage.warning('请选择员工与日期');
    return;
  }
  try {
    await createHrLeaveApi({
      employee_id: form.employee_id,
      leave_date: form.leave_date,
      hours: form.hours,
      leave_type: form.leave_type,
    });
    ElMessage.success('已登记并扣减可报工时');
    await load();
  } catch {
    ElMessage.error('登记失败');
  }
}

async function onVoid(row: HrLeaveRecord) {
  await ElMessageBox.confirm(`作废「${row.employee_name}」${row.leave_date} 请假？将回补可报工时`, '提示', {
    type: 'warning',
  });
  await voidHrLeaveApi(String(row.id));
  ElMessage.success('已作废');
  await load();
}

const oaDlg = ref(false);
const oaForm = reactive({
  provider: 'dingtalk' as 'wecom' | 'dingtalk',
  range: [] as string[],
});
const oaSyncing = ref(false);

async function runOaSync() {
  if (!oaForm.range || oaForm.range.length !== 2) {
    ElMessage.warning('请选择日期范围');
    return;
  }
  oaSyncing.value = true;
  try {
    const r = await syncHrLeaveFromOaApi({
      provider: oaForm.provider,
      date_from: oaForm.range[0],
      date_to: oaForm.range[1],
    });
    ElMessage.success(
      `同步完成：拉取 ${r.fetched}，新建 ${r.created}，跳过 ${r.skipped}，未匹配 ${r.unmatched}`,
    );
    oaDlg.value = false;
    await load();
  } catch {
    ElMessage.error('同步失败');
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
    title="请假管理"
    description="手工或从企微/钉钉同步请假，自动扣减当日可报工时"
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
      <ElSelect v-model="statusFilter" clearable placeholder="状态" style="width: 120px" @change="load">
        <ElOption label="生效" value="active" />
        <ElOption label="作废" value="void" />
      </ElSelect>
      <ElButton type="primary" @click="load">查询</ElButton>
      <ElButton type="warning" @click="oaDlg = true">企微/钉钉同步</ElButton>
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
        <ElDatePicker v-model="form.leave_date" value-format="YYYY-MM-DD" />
      </ElFormItem>
      <ElFormItem label="工时">
        <ElInputNumber v-model="form.hours" :min="0.5" :max="24" :step="0.5" />
      </ElFormItem>
      <ElFormItem label="类型">
        <ElSelect v-model="form.leave_type" style="width: 120px">
          <ElOption label="事假" value="personal" />
          <ElOption label="年假" value="annual" />
          <ElOption label="病假" value="sick" />
          <ElOption label="其他" value="other" />
        </ElSelect>
      </ElFormItem>
      <ElFormItem>
        <ElButton type="primary" @click="save">登记请假</ElButton>
      </ElFormItem>
    </ElForm>

    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="leave_date" label="日期" width="120" />
      <ElTableColumn prop="employee_code" label="工号" width="100" />
      <ElTableColumn prop="employee_name" label="姓名" width="120" />
      <ElTableColumn prop="hours" label="工时" width="80" />
      <ElTableColumn label="类型" width="90">
        <template #default="{ row }">
          {{ typeLabel[row.leave_type] || row.leave_type }}
        </template>
      </ElTableColumn>
      <ElTableColumn label="来源" width="90">
        <template #default="{ row }">
          {{ sourceLabel[row.source] || row.source }}
        </template>
      </ElTableColumn>
      <ElTableColumn label="状态" width="90">
        <template #default="{ row }">
          <ElTag :type="row.status === 'void' ? 'info' : 'success'" size="small">
            {{ row.status === 'void' ? '作废' : '生效' }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="remark" label="备注" min-width="140" />
      <ElTableColumn label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <ElButton
            v-if="row.status === 'active'"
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

    <ElDialog v-model="oaDlg" title="从企微/钉钉同步请假" width="480px">
      <p class="mb-3 text-sm text-gray-500">
        拉取已审批请假并扣减可报工时；同一外部单号幂等。需先组织同步并绑定员工账号。
      </p>
      <ElForm label-width="96px">
        <ElFormItem label="来源" required>
          <ElSelect v-model="oaForm.provider" class="w-full">
            <ElOption value="dingtalk" label="钉钉" />
            <ElOption value="wecom" label="企业微信" />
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
        <ElButton type="primary" :loading="oaSyncing" @click="runOaSync">同步</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

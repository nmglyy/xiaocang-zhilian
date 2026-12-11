<script lang="ts" setup>
import type { HrEmployeeOption } from '#/api/core/hr-employee';
import type { HrLaborContract } from '#/api/core/hr-contract';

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

import {
  activateHrContractApi,
  createHrContractApi,
  getHrContractListApi,
  getHrExpiringContractsApi,
  terminateHrContractApi,
  voidHrContractApi,
} from '#/api/core/hr-contract';
import { getHrEmployeeOptionsApi } from '#/api/core/hr-employee';
import { pushHrContractExpiringApi } from '#/api/core/hr-oa-notify';

defineOptions({ name: 'HrContract' });

const loading = ref(false);
const rows = ref<HrLaborContract[]>([]);
const total = ref(0);
const expiring = ref<HrLaborContract[]>([]);
const empOptions = ref<HrEmployeeOption[]>([]);
const statusFilter = ref<string>();
const page = ref(1);
const pageSize = ref(20);
const dlg = ref(false);

const form = reactive({
  employee_id: '',
  contract_type: 'fixed',
  start_date: new Date().toISOString().slice(0, 10),
  end_date: '',
  party_a: '',
  position_name: '',
  probation_months: 0,
  remark: '',
  activate: true,
});

const typeLabel: Record<string, string> = {
  fixed: '固定期限',
  open: '无固定期限',
  internship: '实习/见习',
  other: '其他',
};
const statusLabel: Record<string, string> = {
  draft: '草稿',
  active: '履行中',
  expired: '已到期',
  terminated: '已解除',
  void: '作废',
};
const statusType: Record<string, string> = {
  draft: 'info',
  active: 'success',
  expired: 'warning',
  terminated: 'danger',
  void: 'info',
};

async function load() {
  loading.value = true;
  try {
    const res = await getHrContractListApi({
      page: page.value,
      pageSize: pageSize.value,
      status: statusFilter.value || undefined,
    });
    rows.value = res.items || [];
    total.value = res.total || 0;
    expiring.value = (await getHrExpiringContractsApi(30)) || [];
  } catch {
    ElMessage.error('加载合同失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  Object.assign(form, {
    employee_id: '',
    contract_type: 'fixed',
    start_date: new Date().toISOString().slice(0, 10),
    end_date: '',
    party_a: '',
    position_name: '',
    probation_months: 0,
    remark: '',
    activate: true,
  });
  dlg.value = true;
}

async function submit() {
  if (!form.employee_id || !form.start_date) {
    ElMessage.warning('请选择员工与开始日期');
    return;
  }
  if (form.contract_type === 'fixed' && !form.end_date) {
    ElMessage.warning('固定期限须填写结束日期');
    return;
  }
  try {
    await createHrContractApi({
      employee_id: form.employee_id,
      contract_type: form.contract_type,
      start_date: form.start_date,
      end_date: form.end_date || undefined,
      party_a: form.party_a,
      position_name: form.position_name,
      probation_months: form.probation_months,
      remark: form.remark || undefined,
      activate: form.activate,
    });
    ElMessage.success('已登记');
    dlg.value = false;
    await load();
  } catch {
    ElMessage.error('登记失败');
  }
}

async function onActivate(row: HrLaborContract) {
  await activateHrContractApi(String(row.id));
  ElMessage.success('已生效');
  await load();
}

async function onTerminate(row: HrLaborContract) {
  const { value } = await ElMessageBox.prompt('解除原因（可选）', '解除合同', {
    inputPlaceholder: '协商解除 / 到期不续等',
    confirmButtonText: '确认解除',
  });
  await terminateHrContractApi(String(row.id), { reason: value || '' });
  ElMessage.success('已解除');
  await load();
}

async function onVoid(row: HrLaborContract) {
  await ElMessageBox.confirm(`作废合同「${row.number}」？`, '提示', { type: 'warning' });
  await voidHrContractApi(String(row.id));
  ElMessage.success('已作废');
  await load();
}

async function onPushExpiring() {
  await ElMessageBox.confirm(
    '将向绑定账号推送近 30 天即将到期合同的企微/钉钉/站内卡片（需开启 hr_oa_notify）',
    '推送到期提醒',
    { type: 'warning' },
  );
  try {
    const res = await pushHrContractExpiringApi(30);
    if (!res?.enabled) {
      ElMessage.warning('人事 OA 通知未开启（系统配置 hr_oa_notify.enabled）');
      return;
    }
    ElMessage.success(`已扫描 ${res.contracts} 份，触达 ${res.notified} 份`);
  } catch {
    ElMessage.error('推送失败');
  }
}

onMounted(async () => {
  empOptions.value = (await getHrEmployeeOptionsApi()) || [];
  await load();
});
</script>

<template>
  <Page title="劳动合同" description="登记固定/无固定期限合同；即将到期提醒；一人同时仅一份履行中合同">
    <div v-if="expiring.length" class="mb-3 text-sm text-amber-600">
      近 30 天即将到期 {{ expiring.length }} 份：
      {{ expiring.map((x) => `${x.employee_name}(${x.end_date})`).join('、') }}
    </div>
    <div class="mb-4 flex flex-wrap items-center gap-3">
      <ElSelect v-model="statusFilter" clearable placeholder="状态" style="width: 140px" @change="load">
        <ElOption label="草稿" value="draft" />
        <ElOption label="履行中" value="active" />
        <ElOption label="已到期" value="expired" />
        <ElOption label="已解除" value="terminated" />
        <ElOption label="作废" value="void" />
      </ElSelect>
      <ElButton type="primary" @click="load">查询</ElButton>
      <ElButton type="success" @click="openCreate">新建合同</ElButton>
      <ElButton @click="onPushExpiring">推送到期提醒</ElButton>
    </div>

    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="number" label="合同编号" width="120" />
      <ElTableColumn prop="employee_code" label="工号" width="100" />
      <ElTableColumn prop="employee_name" label="姓名" width="100" />
      <ElTableColumn label="类型" width="110">
        <template #default="{ row }">
          {{ typeLabel[row.contract_type] || row.contract_type }}
        </template>
      </ElTableColumn>
      <ElTableColumn prop="start_date" label="开始" width="110" />
      <ElTableColumn prop="end_date" label="结束" width="110" />
      <ElTableColumn prop="probation_months" label="试用月" width="80" />
      <ElTableColumn prop="position_name" label="岗位" min-width="100" />
      <ElTableColumn label="状态" width="90">
        <template #default="{ row }">
          <ElTag :type="(statusType[row.status] as any) || 'info'" size="small">
            {{ statusLabel[row.status] || row.status }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <ElButton
            v-if="row.status === 'draft'"
            link
            type="primary"
            @click="onActivate(row)"
          >
            生效
          </ElButton>
          <ElButton
            v-if="row.status === 'active' || row.status === 'expired'"
            link
            type="warning"
            @click="onTerminate(row)"
          >
            解除
          </ElButton>
          <ElButton
            v-if="row.status === 'draft' || row.status === 'active'"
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

    <ElDialog v-model="dlg" title="新建劳动合同" width="520px" destroy-on-close>
      <ElForm label-width="100px">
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
        <ElFormItem label="类型">
          <ElSelect v-model="form.contract_type" class="w-full">
            <ElOption label="固定期限" value="fixed" />
            <ElOption label="无固定期限" value="open" />
            <ElOption label="实习/见习" value="internship" />
            <ElOption label="其他" value="other" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="开始日期" required>
          <ElDatePicker v-model="form.start_date" value-format="YYYY-MM-DD" class="w-full" />
        </ElFormItem>
        <ElFormItem label="结束日期">
          <ElDatePicker v-model="form.end_date" value-format="YYYY-MM-DD" class="w-full" />
        </ElFormItem>
        <ElFormItem label="用人单位">
          <ElInput v-model="form.party_a" />
        </ElFormItem>
        <ElFormItem label="岗位">
          <ElInput v-model="form.position_name" />
        </ElFormItem>
        <ElFormItem label="试用期月数">
          <ElInputNumber v-model="form.probation_months" :min="0" :max="36" class="w-full" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dlg = false">取消</ElButton>
        <ElButton type="primary" @click="submit">保存并生效</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

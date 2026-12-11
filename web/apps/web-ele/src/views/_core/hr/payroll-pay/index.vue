<script lang="ts" setup>
import type { HrPayrollAccrual } from '#/api/core/hr-payroll';
import type { HrPayrollPayment } from '#/api/core/hr-payroll-pay';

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

import { getAccountOptionsApi } from '#/api/core/erp-base';
import { getHrPayrollListApi } from '#/api/core/hr-payroll';
import {
  createHrPayrollPaymentApi,
  getHrAccrualPayableApi,
  getHrPayrollPaymentListApi,
  postHrPayrollPaymentApi,
  voidHrPayrollPaymentApi,
} from '#/api/core/hr-payroll-pay';

defineOptions({ name: 'HrPayrollPay' });

const loading = ref(false);
const rows = ref<HrPayrollPayment[]>([]);
const total = ref(0);
const accruals = ref<HrPayrollAccrual[]>([]);
const accounts = ref<Array<{ id: string; name: string }>>([]);
const dlg = ref(false);
const remain = ref(0);
const payableInfo = reactive({
  total_amount: 0,
  personal_withholding: 0,
  net_payable: 0,
});

const form = reactive({
  accrual_id: '',
  account_id: '',
  amount: 0,
  pay_date: new Date().toISOString().slice(0, 10),
  auto_post: true,
});

const statusMap: Record<string, { label: string; type: 'info' | 'success' | 'danger' }> = {
  draft: { label: '草稿', type: 'info' },
  posted: { label: '已发放', type: 'success' },
  void: { label: '已作废', type: 'danger' },
};

async function load() {
  loading.value = true;
  try {
    const res = await getHrPayrollPaymentListApi({ page: 1, pageSize: 50 });
    rows.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载发放单失败');
  } finally {
    loading.value = false;
  }
}

async function openCreate() {
  const list = await getHrPayrollListApi({ page: 1, pageSize: 100 });
  accruals.value = (list.items || []).filter((x) => x.status === 'posted');
  const opts = await getAccountOptionsApi();
  accounts.value = (opts || []).map((a: any) => ({ id: a.id, name: a.name }));
  form.accrual_id = '';
  form.account_id = '';
  form.amount = 0;
  remain.value = 0;
  payableInfo.total_amount = 0;
  payableInfo.personal_withholding = 0;
  payableInfo.net_payable = 0;
  dlg.value = true;
}

async function onAccrualChange(id: string) {
  if (!id) return;
  const info = await getHrAccrualPayableApi(id);
  payableInfo.total_amount = Number(info.total_amount || 0);
  payableInfo.personal_withholding = Number(info.personal_withholding || 0);
  payableInfo.net_payable = Number(info.net_payable || 0);
  remain.value = Number(info.remaining || 0);
  form.amount = remain.value;
}

async function submit() {
  if (!form.accrual_id || !form.account_id || form.amount <= 0) {
    ElMessage.warning('请完整填写发放信息');
    return;
  }
  try {
    await createHrPayrollPaymentApi({
      accrual_id: form.accrual_id,
      account_id: form.account_id,
      amount: form.amount,
      pay_date: form.pay_date,
      auto_post: form.auto_post,
    });
    ElMessage.success('发放已创建');
    dlg.value = false;
    await load();
  } catch {
    ElMessage.error('创建失败');
  }
}

async function postRow(row: HrPayrollPayment) {
  if (!row.id) return;
  await ElMessageBox.confirm(`确认过账发放 ${row.number}？`, '过账');
  await postHrPayrollPaymentApi(row.id);
  ElMessage.success('已过账');
  await load();
}

async function voidRow(row: HrPayrollPayment) {
  if (!row.id) return;
  await ElMessageBox.confirm(`确认作废 ${row.number}？`, '作废');
  await voidHrPayrollPaymentApi(row.id);
  ElMessage.success('已作废');
  await load();
}

onMounted(load);
</script>

<template>
  <Page title="薪酬发放" description="按实发冲减 2211（应发 − 个人代扣），出资金日记账">
    <div class="mb-4">
      <ElButton type="primary" @click="openCreate">新建发放</ElButton>
      <ElButton class="ml-2" @click="load">刷新</ElButton>
    </div>
    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="number" label="单号" width="140" />
      <ElTableColumn prop="accrual_number" label="计提单" width="140" />
      <ElTableColumn prop="account_name" label="账户" width="140" />
      <ElTableColumn prop="pay_date" label="日期" width="120" />
      <ElTableColumn prop="amount" label="金额" width="120" />
      <ElTableColumn label="状态" width="100">
        <template #default="{ row }">
          <ElTag :type="statusMap[row.status]?.type || 'info'">
            {{ statusMap[row.status]?.label || row.status }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="voucher_id" label="凭证" min-width="140" show-overflow-tooltip />
      <ElTableColumn label="操作" width="160" fixed="right">
        <template #default="{ row }">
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

    <ElDialog v-model="dlg" title="新建薪酬发放" width="520px">
      <ElForm label-width="90px">
        <ElFormItem label="计提单">
          <ElSelect
            v-model="form.accrual_id"
            filterable
            style="width: 100%"
            @change="onAccrualChange"
          >
            <ElOption
              v-for="a in accruals"
              :key="a.id"
              :label="`${a.number} (${a.year}-${String(a.month).padStart(2, '0')})`"
              :value="a.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="应发/代扣/实发">
          <span class="text-sm">
            {{ payableInfo.total_amount }} / {{ payableInfo.personal_withholding }} /
            {{ payableInfo.net_payable }}
          </span>
        </ElFormItem>
        <ElFormItem label="可发余额">
          <span>{{ remain }}</span>
        </ElFormItem>
        <ElFormItem label="付款账户">
          <ElSelect v-model="form.account_id" filterable style="width: 100%">
            <ElOption
              v-for="a in accounts"
              :key="a.id"
              :label="a.name"
              :value="a.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="金额">
          <ElInputNumber v-model="form.amount" :min="0" :precision="2" />
        </ElFormItem>
        <ElFormItem label="日期">
          <ElDatePicker v-model="form.pay_date" value-format="YYYY-MM-DD" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dlg = false">取消</ElButton>
        <ElButton type="primary" @click="submit">保存并过账</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

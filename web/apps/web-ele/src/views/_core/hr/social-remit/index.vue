<script lang="ts" setup>
import type { HrPayrollAccrual } from '#/api/core/hr-payroll';
import type { HrSocialRemittance } from '#/api/core/hr-social-remit';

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
  createHrSocialRemittanceApi,
  getHrAccrualRemittanceApi,
  getHrSocialRemittanceListApi,
  postHrSocialRemittanceApi,
  voidHrSocialRemittanceApi,
} from '#/api/core/hr-social-remit';

defineOptions({ name: 'HrSocialRemit' });

const loading = ref(false);
const rows = ref<HrSocialRemittance[]>([]);
const total = ref(0);
const accruals = ref<HrPayrollAccrual[]>([]);
const accounts = ref<Array<{ id: string; name: string }>>([]);
const dlg = ref(false);
const remain = ref(0);
const remitInfo = reactive({
  remittance_base: 0,
  total_social_company: 0,
  total_housing_company: 0,
  total_social_personal: 0,
  total_housing_personal: 0,
});

const form = reactive({
  accrual_id: '',
  account_id: '',
  amount: 0,
  remit_date: new Date().toISOString().slice(0, 10),
  auto_post: true,
});

const statusMap: Record<string, { label: string; type: 'info' | 'success' | 'danger' }> = {
  draft: { label: '草稿', type: 'info' },
  posted: { label: '已缴纳', type: 'success' },
  void: { label: '已作废', type: 'danger' },
};

async function load() {
  loading.value = true;
  try {
    const res = await getHrSocialRemittanceListApi({ page: 1, pageSize: 50 });
    rows.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载缴纳单失败');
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
  remitInfo.remittance_base = 0;
  remitInfo.total_social_company = 0;
  remitInfo.total_housing_company = 0;
  remitInfo.total_social_personal = 0;
  remitInfo.total_housing_personal = 0;
  dlg.value = true;
}

async function onAccrualChange(id: string) {
  if (!id) return;
  const info = await getHrAccrualRemittanceApi(id);
  remitInfo.remittance_base = Number(info.remittance_base || 0);
  remitInfo.total_social_company = Number(info.total_social_company || 0);
  remitInfo.total_housing_company = Number(info.total_housing_company || 0);
  remitInfo.total_social_personal = Number(info.total_social_personal || 0);
  remitInfo.total_housing_personal = Number(info.total_housing_personal || 0);
  remain.value = Number(info.remaining || 0);
  form.amount = remain.value;
}

async function submit() {
  if (!form.accrual_id || !form.account_id || form.amount <= 0) {
    ElMessage.warning('请完整填写缴纳信息');
    return;
  }
  try {
    await createHrSocialRemittanceApi({
      accrual_id: form.accrual_id,
      account_id: form.account_id,
      amount: form.amount,
      remit_date: form.remit_date,
      auto_post: form.auto_post,
    });
    ElMessage.success('缴纳已创建');
    dlg.value = false;
    await load();
  } catch {
    ElMessage.error('创建失败');
  }
}

async function postRow(row: HrSocialRemittance) {
  if (!row.id) return;
  await ElMessageBox.confirm(`确认过账缴纳 ${row.number}？`, '过账');
  await postHrSocialRemittanceApi(row.id);
  ElMessage.success('已过账');
  await load();
}

async function voidRow(row: HrSocialRemittance) {
  if (!row.id) return;
  await ElMessageBox.confirm(`确认作废 ${row.number}？`, '作废');
  await voidHrSocialRemittanceApi(row.id);
  ElMessage.success('已作废');
  await load();
}

onMounted(load);
</script>

<template>
  <Page
    title="社保公积金缴纳"
    description="清缴 2211 留存（单位社保公积金 + 个人代扣），出资金日记账"
  >
    <div class="mb-4">
      <ElButton type="primary" @click="openCreate">新建缴纳</ElButton>
      <ElButton class="ml-2" @click="load">刷新</ElButton>
    </div>
    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="number" label="单号" width="140" />
      <ElTableColumn prop="accrual_number" label="计提单" width="140" />
      <ElTableColumn prop="account_name" label="账户" width="140" />
      <ElTableColumn prop="remit_date" label="日期" width="120" />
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

    <ElDialog v-model="dlg" title="新建社保公积金缴纳" width="560px">
      <ElForm label-width="100px">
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
        <ElFormItem label="清缴构成">
          <span class="text-sm text-gray-600">
            单位 {{ remitInfo.total_social_company }}+{{ remitInfo.total_housing_company }}
            / 个人 {{ remitInfo.total_social_personal }}+{{ remitInfo.total_housing_personal }}
            = 基数 {{ remitInfo.remittance_base }}
          </span>
        </ElFormItem>
        <ElFormItem label="可清缴余额">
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
          <ElDatePicker v-model="form.remit_date" value-format="YYYY-MM-DD" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dlg = false">取消</ElButton>
        <ElButton type="primary" @click="submit">保存并过账</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

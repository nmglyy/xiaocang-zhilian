<script lang="ts" setup>
import type { AccountSubject, JournalEntry } from '#/api/core/erp-ledger';

import { computed, onMounted, reactive, ref } from 'vue';
import { useRoute } from 'vue-router';

import { Page } from '@vben/common-ui';
import { Plus, Refresh } from '@vben/icons';

import {
  ElButton,
  ElDatePicker,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
} from 'element-plus';

import {
  createJournalApi,
  getAllLedgerSubjectsApi,
  getJournalsApi,
} from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpJournals' });

const route = useRoute();
const defaultType = computed(() =>
  String(route.path).includes('bank') ? 'bank' : 'cash',
);

const loading = ref(false);
const rows = ref<JournalEntry[]>([]);
const subjects = ref<AccountSubject[]>([]);
const createVisible = ref(false);
const form = reactive({
  journal_type: 'cash',
  entry_date: new Date(),
  direction: 'in',
  amount: 0,
  counterparty: '',
  summary: '',
  subject_id: '',
  bank_account_name: '',
  auto_voucher: true,
});

function formatDate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function normalizeList(data: any): JournalEntry[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  return [];
}

async function loadData() {
  loading.value = true;
  try {
    const data = await getJournalsApi({
      journal_type: defaultType.value,
      page: 1,
      size: 100,
    });
    rows.value = normalizeList(data);
  } catch (error) {
    console.error(error);
    ElMessage.error('加载日记账失败');
  } finally {
    loading.value = false;
  }
}

async function openCreate() {
  form.journal_type = defaultType.value;
  form.entry_date = new Date();
  form.direction = 'in';
  form.amount = 0;
  form.counterparty = '';
  form.summary = '';
  form.subject_id = '';
  form.bank_account_name = '';
  form.auto_voucher = true;
  try {
    subjects.value = await getAllLedgerSubjectsApi(true);
  } catch (error) {
    console.error(error);
  }
  createVisible.value = true;
}

async function submitCreate() {
  if (!form.amount || form.amount <= 0) {
    ElMessage.warning('请填写金额');
    return;
  }
  try {
    await createJournalApi({
      journal_type: form.journal_type,
      entry_date: formatDate(form.entry_date),
      direction: form.direction,
      amount: Number(form.amount),
      counterparty: form.counterparty,
      summary: form.summary,
      subject_id: form.subject_id || undefined,
      bank_account_name: form.bank_account_name,
      auto_voucher: form.auto_voucher,
    });
    ElMessage.success('已登记日记账');
    createVisible.value = false;
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex items-center gap-2">
        <h3 class="mr-2 text-base font-medium">
          {{ defaultType === 'bank' ? '银行日记账' : '现金日记账' }}
        </h3>
        <ElButton type="primary" @click="loadData">
          <Refresh class="mr-1 size-4" />
          刷新
        </ElButton>
        <ElButton type="success" @click="openCreate">
          <Plus class="mr-1 size-4" />
          登记
        </ElButton>
      </div>

      <ElTable v-loading="loading" :data="rows" border stripe>
        <ElTableColumn prop="entry_date" label="日期" width="120" />
        <ElTableColumn label="收支" width="80">
          <template #default="{ row }">
            {{ row.direction === 'in' ? '收入' : '支出' }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="counterparty" label="对方" min-width="140" />
        <ElTableColumn prop="summary" label="摘要" min-width="160" />
        <ElTableColumn label="金额" width="120" align="right">
          <template #default="{ row }">{{ Number(row.amount || 0).toFixed(2) }}</template>
        </ElTableColumn>
        <ElTableColumn prop="bank_account_name" label="银行账户" width="140" />
        <ElTableColumn prop="voucher_id" label="凭证" width="120" show-overflow-tooltip />
      </ElTable>
    </div>

    <ElDialog v-model="createVisible" title="登记日记账" width="480px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="日期">
          <ElDatePicker v-model="form.entry_date" type="date" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="收支">
          <ElSelect v-model="form.direction" style="width: 100%">
            <ElOption label="收入" value="in" />
            <ElOption label="支出" value="out" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="金额">
          <ElInputNumber v-model="form.amount" :min="0" :precision="2" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="对方">
          <ElInput v-model="form.counterparty" />
        </ElFormItem>
        <ElFormItem label="摘要">
          <ElInput v-model="form.summary" />
        </ElFormItem>
        <ElFormItem label="对方科目">
          <ElSelect v-model="form.subject_id" clearable filterable style="width: 100%">
            <ElOption
              v-for="s in subjects"
              :key="s.id"
              :label="`${s.code} ${s.name}`"
              :value="s.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="form.journal_type === 'bank'" label="银行账户">
          <ElInput v-model="form.bank_account_name" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">保存并生成凭证</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

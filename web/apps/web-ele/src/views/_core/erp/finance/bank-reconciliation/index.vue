<script lang="ts" setup>
import { computed, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Refresh } from '@vben/icons';

import {
  ElAlert,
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
  ElTag,
  ElUpload,
} from 'element-plus';

import {
  autoMatchBankStatementsApi,
  createBankStatementApi,
  getBankReconciliationApi,
  getBankStatementsApi,
  getJournalsApi,
  importBankStatementsApi,
  matchBankStatementApi,
  unmatchBankStatementApi,
} from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpBankReconciliation' });

const loading = ref(false);
const autoMatching = ref(false);
const year = ref(new Date().getFullYear());
const month = ref(new Date().getMonth() + 1);
const rows = ref<any[]>([]);
const summary = ref<null | Record<string, any>>(null);
const createVisible = ref(false);
const matchVisible = ref(false);
const matchLineId = ref('');
const journals = ref<any[]>([]);
const journalId = ref('');

const form = reactive({
  entry_date: new Date(),
  direction: 'in',
  amount: 0,
  summary: '',
  counterparty: '',
  bank_account_name: '',
});

function fmt(value: any): string {
  return Number(value || 0).toFixed(2);
}

/** 调节表左右两栏，任一侧不平都要显式提示，不能只靠出纳心算 */
const statementSide = computed(() => summary.value?.statement || {});
const bookSide = computed(() => summary.value?.book || {});
const balanced = computed(() => summary.value?.balanced !== false);

function formatDate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

async function loadData() {
  loading.value = true;
  try {
    const [list, sum] = await Promise.all([
      getBankStatementsApi({ year: year.value, month: month.value }),
      getBankReconciliationApi(year.value, month.value),
    ]);
    rows.value = Array.isArray(list) ? list : [];
    summary.value = sum || null;
  } catch (error) {
    console.error(error);
    ElMessage.error('加载银行对账失败');
  } finally {
    loading.value = false;
  }
}

async function submitCreate() {
  try {
    await createBankStatementApi({
      ...form,
      entry_date: formatDate(form.entry_date as Date),
    });
    ElMessage.success('对账单已录入');
    createVisible.value = false;
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function runAutoMatch() {
  autoMatching.value = true;
  try {
    const result: any = await autoMatchBankStatementsApi({
      year: year.value,
      month: month.value,
      date_tolerance_days: 3,
    });
    ElMessage.success(result?.message || '自动勾对完成');
    await loadData();
  } catch (error) {
    console.error(error);
  } finally {
    autoMatching.value = false;
  }
}

async function openMatch(row: any) {
  matchLineId.value = row.id;
  journalId.value = '';
  matchVisible.value = true;
  try {
    const data: any = await getJournalsApi({
      journal_type: 'bank',
      page: 1,
      size: 100,
    });
    journals.value = Array.isArray(data)
      ? data
      : data?.items || data?.results || [];
  } catch (error) {
    console.error(error);
  }
}

async function submitMatch() {
  if (!journalId.value) {
    ElMessage.warning('请选择日记账');
    return;
  }
  try {
    await matchBankStatementApi(matchLineId.value, journalId.value);
    ElMessage.success('勾对成功');
    matchVisible.value = false;
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function cancelMatch(row: any) {
  try {
    await unmatchBankStatementApi(row.id);
    ElMessage.success('已取消勾对');
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function onImportStatements(file: File) {
  try {
    const result: any = await importBankStatementsApi(file);
    ElMessage.success(
      `导入完成：成功 ${result?.success_count || 0}，失败 ${result?.error_count || 0}`,
    );
    await loadData();
  } catch (error) {
    console.error(error);
  }
  return false;
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <span class="text-sm">年</span>
        <ElInputNumber
          v-model="year"
          :min="2000"
          :max="2100"
          controls-position="right"
        />
        <span class="text-sm">月</span>
        <ElInputNumber
          v-model="month"
          :min="1"
          :max="12"
          controls-position="right"
        />
        <ElButton type="primary" @click="loadData">
          <Refresh class="mr-1 size-4" />
          查询
        </ElButton>
        <ElButton
          type="primary"
          plain
          :loading="autoMatching"
          @click="runAutoMatch"
        >
          自动勾对
        </ElButton>
        <ElButton type="success" @click="createVisible = true">
          <Plus class="mr-1 size-4" />
          录入对账单
        </ElButton>
        <ElUpload
          :show-file-list="false"
          :before-upload="onImportStatements"
          accept=".xlsx,.xls"
        >
          <ElButton>导入对账单</ElButton>
        </ElUpload>
      </div>

      <ElAlert
        v-if="summary && !balanced"
        type="error"
        :closable="false"
        show-icon
        :title="`调节后仍相差 ${fmt(summary.diff)}`"
        :description="summary.hint"
      />
      <ElAlert
        v-else-if="summary && balanced"
        type="success"
        :closable="false"
        show-icon
        title="调节后余额已勾平"
      />

      <!-- 银行存款余额调节表：对账单侧 / 账面侧 两栏对照 -->
      <div v-if="summary" class="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <div class="rounded border">
          <div class="border-b bg-gray-50 px-3 py-2 text-sm font-medium">
            银行对账单侧
          </div>
          <div class="divide-y text-sm">
            <div class="flex justify-between px-3 py-2">
              <span>银行对账单余额</span>
              <span class="font-mono">{{ fmt(statementSide.closing) }}</span>
            </div>
            <div class="flex justify-between px-3 py-2">
              <span>
                加：企业已收、银行未收
                <ElTag size="small" type="info">
                  {{ summary.book_in_bank_not?.count ?? 0 }} 笔
                </ElTag>
              </span>
              <span class="font-mono text-green-600">
                +{{ fmt(summary.book_in_bank_not?.amount) }}
              </span>
            </div>
            <div class="flex justify-between px-3 py-2">
              <span>
                减：企业已付、银行未付
                <ElTag size="small" type="info">
                  {{ summary.book_out_bank_not?.count ?? 0 }} 笔
                </ElTag>
              </span>
              <span class="font-mono text-red-600">
                -{{ fmt(summary.book_out_bank_not?.amount) }}
              </span>
            </div>
            <div class="flex justify-between bg-gray-50 px-3 py-2 font-medium">
              <span>调节后余额</span>
              <span class="font-mono">{{
                fmt(summary.adjusted_statement)
              }}</span>
            </div>
          </div>
        </div>

        <div class="rounded border">
          <div class="border-b bg-gray-50 px-3 py-2 text-sm font-medium">
            企业账面侧
          </div>
          <div class="divide-y text-sm">
            <div class="flex justify-between px-3 py-2">
              <span>企业银行存款账面余额</span>
              <span class="font-mono">{{ fmt(bookSide.closing) }}</span>
            </div>
            <div class="flex justify-between px-3 py-2">
              <span>
                加：银行已收、企业未收
                <ElTag size="small" type="info">
                  {{ summary.bank_in_book_not?.count ?? 0 }} 笔
                </ElTag>
              </span>
              <span class="font-mono text-green-600">
                +{{ fmt(summary.bank_in_book_not?.amount) }}
              </span>
            </div>
            <div class="flex justify-between px-3 py-2">
              <span>
                减：银行已付、企业未付
                <ElTag size="small" type="info">
                  {{ summary.bank_out_book_not?.count ?? 0 }} 笔
                </ElTag>
              </span>
              <span class="font-mono text-red-600">
                -{{ fmt(summary.bank_out_book_not?.amount) }}
              </span>
            </div>
            <div class="flex justify-between bg-gray-50 px-3 py-2 font-medium">
              <span>调节后余额</span>
              <span class="font-mono">{{ fmt(summary.adjusted_book) }}</span>
            </div>
          </div>
        </div>
      </div>

      <ElTable v-loading="loading" :data="rows" border stripe>
        <ElTableColumn prop="entry_date" label="日期" width="120" />
        <ElTableColumn label="收支" width="80">
          <template #default="{ row }">
            {{ row.direction === 'in' ? '收入' : '支出' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="金额" width="120" align="right">
          <template #default="{ row }">{{ fmt(row.amount) }}</template>
        </ElTableColumn>
        <ElTableColumn prop="summary" label="摘要" min-width="140" />
        <ElTableColumn prop="counterparty" label="对方" width="140" />
        <ElTableColumn label="状态" width="100">
          <template #default="{ row }">
            <ElTag :type="row.is_matched ? 'success' : 'warning'" size="small">
              {{ row.is_matched ? '已勾对' : '未勾对' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <ElButton
              v-if="!row.is_matched"
              link
              type="primary"
              @click="openMatch(row)"
            >
              勾对
            </ElButton>
            <ElButton v-else link type="danger" @click="cancelMatch(row)">
              取消勾对
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </div>

    <ElDialog v-model="createVisible" title="录入银行对账单" width="480px">
      <ElForm label-width="90px">
        <ElFormItem label="日期">
          <ElDatePicker v-model="form.entry_date" type="date" class="w-full" />
        </ElFormItem>
        <ElFormItem label="收支">
          <ElSelect v-model="form.direction" class="w-full">
            <ElOption label="收入" value="in" />
            <ElOption label="支出" value="out" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="金额">
          <ElInputNumber
            v-model="form.amount"
            :min="0"
            :precision="2"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="摘要">
          <ElInput v-model="form.summary" />
        </ElFormItem>
        <ElFormItem label="对方">
          <ElInput v-model="form.counterparty" />
        </ElFormItem>
        <ElFormItem label="银行账户">
          <ElInput v-model="form.bank_account_name" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="matchVisible" title="勾对日记账" width="480px">
      <ElSelect
        v-model="journalId"
        filterable
        placeholder="选择银行日记账"
        class="w-full"
      >
        <ElOption
          v-for="j in journals"
          :key="j.id"
          :label="`${j.entry_date} ${j.direction === 'in' ? '收' : '支'} ${fmt(j.amount)} ${j.summary || ''}`"
          :value="j.id"
        />
      </ElSelect>
      <template #footer>
        <ElButton @click="matchVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitMatch">确认勾对</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

<script lang="ts" setup>
import type { AccountSubject } from '#/api/core/erp-ledger';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElAlert,
  ElButton,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElTabPane,
  ElTable,
  ElTableColumn,
  ElTabs,
} from 'element-plus';

import {
  exportSubjectBalanceApi,
  getAllLedgerSubjectsApi,
  getAuxLedgerApi,
  getBalanceSheetApi,
  getCashFlowApi,
  getDimensionProfitApi,
  getGeneralLedgerApi,
  getIncomeStatementApi,
  getSubjectBalanceApi,
  getSubsidiaryLedgerApi,
} from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpLedgerReports' });

const active = ref('balance');
const year = ref(new Date().getFullYear());
const month = ref(new Date().getMonth() + 1);
const loading = ref(false);
const balanceLines = ref<any[]>([]);
// FIN-P0-05：资产负债表平衡校验结果
const balanceSummary = ref<{
  balanced?: boolean;
  diff?: number;
  hint?: string;
  total_assets?: number;
  total_liability_equity?: number;
}>({});
const incomeLines = ref<any[]>([]);
const cashFlowLines = ref<any[]>([]);
const subjectBalanceRows = ref<any[]>([]);
const auxRows = ref<any[]>([]);
const auxType = ref('customer');
const netProfit = ref(0);
const glRows = ref<any[]>([]);
const subjects = ref<AccountSubject[]>([]);
const subjectId = ref('');
const subRows = ref<any[]>([]);
const dimType = ref<'project' | 'dept'>('project');
const dimRows = ref<any[]>([]);
const dimTotal = ref<Record<string, number>>({
  revenue: 0,
  cost: 0,
  expense: 0,
  profit: 0,
});
const dimHint = ref('');
const dimLabel = ref('项目');

async function loadBalance() {
  loading.value = true;
  try {
    const data: any = await getBalanceSheetApi();
    balanceLines.value = data?.lines || [];
    balanceSummary.value = {
      balanced: Boolean(data?.balanced ?? true),
      diff: Number(data?.diff || 0),
      hint: String(data?.hint || ''),
      total_assets: Number(data?.total_assets || 0),
      total_liability_equity: Number(data?.total_liability_equity || 0),
    };
  } catch (error) {
    console.error(error);
    ElMessage.error('加载资产负债表失败');
  } finally {
    loading.value = false;
  }
}

async function loadIncome() {
  loading.value = true;
  try {
    const data: any = await getIncomeStatementApi(year.value, month.value);
    incomeLines.value = data?.lines || [];
    netProfit.value = Number(data?.net_profit || 0);
  } catch (error) {
    console.error(error);
    ElMessage.error('加载利润表失败');
  } finally {
    loading.value = false;
  }
}

async function loadGeneral() {
  loading.value = true;
  try {
    const data: any = await getGeneralLedgerApi({ year: year.value, month: month.value });
    glRows.value = data?.rows || [];
  } catch (error) {
    console.error(error);
    ElMessage.error('加载总账失败');
  } finally {
    loading.value = false;
  }
}

async function loadSubsidiary() {
  if (!subjectId.value) {
    ElMessage.warning('请选择科目');
    return;
  }
  loading.value = true;
  try {
    const data: any = await getSubsidiaryLedgerApi({ subject_id: subjectId.value });
    subRows.value = data?.rows || [];
  } catch (error) {
    console.error(error);
    ElMessage.error('加载明细账失败');
  } finally {
    loading.value = false;
  }
}

async function loadCashFlow() {
  loading.value = true;
  try {
    const data: any = await getCashFlowApi(year.value, month.value);
    cashFlowLines.value = data?.lines || data?.rows || [];
  } catch (error) {
    console.error(error);
    ElMessage.error('加载现金流量表失败');
  } finally {
    loading.value = false;
  }
}

async function loadSubjectBalance() {
  loading.value = true;
  try {
    const data: any = await getSubjectBalanceApi(year.value, month.value);
    subjectBalanceRows.value = data?.rows || [];
  } catch (error) {
    console.error(error);
    ElMessage.error('加载科目余额表失败');
  } finally {
    loading.value = false;
  }
}

async function loadAux() {
  loading.value = true;
  try {
    const data: any = await getAuxLedgerApi({
      aux_type: auxType.value,
      year: year.value,
      month: month.value,
    });
    auxRows.value = data?.rows || [];
  } catch (error) {
    console.error(error);
    ElMessage.error('加载辅助核算失败');
  } finally {
    loading.value = false;
  }
}

async function loadDimProfit() {
  loading.value = true;
  try {
    const data: any = await getDimensionProfitApi({
      dim: dimType.value,
      year: year.value,
      month: month.value,
    });
    dimRows.value = data?.rows || [];
    dimLabel.value = data?.dim_label || (dimType.value === 'dept' ? '部门' : '项目');
    dimHint.value = data?.hint || '';
    dimTotal.value = {
      revenue: Number(data?.total?.revenue || 0),
      cost: Number(data?.total?.cost || 0),
      expense: Number(data?.total?.expense || 0),
      profit: Number(data?.total?.profit || 0),
    };
  } catch (error) {
    console.error(error);
    ElMessage.error('加载部门/项目损益表失败');
  } finally {
    loading.value = false;
  }
}

async function exportBalance() {
  try {
    const data = await exportSubjectBalanceApi(year.value, month.value);
    if (data?.file_url) {
      window.open(data.file_url, '_blank');
    } else {
      ElMessage.success('导出完成');
    }
  } catch (error) {
    console.error(error);
  }
}

async function onTabChange(name: string | number) {
  if (name === 'balance') await loadBalance();
  if (name === 'income') await loadIncome();
  if (name === 'cashflow') await loadCashFlow();
  if (name === 'subjectbal') await loadSubjectBalance();
  if (name === 'aux') await loadAux();
  if (name === 'dimprofit') await loadDimProfit();
  if (name === 'general') await loadGeneral();
  if (name === 'sub' && subjects.value.length === 0) {
    subjects.value = await getAllLedgerSubjectsApi(true);
  }
}

onMounted(async () => {
  await loadBalance();
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <span class="text-sm">年</span>
        <ElInputNumber v-model="year" :min="2000" :max="2100" controls-position="right" />
        <span class="text-sm">月</span>
        <ElInputNumber v-model="month" :min="1" :max="12" controls-position="right" />
      </div>

      <ElTabs v-model="active" @tab-change="onTabChange">
        <ElTabPane label="资产负债表" name="balance">
          <ElButton class="mb-2" type="primary" @click="loadBalance">查询</ElButton>
          <!-- FIN-P0-05：试算不平衡时醒目提示，避免不平报表被直接导出 -->
          <ElAlert
            v-if="balanceSummary.balanced === false"
            class="mb-2"
            type="error"
            show-icon
            :closable="false"
            :title="`资产负债表不平衡，差异 ${Number(balanceSummary.diff || 0).toFixed(2)}`"
          >
            <div>
              资产总计 {{ Number(balanceSummary.total_assets || 0).toFixed(2) }} ，
              负债和所有者权益总计
              {{ Number(balanceSummary.total_liability_equity || 0).toFixed(2) }}
            </div>
            <div v-if="balanceSummary.hint">原因：{{ balanceSummary.hint }}</div>
          </ElAlert>
          <ElAlert
            v-else-if="balanceLines.length > 0"
            class="mb-2"
            type="success"
            show-icon
            :closable="false"
            title="资产 = 负债 + 所有者权益，试算平衡"
          />
          <ElTable v-loading="loading" :data="balanceLines" border stripe>
            <ElTableColumn prop="line_code" label="行码" width="100" />
            <ElTableColumn prop="line_name" label="项目" min-width="180" />
            <ElTableColumn prop="section" label="区块" width="120" />
            <ElTableColumn label="金额" width="140" align="right">
              <template #default="{ row }">{{ Number(row.amount || 0).toFixed(2) }}</template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="利润表" name="income">
          <ElButton class="mb-2" type="primary" @click="loadIncome">查询</ElButton>
          <div class="mb-2 text-sm">净利润：{{ netProfit.toFixed(2) }}</div>
          <ElTable v-loading="loading" :data="incomeLines" border stripe>
            <ElTableColumn prop="line_code" label="行码" width="100" />
            <ElTableColumn prop="line_name" label="项目" min-width="180" />
            <ElTableColumn label="金额" width="140" align="right">
              <template #default="{ row }">{{ Number(row.amount || 0).toFixed(2) }}</template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="现金流量表" name="cashflow">
          <ElButton class="mb-2" type="primary" @click="loadCashFlow">查询</ElButton>
          <ElTable v-loading="loading" :data="cashFlowLines" border stripe>
            <ElTableColumn prop="line_code" label="行码" width="100" />
            <ElTableColumn prop="line_name" label="项目" min-width="200" />
            <ElTableColumn prop="section" label="类别" width="140" />
            <ElTableColumn label="金额" width="140" align="right">
              <template #default="{ row }">{{ Number(row.amount || 0).toFixed(2) }}</template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="科目余额表" name="subjectbal">
          <div class="mb-2 flex gap-2">
            <ElButton type="primary" @click="loadSubjectBalance">查询</ElButton>
            <ElButton @click="exportBalance">导出 Excel</ElButton>
          </div>
          <ElTable v-loading="loading" :data="subjectBalanceRows" border stripe>
            <ElTableColumn prop="subject_code" label="编码" width="100" />
            <ElTableColumn prop="subject_name" label="科目" min-width="140" />
            <ElTableColumn label="期初借方" width="110" align="right">
              <template #default="{ row }">{{ Number(row.opening_debit || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="期初贷方" width="110" align="right">
              <template #default="{ row }">{{ Number(row.opening_credit || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="本期借方" width="110" align="right">
              <template #default="{ row }">{{ Number(row.period_debit || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="本期贷方" width="110" align="right">
              <template #default="{ row }">{{ Number(row.period_credit || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="期末借方" width="110" align="right">
              <template #default="{ row }">{{ Number(row.closing_debit || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="期末贷方" width="110" align="right">
              <template #default="{ row }">{{ Number(row.closing_credit || 0).toFixed(2) }}</template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="辅助核算" name="aux">
          <div class="mb-2 flex gap-2">
            <ElSelect v-model="auxType" style="width: 140px">
              <ElOption label="客户" value="customer" />
              <ElOption label="供应商" value="supplier" />
              <ElOption label="部门" value="dept" />
              <ElOption label="职员" value="employee" />
              <ElOption label="项目" value="project" />
              <ElOption label="存货" value="inventory" />
            </ElSelect>
            <ElButton type="primary" @click="loadAux">查询</ElButton>
          </div>
          <ElTable v-loading="loading" :data="auxRows" border stripe>
            <ElTableColumn prop="aux_name" label="辅助项" min-width="160" />
            <ElTableColumn prop="subject_code" label="科目" width="100" />
            <ElTableColumn prop="subject_name" label="科目名称" min-width="140" />
            <ElTableColumn label="借方" width="120" align="right">
              <template #default="{ row }">{{ Number(row.debit_amount || row.period_debit || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="贷方" width="120" align="right">
              <template #default="{ row }">{{ Number(row.credit_amount || row.period_credit || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="余额" width="120" align="right">
              <template #default="{ row }">{{ Number(row.balance || 0).toFixed(2) }}</template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="部门/项目利润" name="dimprofit">
          <div class="mb-2 flex flex-wrap items-center gap-2">
            <ElSelect v-model="dimType" style="width: 140px" @change="loadDimProfit">
              <ElOption label="项目利润" value="project" />
              <ElOption label="部门利润" value="dept" />
            </ElSelect>
            <ElButton type="primary" @click="loadDimProfit">查询</ElButton>
          </div>
          <ElAlert
            v-if="dimHint"
            class="mb-2"
            type="warning"
            show-icon
            :closable="false"
            :title="dimHint"
          />
          <div class="mb-2 text-sm text-[var(--el-text-color-secondary)]">
            {{ dimLabel }}利润 = 收入 − 成本 − 费用（取年初至本月末已记账损益分录）
          </div>
          <div class="mb-2 grid grid-cols-2 gap-2 text-sm md:grid-cols-4">
            <div>收入合计：{{ Number(dimTotal.revenue || 0).toFixed(2) }}</div>
            <div>成本合计：{{ Number(dimTotal.cost || 0).toFixed(2) }}</div>
            <div>费用合计：{{ Number(dimTotal.expense || 0).toFixed(2) }}</div>
            <div>
              <strong>利润合计：{{ Number(dimTotal.profit || 0).toFixed(2) }}</strong>
            </div>
          </div>
          <ElTable v-loading="loading" :data="dimRows" border stripe>
            <ElTableColumn prop="dim_name" :label="dimLabel" min-width="160" />
            <ElTableColumn label="收入" width="120" align="right">
              <template #default="{ row }">{{ Number(row.revenue || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="成本" width="120" align="right">
              <template #default="{ row }">{{ Number(row.cost || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="费用" width="120" align="right">
              <template #default="{ row }">{{ Number(row.expense || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="利润" width="130" align="right">
              <template #default="{ row }">
                <span :class="Number(row.profit || 0) < 0 ? 'text-[var(--el-color-danger)]' : ''">
                  {{ Number(row.profit || 0).toFixed(2) }}
                </span>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="entry_count" label="分录数" width="90" align="right" />
          </ElTable>
        </ElTabPane>

        <ElTabPane label="总账" name="general">
          <ElButton class="mb-2" type="primary" @click="loadGeneral">查询</ElButton>
          <ElTable v-loading="loading" :data="glRows" border stripe>
            <ElTableColumn prop="subject_code" label="编码" width="100" />
            <ElTableColumn prop="subject_name" label="科目" min-width="140" />
            <ElTableColumn label="本期借方" width="120" align="right">
              <template #default="{ row }">{{ Number(row.period_debit || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="本期贷方" width="120" align="right">
              <template #default="{ row }">{{ Number(row.period_credit || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="期末借方" width="120" align="right">
              <template #default="{ row }">{{ Number(row.closing_debit || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="期末贷方" width="120" align="right">
              <template #default="{ row }">{{ Number(row.closing_credit || 0).toFixed(2) }}</template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="明细账" name="sub">
          <div class="mb-2 flex gap-2">
            <ElSelect
              v-model="subjectId"
              filterable
              placeholder="选择科目"
              style="width: 280px"
            >
              <ElOption
                v-for="s in subjects"
                :key="s.id"
                :label="`${s.code} ${s.name}`"
                :value="s.id"
              />
            </ElSelect>
            <ElButton type="primary" @click="loadSubsidiary">查询</ElButton>
          </div>
          <ElTable v-loading="loading" :data="subRows" border stripe>
            <ElTableColumn prop="voucher_date" label="日期" width="120" />
            <ElTableColumn prop="voucher_number" label="凭证号" width="140" />
            <ElTableColumn prop="summary" label="摘要" min-width="160" />
            <ElTableColumn label="借方" width="110" align="right">
              <template #default="{ row }">{{ Number(row.debit_amount || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="贷方" width="110" align="right">
              <template #default="{ row }">{{ Number(row.credit_amount || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="余额" width="110" align="right">
              <template #default="{ row }">{{ Number(row.balance || 0).toFixed(2) }}</template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>
      </ElTabs>
    </div>
  </Page>
</template>

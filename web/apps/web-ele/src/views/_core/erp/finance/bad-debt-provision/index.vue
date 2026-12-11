<script lang="ts" setup>
import { computed, onMounted, reactive, ref, watch } from 'vue';

import { Page } from '@vben/common-ui';
import { Calculator, Refresh, ShieldAlert } from '@vben/icons';

import {
  ElAlert,
  ElButton,
  ElCard,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  createBadDebtProvisionApi,
  getBadDebtPreviewApi,
  getBadDebtRecordsApi,
  voidBadDebtProvisionApi,
} from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpBadDebtProvision' });

const loading = ref(false);
const preview = ref<Record<string, any> | null>(null);
const records = ref<any[]>([]);

const now = new Date();
const form = reactive({
  year: now.getFullYear(),
  month: now.getMonth() + 1,
  opening_rate: 50,
  within_30_rate: 1,
  within_60_rate: 5,
  within_90_rate: 20,
  over_90_rate: 50,
});

const lines = computed<any[]>(() => preview.value?.lines ?? []);

function money(value: any): string {
  const num = Number(value ?? 0);
  return num.toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function rateParams() {
  return {
    opening_rate: form.opening_rate,
    within_30_rate: form.within_30_rate,
    within_60_rate: form.within_60_rate,
    within_90_rate: form.within_90_rate,
    over_90_rate: form.over_90_rate,
  };
}

async function loadPreview() {
  loading.value = true;
  try {
    preview.value = await getBadDebtPreviewApi({
      year: form.year,
      month: form.month,
      ...rateParams(),
    });
  } catch (error) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

async function loadRecords() {
  try {
    const data: any = await getBadDebtRecordsApi();
    records.value = Array.isArray(data) ? data : [];
  } catch (error) {
    console.error(error);
  }
}

async function submitProvision() {
  const amount = Number(preview.value?.provision_amount ?? 0);
  if (amount === 0) {
    ElMessage.warning('本期无需计提');
    return;
  }
  const action = amount > 0 ? '补提' : '冲回';
  try {
    await ElMessageBox.confirm(
      `确认${action}坏账准备 ${money(Math.abs(amount))} 元并生成凭证？`,
      '坏账计提',
      { type: 'warning' },
    );
  } catch {
    return;
  }
  try {
    await createBadDebtProvisionApi({
      year: form.year,
      month: form.month,
      ...rateParams(),
    });
    ElMessage.success('计提完成，凭证已生成');
    await Promise.all([loadPreview(), loadRecords()]);
  } catch (error) {
    console.error(error);
  }
}

async function handleVoid(row: any) {
  try {
    await ElMessageBox.confirm(
      `确认作废 ${row.year} 年 ${row.month} 月的计提凭证？作废后可重新计提。`,
      '作废坏账计提',
      { type: 'warning' },
    );
  } catch {
    return;
  }
  try {
    await voidBadDebtProvisionApi({ year: row.year, month: row.month });
    ElMessage.success('已作废');
    await Promise.all([loadPreview(), loadRecords()]);
  } catch (error) {
    console.error(error);
  }
}

const actionText = computed(() => {
  const action = preview.value?.action;
  if (action === 'provision') return '本期补提';
  if (action === 'reversal') return '本期冲回';
  return '本期无需计提';
});

const actionType = computed(() => {
  const action = preview.value?.action;
  if (action === 'provision') return 'warning';
  if (action === 'reversal') return 'success';
  return 'info';
});

watch(() => [form.year, form.month], () => loadPreview());

onMounted(async () => {
  await Promise.all([loadPreview(), loadRecords()]);
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <ElCard shadow="never">
        <template #header>
          <div class="flex items-center gap-2">
            <ShieldAlert class="size-4" />
            <span>坏账计提（按应收账龄分档）</span>
          </div>
        </template>

        <div class="flex flex-wrap items-center gap-3">
          <span>期间</span>
          <ElInputNumber v-model="form.year" :min="2000" :max="2100" />
          <span>年</span>
          <ElInputNumber v-model="form.month" :min="1" :max="12" />
          <span>月</span>
          <span class="ml-4">计提比例 %</span>
          <span>期初</span>
          <ElInputNumber
            v-model="form.opening_rate"
            :min="0"
            :max="100"
            :step="1"
          />
          <span>30天内</span>
          <ElInputNumber
            v-model="form.within_30_rate"
            :min="0"
            :max="100"
            :step="1"
          />
          <span>31-60天</span>
          <ElInputNumber
            v-model="form.within_60_rate"
            :min="0"
            :max="100"
            :step="1"
          />
          <span>61-90天</span>
          <ElInputNumber
            v-model="form.within_90_rate"
            :min="0"
            :max="100"
            :step="1"
          />
          <span>90天以上</span>
          <ElInputNumber
            v-model="form.over_90_rate"
            :min="0"
            :max="100"
            :step="1"
          />
          <ElButton type="primary" :loading="loading" @click="loadPreview">
            <Calculator class="mr-1 size-4" />
            试算
          </ElButton>
          <ElButton
            type="warning"
            :disabled="!preview || preview.provision_amount == 0"
            @click="submitProvision"
          >
            生成计提凭证
          </ElButton>
          <ElButton @click="loadRecords">
            <Refresh class="mr-1 size-4" />
            刷新台账
          </ElButton>
        </div>
      </ElCard>

      <ElAlert
        v-if="preview"
        :type="actionType"
        show-icon
        :closable="false"
        :title="`${actionText} ${money(preview.provision_amount)} 元`"
        :description="`应收合计 ${money(preview.receivable_total)}，应有坏账准备 ${money(preview.required_balance)}，期初已计提 ${money(preview.opening_balance)}`"
      />

      <ElCard shadow="never">
        <template #header>账龄分档明细</template>
        <ElTable :data="lines" border size="small">
          <ElTableColumn prop="label" label="账龄区间" min-width="120" />
          <ElTableColumn label="应收余额" min-width="140" align="right">
            <template #default="{ row }">
              {{ money(row.receivable) }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="计提比例%" min-width="100" align="right">
            <template #default="{ row }">{{ row.rate }}</template>
          </ElTableColumn>
          <ElTableColumn label="应计提" min-width="140" align="right">
            <template #default="{ row }">
              {{ money(row.provision) }}
            </template>
          </ElTableColumn>
        </ElTable>
        <div class="mt-3 flex gap-6 text-sm">
          <span>应收合计：{{ money(preview?.receivable_total) }}</span>
          <span>应有坏账准备：{{ money(preview?.required_balance) }}</span>
          <span>期初已计提：{{ money(preview?.opening_balance) }}</span>
          <span class="font-bold">
            本期计提：{{ money(preview?.provision_amount) }}
          </span>
        </div>
      </ElCard>

      <ElCard shadow="never">
        <template #header>计提台账</template>
        <ElTable :data="records" border size="small">
          <ElTableColumn label="期间" min-width="100">
            <template #default="{ row }">{{ row.year }}-{{ row.month }}</template>
          </ElTableColumn>
          <ElTableColumn label="应收合计" min-width="130" align="right">
            <template #default="{ row }">
              {{ money(row.receivable_total) }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="应有准备" min-width="130" align="right">
            <template #default="{ row }">
              {{ money(row.required_balance) }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="期初已计提" min-width="130" align="right">
            <template #default="{ row }">
              {{ money(row.opening_balance) }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="本期计提" min-width="130" align="right">
            <template #default="{ row }">
              {{ money(row.provision_amount) }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="凭证" min-width="140">
            <template #default="{ row }">
              <span v-if="row.voucher_number">{{ row.voucher_number }}</span>
              <span v-else>-</span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="状态" min-width="100">
            <template #default="{ row }">
              <ElTag v-if="row.voucher_status === 'posted'" type="success">
                已记账
              </ElTag>
              <ElTag v-else-if="row.voucher_status === 'void'" type="info">
                已作废
              </ElTag>
              <ElTag v-else type="warning">-</ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn label="操作" min-width="100" fixed="right">
            <template #default="{ row }">
              <ElButton
                v-if="row.voucher_status === 'posted'"
                type="danger"
                link
                @click="handleVoid(row)"
              >
                作废
              </ElButton>
            </template>
          </ElTableColumn>
        </ElTable>
      </ElCard>
    </div>
  </Page>
</template>

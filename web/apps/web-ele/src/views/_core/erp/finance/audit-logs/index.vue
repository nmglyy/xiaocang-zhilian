<script setup lang="ts">
import type { FinanceAuditLog } from '#/api/core/erp-finance-audit';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElDatePicker,
  ElInput,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getFinanceAuditLogsApi } from '#/api/core/erp-finance-audit';

const BIZ_TYPES = [
  { label: '记账凭证', value: 'voucher' },
  { label: '会计期间', value: 'period' },
  { label: '期初余额', value: 'opening' },
  { label: '往来核销', value: 'writeoff' },
  { label: '固定资产', value: 'fixed_asset' },
];

const ACTIONS: Array<{
  label: string;
  level: 'danger' | 'info' | 'success' | 'warning';
  value: string;
}> = [
  { label: '新增', value: 'create', level: 'info' },
  { label: '修改', value: 'update', level: 'warning' },
  { label: '审核', value: 'approve', level: 'success' },
  { label: '反审核', value: 'unapprove', level: 'warning' },
  { label: '记账', value: 'post', level: 'success' },
  { label: '反记账', value: 'unpost', level: 'danger' },
  { label: '作废', value: 'void', level: 'danger' },
  { label: '红字冲销', value: 'reverse', level: 'danger' },
  { label: '期末结账', value: 'close', level: 'success' },
  { label: '反结账', value: 'reopen', level: 'danger' },
  { label: '强制保存', value: 'force_save', level: 'danger' },
  { label: '计提折旧', value: 'depreciate', level: 'info' },
  { label: '核销', value: 'writeoff', level: 'success' },
  { label: '反核销', value: 'writeoff_reverse', level: 'danger' },
];

const loading = ref(false);
const rows = ref<FinanceAuditLog[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = ref(20);

const bizType = ref<string>('');
const action = ref<string>('');
const operatorName = ref<string>('');
const dateRange = ref<[string, string] | null>(null);

function actionLevel(value: string) {
  return ACTIONS.find((a) => a.value === value)?.level ?? 'info';
}

function formatSnapshot(value: null | Record<string, unknown> | undefined) {
  if (!value) return '—';
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return '—';
  }
}

async function loadData() {
  loading.value = true;
  try {
    const data = await getFinanceAuditLogsApi({
      biz_type: bizType.value || undefined,
      action: action.value || undefined,
      operator_name: operatorName.value || undefined,
      start_date: dateRange.value?.[0],
      end_date: dateRange.value?.[1],
      page: page.value,
      pageSize: pageSize.value,
    });
    rows.value = data?.items || [];
    total.value = Number(data?.total || 0);
  } catch {
    ElMessage.error('加载财务操作日志失败');
    rows.value = [];
    total.value = 0;
  } finally {
    loading.value = false;
  }
}

function resetFilter() {
  bizType.value = '';
  action.value = '';
  operatorName.value = '';
  dateRange.value = null;
  page.value = 1;
  loadData();
}

onMounted(loadData);
</script>

<template>
  <Page title="财务操作日志">
    <ElCard shadow="never">
      <div class="mb-3 flex flex-wrap items-center gap-2">
        <ElSelect
          v-model="bizType"
          placeholder="业务类型"
          clearable
          style="width: 150px"
        >
          <ElOption
            v-for="item in BIZ_TYPES"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElSelect
          v-model="action"
          placeholder="操作"
          clearable
          style="width: 150px"
        >
          <ElOption
            v-for="item in ACTIONS"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElInput
          v-model="operatorName"
          placeholder="操作人"
          clearable
          style="width: 150px"
        />
        <ElDatePicker
          v-model="dateRange"
          type="daterange"
          value-format="YYYY-MM-DD"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          style="width: 250px"
        />
        <ElButton type="primary" @click="loadData">查询</ElButton>
        <ElButton @click="resetFilter">重置</ElButton>
        <span class="text-sm text-gray-500">共 {{ total }} 条</span>
      </div>

      <ElTable v-loading="loading" :data="rows" border stripe>
        <ElTableColumn
          prop="sys_create_datetime"
          label="操作时间"
          min-width="170"
        />
        <ElTableColumn
          prop="biz_type_display"
          label="业务类型"
          min-width="110"
        />
        <ElTableColumn prop="biz_number" label="单号" min-width="160" />
        <ElTableColumn label="操作" min-width="110" align="center">
          <template #default="{ row }">
            <ElTag :type="actionLevel(row.action)" size="small">
              {{ row.action_display }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="期间" min-width="100" align="center">
          <template #default="{ row }">
            {{
              row.period_year
                ? `${row.period_year}-${String(row.period_month).padStart(2, '0')}`
                : '—'
            }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="operator_name" label="操作人" min-width="120" />
        <ElTableColumn prop="ip_address" label="IP" min-width="130" />
        <ElTableColumn label="操作前" min-width="110">
          <template #default="{ row }">
            <span class="truncate">{{
              formatSnapshot(row.snapshot_before)
            }}</span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作后" min-width="110">
          <template #default="{ row }">
            <span class="truncate">{{
              formatSnapshot(row.snapshot_after)
            }}</span>
          </template>
        </ElTableColumn>
        <ElTableColumn
          prop="remark"
          label="备注"
          min-width="200"
          show-overflow-tooltip
        />
      </ElTable>
    </ElCard>
  </Page>
</template>

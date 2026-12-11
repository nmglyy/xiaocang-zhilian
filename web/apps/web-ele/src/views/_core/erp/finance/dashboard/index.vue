<script lang="ts" setup>
import type { FinanceDashboard } from '#/api/core/erp-ledger';

import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import { ElButton, ElCard, ElMessage } from 'element-plus';

import { getFinanceDashboardApi } from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpFinanceDashboard' });

const router = useRouter();
const loading = ref(false);
const data = ref<FinanceDashboard | null>(null);

async function loadData() {
  loading.value = true;
  try {
    data.value = await getFinanceDashboardApi();
  } catch (error) {
    console.error(error);
    ElMessage.error('加载财务看板失败');
  } finally {
    loading.value = false;
  }
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div v-loading="loading" class="flex flex-col gap-4 p-4">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-lg font-semibold">财务首页</h2>
          <p class="text-sm text-gray-500">
            当前账套：{{ data?.book_name || '-' }} · 期间
            {{ data?.current_period || '-' }}
            （{{ data?.period_status === 'closed' ? '已结账' : '未结账' }}）
          </p>
        </div>
        <ElButton @click="loadData">刷新</ElButton>
      </div>

      <div class="grid grid-cols-2 gap-3 md:grid-cols-4">
        <ElCard shadow="never">
          <div class="text-sm text-gray-500">待审核</div>
          <div class="mt-1 text-2xl font-semibold">{{ data?.pending_approve ?? 0 }}</div>
          <ElButton
            class="mt-2"
            link
            type="primary"
            @click="router.push('/finance/ledger-vouchers')"
          >
            去审核
          </ElButton>
        </ElCard>
        <ElCard shadow="never">
          <div class="text-sm text-gray-500">待记账</div>
          <div class="mt-1 text-2xl font-semibold">{{ data?.pending_post ?? 0 }}</div>
        </ElCard>
        <ElCard shadow="never">
          <div class="text-sm text-gray-500">本月凭证</div>
          <div class="mt-1 text-2xl font-semibold">{{ data?.month_voucher_count ?? 0 }}</div>
        </ElCard>
        <ElCard shadow="never">
          <div class="text-sm text-gray-500">本月借方发生</div>
          <div class="mt-1 text-2xl font-semibold">
            {{ Number(data?.month_debit || 0).toFixed(2) }}
          </div>
        </ElCard>
      </div>

      <div class="flex flex-wrap gap-2">
        <ElButton type="primary" @click="router.push('/finance/ledger-vouchers')">
          记账凭证
        </ElButton>
        <ElButton @click="router.push('/finance/opening-balances')">期初余额</ElButton>
        <ElButton @click="router.push('/finance/accounting-period')">期末结账</ElButton>
        <ElButton @click="router.push('/finance/reports')">账簿报表</ElButton>
        <ElButton @click="router.push('/finance/boss-dashboard')">经营看板</ElButton>
        <ElButton @click="router.push('/finance/account-books')">账套管理</ElButton>
      </div>
    </div>
  </Page>
</template>

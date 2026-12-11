<script lang="ts" setup>
import { computed, onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import { ElButton, ElCard, ElMessage, ElTable, ElTableColumn } from 'element-plus';

import { exportBossDashboardApi, getBossDashboardApi } from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpBossDashboard' });

const loading = ref(false);
const exporting = ref(false);
const data = ref<Record<string, any> | null>(null);

const incomeLines = computed(() => data.value?.income_lines || []);

async function loadData() {
  loading.value = true;
  try {
    data.value = await getBossDashboardApi();
  } catch (error) {
    console.error(error);
    ElMessage.error('加载老板看板失败');
  } finally {
    loading.value = false;
  }
}

async function exportExcel() {
  exporting.value = true;
  try {
    const res = await exportBossDashboardApi();
    if (res?.file_url) {
      window.open(res.file_url, '_blank');
      ElMessage.success('已生成导出文件');
    } else {
      ElMessage.warning('未返回文件地址');
    }
  } catch (error) {
    console.error(error);
    ElMessage.error('导出失败');
  } finally {
    exporting.value = false;
  }
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div v-loading="loading" class="flex flex-col gap-4 p-4">
      <div class="flex items-center justify-between">
        <div>
          <h2 class="text-lg font-semibold">经营看板</h2>
          <p class="text-sm text-gray-500">
            {{ data?.book_name || '-' }}
            <span v-if="data?.as_of" class="ml-2">截止 {{ data.as_of }}</span>
          </p>
        </div>
        <div class="flex gap-2">
          <ElButton :loading="exporting" type="primary" @click="exportExcel">
            导出 Excel
          </ElButton>
          <ElButton @click="loadData">刷新</ElButton>
        </div>
      </div>

      <div class="grid grid-cols-2 gap-3 md:grid-cols-4">
        <ElCard shadow="never">
          <div class="text-sm text-gray-500">本年累计利润</div>
          <div class="mt-1 text-2xl font-semibold">
            {{ Number(data?.net_profit_ytd || 0).toFixed(2) }}
          </div>
        </ElCard>
        <ElCard shadow="never">
          <div class="text-sm text-gray-500">现金/银行余额</div>
          <div class="mt-1 text-2xl font-semibold">
            {{ Number(data?.cash_balance || 0).toFixed(2) }}
          </div>
        </ElCard>
        <ElCard shadow="never">
          <div class="text-sm text-gray-500">应收余额</div>
          <div class="mt-1 text-2xl font-semibold">
            {{ Number(data?.receivable || 0).toFixed(2) }}
          </div>
        </ElCard>
        <ElCard shadow="never">
          <div class="text-sm text-gray-500">应付余额</div>
          <div class="mt-1 text-2xl font-semibold">
            {{ Number(data?.payable || 0).toFixed(2) }}
          </div>
        </ElCard>
      </div>

      <div class="grid grid-cols-1 gap-3 md:grid-cols-2">
        <ElCard shadow="never">
          <div class="text-sm text-gray-500">待审核凭证</div>
          <div class="mt-1 text-xl font-semibold">{{ data?.pending_approve ?? 0 }}</div>
        </ElCard>
        <ElCard shadow="never">
          <div class="text-sm text-gray-500">待记账凭证</div>
          <div class="mt-1 text-xl font-semibold">{{ data?.pending_post ?? 0 }}</div>
        </ElCard>
      </div>

      <ElCard v-if="incomeLines.length" shadow="never">
        <div class="mb-2 text-sm font-medium text-gray-600">利润表摘要</div>
        <ElTable :data="incomeLines" border size="small" max-height="360">
          <ElTableColumn prop="line_code" label="编码" width="100" />
          <ElTableColumn prop="line_name" label="项目" min-width="180" />
          <ElTableColumn label="金额" width="140" align="right">
            <template #default="{ row }">
              {{ Number(row.amount ?? 0).toFixed(2) }}
            </template>
          </ElTableColumn>
        </ElTable>
      </ElCard>
    </div>
  </Page>
</template>

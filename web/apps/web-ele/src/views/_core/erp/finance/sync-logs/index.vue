<script lang="ts" setup>
import type { FinanceSyncLog } from '#/api/core/erp-finance-sync';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElButton,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  getFinanceSyncLogsApi,
  retryFinanceSyncLogApi,
} from '#/api/core/erp-finance-sync';

defineOptions({ name: 'ErpFinanceSyncLogs' });

const STATUS_MAP: Record<string, { label: string; type: any }> = {
  pending: { label: '待推送', type: 'info' },
  success: { label: '成功', type: 'success' },
  failed: { label: '失败', type: 'danger' },
  skipped: { label: '跳过', type: 'warning' },
};

const loading = ref(false);
const retryingId = ref('');
const rows = ref<FinanceSyncLog[]>([]);
const filters = reactive({
  target: '',
  status: '',
});

function normalizeList(data: any): FinanceSyncLog[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

async function loadData() {
  loading.value = true;
  try {
    const data = await getFinanceSyncLogsApi({
      target: filters.target || undefined,
      status: filters.status || undefined,
      page: 1,
      size: 100,
    });
    rows.value = normalizeList(data);
  } catch (error) {
    console.error(error);
    ElMessage.error('加载同步日志失败');
  } finally {
    loading.value = false;
  }
}

async function retry(row: FinanceSyncLog) {
  retryingId.value = row.id;
  try {
    await retryFinanceSyncLogApi(row.id);
    ElMessage.success('已重推');
    await loadData();
  } catch (error) {
    console.error(error);
    ElMessage.error('重推失败');
  } finally {
    retryingId.value = '';
  }
}

onMounted(loadData);
</script>

<template>
  <Page description="收款/付款/费用凭证外推到 T+ / K3Cloud 的推送记录" title="财务同步日志">
    <div class="mb-4 flex flex-wrap items-center gap-3">
      <ElSelect
        v-model="filters.target"
        clearable
        class="w-44"
        placeholder="目标系统"
        @change="loadData"
      >
        <ElOption label="畅捷通 T+" value="tplus" />
        <ElOption label="金蝶 K3Cloud" value="k3cloud" />
      </ElSelect>
      <ElSelect
        v-model="filters.status"
        clearable
        class="w-36"
        placeholder="状态"
        @change="loadData"
      >
        <ElOption label="待推送" value="pending" />
        <ElOption label="成功" value="success" />
        <ElOption label="失败" value="failed" />
        <ElOption label="跳过" value="skipped" />
      </ElSelect>
      <ElButton :icon="Refresh" @click="loadData">刷新</ElButton>
    </div>

    <ElTable v-loading="loading" :data="rows" border stripe>
      <ElTableColumn prop="sys_create_datetime" label="时间" width="170" />
      <ElTableColumn prop="voucher_number" label="本地凭证号" width="130" />
      <ElTableColumn prop="voucher_source_number" label="来源单号" width="130" />
      <ElTableColumn prop="voucher_source_type" label="来源" width="100" />
      <ElTableColumn prop="target" label="目标" width="100" />
      <ElTableColumn prop="action" label="动作" width="80" />
      <ElTableColumn label="状态" width="100">
        <template #default="{ row }">
          <ElTag :type="STATUS_MAP[row.status]?.type || 'info'" size="small">
            {{ STATUS_MAP[row.status]?.label || row.status }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="external_code" label="外部编码" min-width="160" show-overflow-tooltip />
      <ElTableColumn prop="remote_id" label="远端ID" width="120" show-overflow-tooltip />
      <ElTableColumn prop="error_message" label="错误" min-width="180" show-overflow-tooltip />
      <ElTableColumn prop="retry_count" label="重试" width="70" />
      <ElTableColumn label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <ElButton
            v-if="row.status !== 'success'"
            link
            type="primary"
            :loading="retryingId === row.id"
            @click="retry(row)"
          >
            重推
          </ElButton>
        </template>
      </ElTableColumn>
    </ElTable>
  </Page>
</template>

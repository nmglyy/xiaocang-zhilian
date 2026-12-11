<script lang="ts" setup>
import type { ProjectSalesContract } from '#/api/core/erp-project';

import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
} from 'element-plus';

import { getBookContractsApi } from '#/api/core/erp-project';

defineOptions({ name: 'ErpProjectContracts' });

const router = useRouter();
const loading = ref(false);
const status = ref('');
const rows = ref<ProjectSalesContract[]>([]);

function money(v?: number) {
  return Number(v || 0).toFixed(2);
}

async function load() {
  loading.value = true;
  try {
    rows.value = await getBookContractsApi({ status: status.value || undefined });
  } catch {
    ElMessage.error('加载合同台账失败');
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" class="mb-3">
      <div class="flex flex-wrap items-center gap-3">
        <ElSelect v-model="status" clearable placeholder="状态" style="width: 140px" @change="load">
          <ElOption label="草稿" value="draft" />
          <ElOption label="履约中" value="active" />
          <ElOption label="已关闭" value="closed" />
          <ElOption label="已作废" value="cancelled" />
        </ElSelect>
        <ElButton type="primary" @click="load">查询</ElButton>
      </div>
    </ElCard>
    <ElCard shadow="never">
      <ElTable v-loading="loading" :data="rows" border>
        <ElTableColumn label="项目" min-width="160">
          <template #default="{ row }">
            <ElButton
              link
              type="primary"
              @click="router.push({ path: '/project/detail', query: { id: row.project_id } })"
            >
              {{ row.project_code }} {{ row.project_name }}
            </ElButton>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="number" label="合同编号" width="140" />
        <ElTableColumn prop="name" label="合同名称" min-width="160" />
        <ElTableColumn prop="client_name" label="客户" min-width="120" />
        <ElTableColumn prop="sign_date" label="签订日" width="110" />
        <ElTableColumn label="金额" width="120" align="right">
          <template #default="{ row }">{{ money(row.amount) }}</template>
        </ElTableColumn>
        <ElTableColumn prop="status_display" label="状态" width="90" />
        <ElTableColumn prop="sales_order_number" label="销售订单" width="130" />
      </ElTable>
    </ElCard>
  </Page>
</template>

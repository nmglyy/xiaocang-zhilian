<script lang="ts" setup>
import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElCol,
  ElRow,
  ElStatistic,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { requestClient } from '#/api/request';

defineOptions({ name: 'MesDashboard' });

const router = useRouter();
const loading = ref(false);
const data = ref<any>({
  open_ops: 0,
  reports_today: 0,
  defect_qty_today: 0,
  delayed_orders: 0,
  equipment_running: 0,
  equipment_total: 0,
  oee_avg: null,
  recent_feedback: [],
  delayed_items: [],
});

async function load() {
  loading.value = true;
  try {
    data.value = await requestClient.get('/api/core/mes/dashboard');
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <Page title="车间看板" description="现场执行 · 制令反馈 · 设备摘要">
    <template #extra>
      <ElButton :loading="loading" @click="load">刷新</ElButton>
      <ElButton type="primary" @click="router.push('/mes/dispatch')">制令池</ElButton>
    </template>

    <ElRow :gutter="16" class="mb-4">
      <ElCol :xs="12" :sm="8" :md="4">
        <ElCard shadow="hover">
          <ElStatistic title="未完工序" :value="data.open_ops" />
        </ElCard>
      </ElCol>
      <ElCol :xs="12" :sm="8" :md="4">
        <ElCard shadow="hover">
          <ElStatistic title="今日报工" :value="data.reports_today" />
        </ElCard>
      </ElCol>
      <ElCol :xs="12" :sm="8" :md="4">
        <ElCard shadow="hover">
          <ElStatistic title="今日不良" :value="data.defect_qty_today" :precision="2" />
        </ElCard>
      </ElCol>
      <ElCol :xs="12" :sm="8" :md="4">
        <ElCard shadow="hover" class="cursor-pointer" @click="router.push('/mes/dispatch')">
          <ElStatistic title="延期制令" :value="data.delayed_orders" />
        </ElCard>
      </ElCol>
      <ElCol :xs="12" :sm="8" :md="4">
        <ElCard shadow="hover">
          <ElStatistic
            title="设备运行/总数"
            :value="data.equipment_running"
            :suffix="`/ ${data.equipment_total}`"
          />
        </ElCard>
      </ElCol>
      <ElCol :xs="12" :sm="8" :md="4">
        <ElCard shadow="hover">
          <ElStatistic
            title="近7日OEE均值"
            :value="data.oee_avg == null ? 0 : Number(data.oee_avg) * 100"
            :precision="1"
            suffix="%"
          />
        </ElCard>
      </ElCol>
    </ElRow>

    <ElRow :gutter="16">
      <ElCol :md="12" :xs="24">
        <ElCard header="延期制令">
          <ElTable :data="data.delayed_items" size="small" empty-text="无延期">
            <ElTableColumn prop="number" label="工单" width="120" />
            <ElTableColumn prop="product_number" label="产品" width="100" />
            <ElTableColumn prop="finish_date" label="计划完工" width="110" />
            <ElTableColumn label="进度" min-width="100">
              <template #default="{ row }">
                {{ row.completed_qty }} / {{ row.plan_qty }}
              </template>
            </ElTableColumn>
          </ElTable>
        </ElCard>
      </ElCol>
      <ElCol :md="12" :xs="24">
        <ElCard header="最近现场反馈（→ERP）">
          <ElTable :data="data.recent_feedback" size="small" empty-text="暂无报工">
            <ElTableColumn prop="work_order_number" label="工单" width="120" />
            <ElTableColumn prop="product_number" label="产品" width="100" />
            <ElTableColumn prop="qty" label="合格" width="80" />
            <ElTableColumn prop="defect_qty" label="不良" width="80" />
            <ElTableColumn label="类型" width="90">
              <template #default>
                <ElTag size="small">报工</ElTag>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElCard>
      </ElCol>
    </ElRow>
  </Page>
</template>

<style scoped>
.mb-4 {
  margin-bottom: 16px;
}
.cursor-pointer {
  cursor: pointer;
}
</style>

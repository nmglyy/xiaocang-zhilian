<script lang="ts" setup>
import type { CrmWecomOpsSummary } from '#/api/core/crm';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElOption,
  ElSelect,
  ElStatistic,
  ElTable,
  ElTableColumn,
  ElTag,
  ElMessage,
} from 'element-plus';

import { getCrmWecomOpsSummaryApi } from '#/api/core/crm';

defineOptions({ name: 'CrmWecomOps' });

const loading = ref(false);
const days = ref(30);
const data = ref<CrmWecomOpsSummary | null>(null);

async function fetchData() {
  try {
    loading.value = true;
    data.value = await getCrmWecomOpsSummaryApi(days.value);
  } catch {
    data.value = null;
    ElMessage.error('加载企微运营数据失败');
  } finally {
    loading.value = false;
  }
}

function formatTime(val?: string | null) {
  if (!val) return '-';
  return val.replace('T', ' ').slice(0, 16);
}

onMounted(fetchData);
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none" class="mb-4">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <span class="font-medium">企微运营看板</span>
        <ElSelect v-model="days" style="width: 120px" @change="fetchData">
          <ElOption :value="7" label="近 7 天" />
          <ElOption :value="30" label="近 30 天" />
          <ElOption :value="90" label="近 90 天" />
        </ElSelect>
        <ElButton type="primary" :loading="loading" @click="fetchData">刷新</ElButton>
      </div>

      <div v-if="data" class="grid grid-cols-2 gap-4 md:grid-cols-4 xl:grid-cols-4">
        <ElCard shadow="hover">
          <ElStatistic title="已绑客户" :value="data.summary.bound_accounts" />
        </ElCard>
        <ElCard shadow="hover">
          <ElStatistic title="好友正常" :value="data.summary.active_friends" />
        </ElCard>
        <ElCard shadow="hover">
          <ElStatistic title="累计流失" :value="data.summary.lost_friends" />
        </ElCard>
        <ElCard shadow="hover">
          <ElStatistic title="周期流失" :value="data.summary.lost_in_period" />
        </ElCard>
        <ElCard shadow="hover">
          <ElStatistic title="周期新绑定" :value="data.summary.new_bound_in_period" />
        </ElCard>
        <ElCard shadow="hover">
          <ElStatistic title="周期新线索" :value="data.summary.new_leads_in_period" />
        </ElCard>
        <ElCard shadow="hover">
          <ElStatistic title="线索转化率%" :value="data.summary.lead_convert_rate" :precision="1" />
        </ElCard>
        <ElCard shadow="hover">
          <ElStatistic title="启用活码" :value="data.summary.contact_way_active" />
        </ElCard>
      </div>
    </ElCard>

    <div class="grid grid-cols-1 gap-4 xl:grid-cols-2">
      <ElCard shadow="never" header="活码归因（累计 / 周期）" v-loading="loading">
        <ElTable :data="data?.contact_ways || []" size="small" max-height="420">
          <ElTableColumn prop="name" label="活码" min-width="110" />
          <ElTableColumn prop="code" label="编码" width="90" />
          <ElTableColumn label="接待" width="70" align="center">
            <template #default="{ row }">
              {{ row.reception_strategy === 'round_robin' ? '轮询' : '全员' }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="欢迎语" width="70" align="center">
            <template #default="{ row }">
              <ElTag :type="row.welcome_enabled ? 'success' : 'info'" size="small">
                {{ row.welcome_enabled ? '开' : '关' }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="lead_count" label="累计获客" width="80" />
          <ElTableColumn prop="lost_count" label="累计流失" width="80" />
          <ElTableColumn prop="period_leads" label="周期获客" width="80" />
          <ElTableColumn prop="period_lost" label="周期流失" width="80" />
          <ElTableColumn label="留存%" width="70">
            <template #default="{ row }">{{ row.retain_rate }}%</template>
          </ElTableColumn>
          <ElTableColumn label="状态" width="70">
            <template #default="{ row }">
              <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
                {{ row.is_active ? '启用' : '停用' }}
              </ElTag>
            </template>
          </ElTableColumn>
        </ElTable>
      </ElCard>

      <ElCard shadow="never" header="周期内流失客户" v-loading="loading">
        <ElTable :data="data?.recent_lost || []" size="small" max-height="420">
          <ElTableColumn prop="client_name" label="客户" min-width="120" />
          <ElTableColumn prop="owner_name" label="负责人" width="100" />
          <ElTableColumn prop="wecom_contact_way_code" label="渠道" width="100" />
          <ElTableColumn label="流失时间" width="140">
            <template #default="{ row }">{{ formatTime(row.wecom_lost_at) }}</template>
          </ElTableColumn>
          <ElTableColumn prop="stage" label="阶段" width="80" />
        </ElTable>
      </ElCard>
    </div>
  </Page>
</template>

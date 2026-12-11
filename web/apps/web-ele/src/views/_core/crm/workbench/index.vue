<script lang="ts" setup>
import type { CrmWorkbenchItem, CrmWorkbenchToday } from '#/api/core/crm';

import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElCol,
  ElDatePicker,
  ElEmpty,
  ElMessage,
  ElRow,
  ElStatistic,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { doneCrmActivityApi, getCrmWorkbenchTodayApi } from '#/api/core/crm';

defineOptions({ name: 'CrmWorkbench' });

const router = useRouter();
const loading = ref(false);
const day = ref<string>(new Date().toISOString().slice(0, 10));
const data = ref<CrmWorkbenchToday | null>(null);

async function fetchData() {
  try {
    loading.value = true;
    data.value = await getCrmWorkbenchTodayApi(day.value || undefined);
  } catch {
    data.value = null;
    ElMessage.error('加载今日待办失败');
  } finally {
    loading.value = false;
  }
}

function money(v?: number | string | null) {
  if (v == null || v === '') return '-';
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  return n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatTime(val?: string | null) {
  if (!val) return '-';
  return val.replace('T', ' ').slice(0, 16);
}

function goClient(row: CrmWorkbenchItem) {
  if (row.related_type === 'client' && row.related_id && !String(row.id).startsWith('next-follow-')) {
    router.push({ path: '/crm/customer-360', query: { client_id: row.related_id } });
    return;
  }
  if (row.related_type === 'client' && row.related_id) {
    router.push({ path: '/crm/customer-360', query: { client_id: row.related_id } });
  }
}

async function completeTask(row: CrmWorkbenchItem) {
  if (String(row.id).startsWith('next-follow-')) {
    goClient(row);
    return;
  }
  try {
    await doneCrmActivityApi(row.id);
    ElMessage.success('已完成');
    await fetchData();
  } catch {
    ElMessage.error('操作失败');
  }
}

function channelTag(row: CrmWorkbenchItem) {
  if (row.channel === 'promise') return '承诺';
  if (row.channel === 'next_follow') return '计划跟进';
  if (row.activity_type === 'collection') return '催收';
  return '';
}

onMounted(fetchData);
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" class="mb-4" style="border: none">
      <div class="flex flex-wrap items-center gap-3">
        <span class="text-sm text-gray-600">日期</span>
        <ElDatePicker
          v-model="day"
          type="date"
          value-format="YYYY-MM-DD"
          placeholder="选择日期"
          @change="fetchData"
        />
        <ElButton type="primary" :loading="loading" @click="fetchData">刷新</ElButton>
        <ElButton @click="router.push('/crm/activity')">全部任务</ElButton>
        <ElButton @click="router.push('/crm/customer-360')">客户 360</ElButton>
      </div>
    </ElCard>

    <div v-loading="loading">
      <ElRow :gutter="12" class="mb-4">
        <ElCol :xs="12" :sm="8" :md="4">
          <ElCard shadow="never" style="border: none">
            <ElStatistic title="待跟进" :value="data?.summary?.follow ?? 0" />
          </ElCard>
        </ElCol>
        <ElCol :xs="12" :sm="8" :md="4">
          <ElCard shadow="never" style="border: none">
            <ElStatistic title="待拜访" :value="data?.summary?.visit ?? 0" />
          </ElCard>
        </ElCol>
        <ElCol :xs="12" :sm="8" :md="4">
          <ElCard shadow="never" style="border: none">
            <ElStatistic title="待办任务" :value="data?.summary?.task ?? 0" />
          </ElCard>
        </ElCol>
        <ElCol :xs="12" :sm="8" :md="4">
          <ElCard shadow="never" style="border: none">
            <ElStatistic title="承诺/催收" :value="data?.summary?.collection ?? 0" />
          </ElCard>
        </ElCol>
        <ElCol :xs="12" :sm="8" :md="4">
          <ElCard shadow="never" style="border: none">
            <ElStatistic title="已逾期" :value="data?.summary?.overdue ?? 0" />
          </ElCard>
        </ElCol>
        <ElCol :xs="12" :sm="8" :md="4">
          <ElCard shadow="never" style="border: none">
            <ElStatistic title="有欠款客户" :value="data?.summary?.ar_alert ?? 0" />
          </ElCard>
        </ElCol>
      </ElRow>

      <ElRow :gutter="12">
        <ElCol :xs="24" :lg="12" class="mb-4">
          <ElCard shadow="never" style="border: none">
            <template #header>
              <span class="font-medium">今日跟进</span>
            </template>
            <ElTable :data="data?.follow || []" size="small" max-height="320" empty-text="暂无">
              <ElTableColumn prop="title" label="事项" min-width="140" show-overflow-tooltip />
              <ElTableColumn prop="client_name" label="客户" width="100" show-overflow-tooltip />
              <ElTableColumn label="时间" width="130">
                <template #default="{ row }">{{ formatTime(row.due_at) }}</template>
              </ElTableColumn>
              <ElTableColumn label="欠款" width="90" align="right">
                <template #default="{ row }">{{ money(row.arrears_amount) }}</template>
              </ElTableColumn>
              <ElTableColumn label="" width="70" align="center">
                <template #default="{ row }">
                  <ElButton link type="primary" @click="goClient(row)">查看</ElButton>
                </template>
              </ElTableColumn>
            </ElTable>
          </ElCard>
        </ElCol>

        <ElCol :xs="24" :lg="12" class="mb-4">
          <ElCard shadow="never" style="border: none">
            <template #header>
              <span class="font-medium">今日拜访</span>
            </template>
            <ElTable :data="data?.visit || []" size="small" max-height="320" empty-text="暂无">
              <ElTableColumn prop="title" label="主题" min-width="140" show-overflow-tooltip />
              <ElTableColumn prop="client_name" label="客户" width="100" show-overflow-tooltip />
              <ElTableColumn label="计划时间" width="130">
                <template #default="{ row }">{{ formatTime(row.due_at) }}</template>
              </ElTableColumn>
              <ElTableColumn label="签到" width="130">
                <template #default="{ row }">{{ formatTime(row.checkin_at) }}</template>
              </ElTableColumn>
              <ElTableColumn label="" width="70" align="center">
                <template #default="{ row }">
                  <ElButton link type="primary" @click="goClient(row)">查看</ElButton>
                </template>
              </ElTableColumn>
            </ElTable>
          </ElCard>
        </ElCol>

        <ElCol :xs="24" :lg="12" class="mb-4">
          <ElCard shadow="never" style="border: none">
            <template #header>
              <span class="font-medium">待办 / 承诺</span>
            </template>
            <ElTable
              :data="[...(data?.collection || []), ...(data?.task || [])]"
              size="small"
              max-height="320"
              empty-text="暂无"
            >
              <ElTableColumn prop="title" label="标题" min-width="160" show-overflow-tooltip />
              <ElTableColumn label="标签" width="80">
                <template #default="{ row }">
                  <ElTag v-if="channelTag(row)" size="small" type="warning">
                    {{ channelTag(row) }}
                  </ElTag>
                </template>
              </ElTableColumn>
              <ElTableColumn label="截止" width="130">
                <template #default="{ row }">{{ formatTime(row.due_at) }}</template>
              </ElTableColumn>
              <ElTableColumn label="" width="120" align="center">
                <template #default="{ row }">
                  <ElButton
                    v-if="row.status === 'open' && !String(row.id).startsWith('next-follow-')"
                    link
                    type="success"
                    @click="completeTask(row)"
                  >
                    完成
                  </ElButton>
                  <ElButton link type="primary" @click="goClient(row)">查看</ElButton>
                </template>
              </ElTableColumn>
            </ElTable>
          </ElCard>
        </ElCol>

        <ElCol :xs="24" :lg="12" class="mb-4">
          <ElCard shadow="never" style="border: none">
            <template #header>
              <span class="font-medium text-red-500">已逾期</span>
            </template>
            <ElTable :data="data?.overdue || []" size="small" max-height="320" empty-text="暂无逾期">
              <ElTableColumn prop="title" label="标题" min-width="160" show-overflow-tooltip />
              <ElTableColumn prop="client_name" label="客户" width="100" show-overflow-tooltip />
              <ElTableColumn label="截止" width="130">
                <template #default="{ row }">{{ formatTime(row.due_at) }}</template>
              </ElTableColumn>
              <ElTableColumn label="欠款" width="90" align="right">
                <template #default="{ row }">{{ money(row.arrears_amount) }}</template>
              </ElTableColumn>
              <ElTableColumn label="" width="120" align="center">
                <template #default="{ row }">
                  <ElButton link type="success" @click="completeTask(row)">完成</ElButton>
                  <ElButton link type="primary" @click="goClient(row)">查看</ElButton>
                </template>
              </ElTableColumn>
            </ElTable>
            <ElEmpty
              v-if="!data?.overdue?.length && data"
              description="今日无逾期任务"
              :image-size="48"
              class="!py-2"
            />
          </ElCard>
        </ElCol>
      </ElRow>
    </div>
  </Page>
</template>

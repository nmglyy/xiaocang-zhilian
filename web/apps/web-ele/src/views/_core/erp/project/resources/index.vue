<script lang="ts" setup>
import type { ProjectResourceLoad } from '#/api/core/erp-project';

import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElInputNumber,
  ElMessage,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getProjectResourceLoadApi } from '#/api/core/erp-project';

defineOptions({ name: 'ErpProjectResources' });

const router = useRouter();
const loading = ref(false);
const data = ref<ProjectResourceLoad | null>(null);
const year = ref(new Date().getFullYear());
const month = ref<number | undefined>(undefined);

function money(v?: number) {
  return Number(v || 0).toFixed(2);
}

async function load() {
  loading.value = true;
  try {
    data.value = await getProjectResourceLoadApi({
      year: year.value || undefined,
      month: month.value || undefined,
    });
  } catch {
    ElMessage.error('加载资源负载失败');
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
        <span class="text-sm text-gray-500">年度</span>
        <ElInputNumber v-model="year" :min="2000" :max="2100" controls-position="right" />
        <span class="text-sm text-gray-500">月份</span>
        <ElInputNumber
          v-model="month"
          :min="1"
          :max="12"
          controls-position="right"
          placeholder="空=全年"
        />
        <ElButton type="primary" @click="load">查询</ElButton>
        <span class="text-xs text-gray-400">
          {{ data?.range_start }} ~ {{ data?.range_end }} · 产能
          {{ data?.capacity_hours || 0 }}h · 超载
          {{ data?.summary?.overload_count || 0 }} 人
        </span>
      </div>
    </ElCard>
    <ElCard shadow="never">
      <ElTable
        v-loading="loading"
        :data="data?.people || []"
        border
        empty-text="暂无报工/WBS责任人数据"
      >
        <ElTableColumn prop="user_name" label="人员" width="120" />
        <ElTableColumn label="工时" width="90" align="right">
          <template #default="{ row }">{{ money(row.total_hours) }}</template>
        </ElTableColumn>
        <ElTableColumn label="成本" width="110" align="right">
          <template #default="{ row }">{{ money(row.total_cost) }}</template>
        </ElTableColumn>
        <ElTableColumn prop="project_count" label="项目数" width="80" align="center" />
        <ElTableColumn prop="wbs_owner_count" label="在办WBS" width="90" align="center" />
        <ElTableColumn label="负载%" width="100" align="center">
          <template #default="{ row }">
            <ElTag
              :type="row.overload ? 'danger' : row.load_pct >= 80 ? 'warning' : 'success'"
              size="small"
            >
              {{ row.load_pct }}%
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="跨项目明细" min-width="260">
          <template #default="{ row }">
            <span
              v-for="(p, idx) in row.projects || []"
              :key="p.project_id"
              class="mr-2 inline-block text-xs text-gray-600"
            >
              <ElButton
                link
                type="primary"
                @click="router.push({ path: '/project/detail', query: { id: p.project_id } })"
              >
                {{ p.project_code }}
              </ElButton>
              {{ money(p.hours) }}h<span v-if="idx < (row.projects?.length || 0) - 1">;</span>
            </span>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>
  </Page>
</template>

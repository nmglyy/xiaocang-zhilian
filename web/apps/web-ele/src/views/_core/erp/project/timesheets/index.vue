<script lang="ts" setup>
import type { ProjectTimesheet } from '#/api/core/erp-project';

import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElDatePicker,
  ElInput,
  ElMessage,
  ElTable,
  ElTableColumn,
} from 'element-plus';

import { getBookTimesheetsApi } from '#/api/core/erp-project';

defineOptions({ name: 'ErpProjectTimesheets' });

const router = useRouter();
const loading = ref(false);
const userName = ref('');
const dateFrom = ref('');
const dateTo = ref('');
const rows = ref<ProjectTimesheet[]>([]);

function money(v?: number) {
  return Number(v || 0).toFixed(2);
}

async function load() {
  loading.value = true;
  try {
    rows.value = await getBookTimesheetsApi({
      user_name: userName.value || undefined,
      date_from: dateFrom.value || undefined,
      date_to: dateTo.value || undefined,
    });
  } catch {
    ElMessage.error('加载报工失败');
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
        <ElInput v-model="userName" clearable placeholder="人员" style="width: 140px" />
        <ElDatePicker
          v-model="dateFrom"
          value-format="YYYY-MM-DD"
          placeholder="开始日"
          style="width: 150px"
        />
        <ElDatePicker
          v-model="dateTo"
          value-format="YYYY-MM-DD"
          placeholder="结束日"
          style="width: 150px"
        />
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
        <ElTableColumn prop="user_name" label="人员" width="120" />
        <ElTableColumn prop="work_date" label="日期" width="120" />
        <ElTableColumn prop="hours" label="工时" width="90" align="right" />
        <ElTableColumn label="费率" width="100" align="right">
          <template #default="{ row }">{{ money(row.hourly_rate) }}</template>
        </ElTableColumn>
        <ElTableColumn prop="rate_source" label="费率来源" width="110" />
        <ElTableColumn label="人工成本" width="110" align="right">
          <template #default="{ row }">{{ money(row.labor_cost) }}</template>
        </ElTableColumn>
        <ElTableColumn prop="remark" label="备注" min-width="140" show-overflow-tooltip />
      </ElTable>
    </ElCard>
  </Page>
</template>

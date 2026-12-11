<script lang="ts" setup>
import type { ProjectAlert } from '#/api/core/erp-project';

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
  ElTag,
} from 'element-plus';

import {
  getProjectAlertsApi,
  scanProjectAlertsApi,
  updateProjectAlertStatusApi,
} from '#/api/core/erp-project';

defineOptions({ name: 'ErpProjectAlerts' });

const router = useRouter();
const loading = ref(false);
const scanning = ref(false);
const status = ref('open');
const rows = ref<ProjectAlert[]>([]);

async function load() {
  loading.value = true;
  try {
    rows.value = await getProjectAlertsApi({ status: status.value || undefined });
  } catch {
    ElMessage.error('加载预警失败');
  } finally {
    loading.value = false;
  }
}

async function scan() {
  scanning.value = true;
  try {
    const res = await scanProjectAlertsApi();
    ElMessage.success(`已扫描 ${res.scanned} 个项目，刷新 ${res.upserted} 条`);
    await load();
  } finally {
    scanning.value = false;
  }
}

async function setStatus(row: ProjectAlert, next: string) {
  if (!row.id) return;
  await updateProjectAlertStatusApi(row.id, next);
  ElMessage.success('已更新');
  await load();
}

onMounted(load);
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" class="mb-3">
      <div class="flex flex-wrap items-center gap-3">
        <ElSelect v-model="status" style="width: 140px" @change="load">
          <ElOption label="开放" value="open" />
          <ElOption label="已确认" value="acked" />
          <ElOption label="已关闭" value="closed" />
          <ElOption label="全部" value="" />
        </ElSelect>
        <ElButton type="primary" :loading="scanning" @click="scan">扫描预警</ElButton>
        <ElButton @click="load">刷新</ElButton>
      </div>
    </ElCard>
    <ElCard shadow="never">
      <ElTable v-loading="loading" :data="rows" border>
        <ElTableColumn label="项目" min-width="180">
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
        <ElTableColumn prop="alert_type_display" label="类型" width="110" />
        <ElTableColumn label="级别" width="90">
          <template #default="{ row }">
            <ElTag
              :type="
                row.severity === 'critical'
                  ? 'danger'
                  : row.severity === 'warning'
                    ? 'warning'
                    : 'info'
              "
              size="small"
            >
              {{ row.severity_display || row.severity }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="title" label="标题" min-width="160" />
        <ElTableColumn prop="message" label="说明" min-width="200" show-overflow-tooltip />
        <ElTableColumn prop="status_display" label="状态" width="90" />
        <ElTableColumn label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <ElButton
              v-if="row.status === 'open'"
              link
              type="primary"
              @click="setStatus(row, 'acked')"
            >
              确认
            </ElButton>
            <ElButton
              v-if="row.status !== 'closed'"
              link
              type="danger"
              @click="setStatus(row, 'closed')"
            >
              关闭
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>
  </Page>
</template>

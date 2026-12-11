<script lang="ts" setup>
import type { ProjectCloseRequest } from '#/api/core/erp-project';

import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  approveProjectCloseRequestApi,
  getBookCloseRequestsApi,
  rejectProjectCloseRequestApi,
} from '#/api/core/erp-project';

defineOptions({ name: 'ErpProjectCloseRequests' });

const router = useRouter();
const loading = ref(false);
const status = ref('pending');
const rows = ref<ProjectCloseRequest[]>([]);

async function load() {
  loading.value = true;
  try {
    rows.value = await getBookCloseRequestsApi({
      status: status.value || undefined,
    });
  } catch {
    ElMessage.error('加载结项申请失败');
  } finally {
    loading.value = false;
  }
}

async function approve(row: ProjectCloseRequest) {
  if (!row.id) return;
  try {
    await ElMessageBox.confirm(
      `确认通过结项申请 ${row.number || ''}？通过后项目将关闭。`,
      '审批结项',
      { type: 'warning' },
    );
  } catch {
    return;
  }
  await approveProjectCloseRequestApi(row.id);
  ElMessage.success('已通过并关闭项目');
  await load();
}

async function reject(row: ProjectCloseRequest) {
  if (!row.id) return;
  const { value } = await ElMessageBox.prompt('驳回原因', '驳回结项申请', {
    confirmButtonText: '驳回',
    cancelButtonText: '取消',
  }).catch(() => ({ value: null }));
  if (value === null) return;
  await rejectProjectCloseRequestApi(row.id, value || undefined);
  ElMessage.success('已驳回');
  await load();
}

onMounted(load);
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" class="mb-3">
      <div class="flex flex-wrap items-center gap-3">
        <ElSelect v-model="status" clearable placeholder="状态" style="width: 140px" @change="load">
          <ElOption label="待审" value="pending" />
          <ElOption label="草稿" value="draft" />
          <ElOption label="已通过" value="approved" />
          <ElOption label="已驳回" value="rejected" />
        </ElSelect>
        <ElButton type="primary" @click="load">查询</ElButton>
        <span class="text-xs text-gray-400">
          有工作流绑定时请在「我的待办」审批；此处支持无绑定台账直批
        </span>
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
        <ElTableColumn prop="number" label="申请号" width="130" />
        <ElTableColumn prop="status_display" label="状态" width="90" />
        <ElTableColumn label="强制关闭" width="100" align="center">
          <template #default="{ row }">
            <ElTag v-if="row.force_close" type="warning" size="small">是</ElTag>
            <span v-else>-</span>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="reason" label="结项说明" min-width="160" show-overflow-tooltip />
        <ElTableColumn prop="approver_name" label="审批人" width="100" />
        <ElTableColumn prop="approved_at" label="审批时间" width="170" />
        <ElTableColumn label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <ElButton
              v-if="row.status === 'pending' || row.status === 'draft'"
              link
              type="success"
              @click="approve(row)"
            >
              通过
            </ElButton>
            <ElButton
              v-if="row.status === 'pending' || row.status === 'draft'"
              link
              type="danger"
              @click="reject(row)"
            >
              驳回
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>
  </Page>
</template>

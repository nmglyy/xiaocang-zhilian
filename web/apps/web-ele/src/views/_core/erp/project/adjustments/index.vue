<script lang="ts" setup>
import type { ProjectBudgetAdjustment } from '#/api/core/erp-project';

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
} from 'element-plus';

import {
  approveProjectBudgetAdjustmentApi,
  getBookBudgetAdjustmentsApi,
  rejectProjectBudgetAdjustmentApi,
} from '#/api/core/erp-project';

defineOptions({ name: 'ErpProjectAdjustments' });

const router = useRouter();
const loading = ref(false);
const status = ref('submitted');
const rows = ref<ProjectBudgetAdjustment[]>([]);

async function load() {
  loading.value = true;
  try {
    rows.value = await getBookBudgetAdjustmentsApi({
      status: status.value || undefined,
    });
  } catch {
    ElMessage.error('加载预算调整失败');
  } finally {
    loading.value = false;
  }
}

async function approve(row: ProjectBudgetAdjustment) {
  if (!row.id) return;
  await approveProjectBudgetAdjustmentApi(row.id);
  ElMessage.success('已通过');
  await load();
}

async function reject(row: ProjectBudgetAdjustment) {
  if (!row.id) return;
  const { value } = await ElMessageBox.prompt('驳回原因', '驳回预算调整', {
    confirmButtonText: '驳回',
    cancelButtonText: '取消',
  }).catch(() => ({ value: null }));
  if (value === null) return;
  await rejectProjectBudgetAdjustmentApi(row.id, value || undefined);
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
          <ElOption label="待审" value="submitted" />
          <ElOption label="草稿" value="draft" />
          <ElOption label="已通过" value="approved" />
          <ElOption label="已驳回" value="rejected" />
        </ElSelect>
        <ElButton type="primary" @click="load">查询</ElButton>
        <span class="text-xs text-gray-400">跨项目待审可在此集中处理；也可在项目详情发起</span>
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
        <ElTableColumn prop="title" label="标题" min-width="140" />
        <ElTableColumn prop="status_display" label="状态" width="90" />
        <ElTableColumn label="版本" width="120">
          <template #default="{ row }">
            v{{ row.before_version || '-' }}
            <span v-if="row.after_version">→ v{{ row.after_version }}</span>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="approver_name" label="审批人" width="100" />
        <ElTableColumn prop="reject_reason" label="驳回原因" min-width="120" show-overflow-tooltip />
        <ElTableColumn label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <ElButton
              v-if="row.status === 'submitted'"
              link
              type="success"
              @click="approve(row)"
            >
              通过
            </ElButton>
            <ElButton
              v-if="row.status === 'submitted'"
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

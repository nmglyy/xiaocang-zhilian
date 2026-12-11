<script lang="ts" setup>
import type { ProjectRisk } from '#/api/core/erp-project';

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

import { getBookProjectRisksApi } from '#/api/core/erp-project';

defineOptions({ name: 'ErpProjectRisks' });

const router = useRouter();
const loading = ref(false);
const status = ref('open');
const level = ref('');
const rows = ref<ProjectRisk[]>([]);

async function load() {
  loading.value = true;
  try {
    rows.value = await getBookProjectRisksApi({
      status: status.value || undefined,
      level: level.value || undefined,
    });
  } catch {
    ElMessage.error('加载风险台账失败');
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
        <ElSelect v-model="status" clearable placeholder="状态" style="width: 130px" @change="load">
          <ElOption label="开放" value="open" />
          <ElOption label="应对中" value="mitigating" />
          <ElOption label="已闭环" value="closed" />
          <ElOption label="已接受" value="accepted" />
        </ElSelect>
        <ElSelect v-model="level" clearable placeholder="等级" style="width: 120px" @change="load">
          <ElOption label="低" value="low" />
          <ElOption label="中" value="medium" />
          <ElOption label="高" value="high" />
          <ElOption label="重大" value="critical" />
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
        <ElTableColumn prop="title" label="风险" min-width="160" />
        <ElTableColumn prop="level_display" label="等级" width="90" />
        <ElTableColumn prop="status_display" label="状态" width="90" />
        <ElTableColumn prop="owner_name" label="责任人" width="100" />
        <ElTableColumn prop="due_date" label="计划闭环" width="120" />
        <ElTableColumn prop="mitigation" label="措施" min-width="160" show-overflow-tooltip />
      </ElTable>
    </ElCard>
  </Page>
</template>

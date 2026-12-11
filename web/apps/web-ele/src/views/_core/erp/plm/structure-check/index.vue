<script lang="ts" setup>
import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { requestClient } from '#/api/request';

defineOptions({ name: 'PlmStructureCheck' });

const router = useRouter();
const loading = ref(false);
const onlyIssues = ref(true);
const issueCounts = ref<Record<string, number>>({});
const rows = ref<any[]>([]);

async function load() {
  loading.value = true;
  try {
    const data = await requestClient.get('/api/core/plm/structure-check', {
      params: { only_issues: onlyIssues.value },
    });
    issueCounts.value = data?.issue_counts || {};
    rows.value = data?.rows || [];
  } finally {
    loading.value = false;
  }
}

function goBom(row: any) {
  if (row.bom_id) router.push('/plm/bom');
}

function goRouting() {
  router.push('/plm/routing');
}

function goDrawing() {
  router.push('/plm/drawing');
}

onMounted(load);
</script>

<template>
  <Page
    title="结构对照"
    description="启用 EBOM 与启用工艺按产品对照；标出缺工艺/缺 BOM/空明细/无发放图纸"
  >
    <template #extra>
      <div class="toolbar">
        <span class="label">仅看问题</span>
        <ElSwitch v-model="onlyIssues" @change="load" />
        <ElButton :loading="loading" @click="load">刷新</ElButton>
      </div>
    </template>

    <div class="summary">
      <ElTag type="warning">有 BOM 无工艺 {{ issueCounts.no_routing || 0 }}</ElTag>
      <ElTag type="warning">有工艺无 BOM {{ issueCounts.no_bom || 0 }}</ElTag>
      <ElTag type="info">BOM 无明细 {{ issueCounts.empty_bom || 0 }}</ElTag>
      <ElTag type="info">工艺无工序 {{ issueCounts.empty_routing || 0 }}</ElTag>
      <ElTag type="danger">无已发放图纸 {{ issueCounts.no_released_drawing || 0 }}</ElTag>
    </div>

    <ElTable :data="rows" v-loading="loading" border stripe height="560">
      <ElTableColumn prop="product_number" label="产品编码" width="130" />
      <ElTableColumn prop="product_name" label="产品名称" min-width="140" />
      <ElTableColumn label="启用 BOM" min-width="160">
        <template #default="{ row }">
          <span v-if="row.bom_number">
            {{ row.bom_number }} / {{ row.bom_version }}
            <span class="muted">（{{ row.bom_item_count }} 行）</span>
          </span>
          <span v-else class="muted">—</span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="启用工艺" min-width="160">
        <template #default="{ row }">
          <span v-if="row.routing_number">
            {{ row.routing_number }} / {{ row.routing_version }}
            <span class="muted">（{{ row.routing_op_count }} 序）</span>
          </span>
          <span v-else class="muted">—</span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="已发放图纸" width="110" align="center">
        <template #default="{ row }">
          {{ row.released_drawing_count || 0 }}
        </template>
      </ElTableColumn>
      <ElTableColumn label="问题" min-width="220">
        <template #default="{ row }">
          <ElTag
            v-for="lab in row.issue_labels || []"
            :key="lab"
            size="small"
            class="mr"
            type="warning"
          >
            {{ lab }}
          </ElTag>
          <span v-if="!(row.issue_labels || []).length" class="muted">正常</span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="跳转" width="200" fixed="right">
        <template #default="{ row }">
          <ElButton link type="primary" @click="goBom(row)">BOM</ElButton>
          <ElButton link type="primary" @click="goRouting">工艺</ElButton>
          <ElButton link type="primary" @click="goDrawing">图纸</ElButton>
        </template>
      </ElTableColumn>
    </ElTable>
  </Page>
</template>

<style scoped>
.toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
}
.label {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.summary {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}
.muted {
  color: var(--el-text-color-secondary);
}
.mr {
  margin-right: 4px;
  margin-bottom: 2px;
}
</style>

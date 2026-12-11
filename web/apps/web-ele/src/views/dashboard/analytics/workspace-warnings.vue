<script lang="ts" setup>
import type { DashboardWarningCard, DashboardWarningDetail } from '#/api/core/dashboard';

import { ElPagination, ElTable, ElTableColumn, ElTag } from 'element-plus';

interface Props {
  cards: DashboardWarningCard[];
  currentPage?: number;
  items: DashboardWarningDetail[];
  loading?: boolean;
  pageSize?: number;
  total?: number;
}

const props = defineProps<Props>();

const emit = defineEmits<{
  pageChange: [page: number];
  pageSizeChange: [pageSize: number];
}>();

function getWarningTagType(key: string) {
  const typeMap: Record<string, 'danger' | 'info' | 'primary' | 'success' | 'warning'> = {
    shortage: 'danger',
    overstock: 'warning',
    expiring: 'primary',
    stale: 'info',
    receivable: 'warning',
    payable: 'danger',
  };
  return typeMap[key] || 'info';
}

function handlePageChange(page: number) {
  emit('pageChange', page);
}

function handlePageSizeChange(pageSize: number) {
  emit('pageSizeChange', pageSize);
}
</script>

<template>
  <div class="dashboard-tab-panel">
    <div class="warning-card-grid">
      <div v-for="card in cards" :key="card.key" class="warning-card">
        <div class="warning-card-head">
          <span>{{ card.title }}</span>
          <ElTag :type="getWarningTagType(card.key)" effect="light">
            {{ card.count }}
          </ElTag>
        </div>
        <div class="warning-card-desc">{{ card.description }}</div>
      </div>
    </div>

    <ElTable :data="items" stripe class="warning-table" v-loading="loading">
      <ElTableColumn prop="title" label="预警类型" width="120" />
      <ElTableColumn prop="business_number" label="编号" width="150" />
      <ElTableColumn prop="business_name" label="名称" min-width="180" />
      <ElTableColumn prop="warehouse_name" label="仓库" width="140" />
      <ElTableColumn prop="secondary_text" label="补充信息" min-width="140" />
      <ElTableColumn prop="value" label="值" width="120" align="right" />
      <ElTableColumn prop="threshold" label="阈值/参考" width="140" align="right" />
      <ElTableColumn prop="status_text" label="处理建议" min-width="120" />
    </ElTable>

    <div v-if="props.total" class="warning-table__pager">
      <ElPagination
        background
        layout="total, sizes, prev, pager, next"
        :current-page="props.currentPage || 1"
        :page-size="props.pageSize || 10"
        :page-sizes="[10, 20, 50]"
        :total="props.total || 0"
        @current-change="handlePageChange"
        @size-change="handlePageSizeChange"
      />
    </div>
  </div>
</template>

<style scoped>
.dashboard-tab-panel {
  min-height: 360px;
}

.warning-card-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.warning-card {
  border: 1px solid var(--el-border-color-light);
  border-radius: 12px;
  padding: 14px;
  background: var(--el-fill-color-blank);
}

.warning-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  color: var(--el-text-color-primary);
  font-weight: 600;
}

.warning-card-desc {
  margin-top: 10px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
  line-height: 1.6;
}

.warning-table {
  margin-top: 12px;
}

.warning-table__pager {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}

@media (max-width: 1280px) {
  .warning-card-grid {
    grid-template-columns: 1fr;
  }
}
</style>

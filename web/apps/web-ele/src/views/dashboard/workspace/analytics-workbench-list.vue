<script lang="ts" setup>
import type { Ticket } from '#/api/workflow/simple';

import { computed } from 'vue';

import { ElButton, ElEmpty, ElPagination, ElTag } from 'element-plus';

interface Props {
  items: Ticket[];
  currentPage?: number;
  loading?: boolean;
  mode: 'created' | 'done' | 'todo';
  pageSize?: number;
  total?: number;
}

const props = defineProps<Props>();

const emit = defineEmits<{
  open: [ticket: Ticket];
  approve: [ticket: Ticket];
  pageChange: [mode: 'created' | 'done' | 'todo', page: number];
  pageSizeChange: [mode: 'created' | 'done' | 'todo', pageSize: number];
  reject: [ticket: Ticket];
}>();

const emptyText = computed(() => {
  const map = {
    todo: '当前没有待我审核的单据',
    created: '当前没有我发起的审批',
    done: '当前没有已审批记录',
  };
  return map[props.mode];
});

function getBusinessStatusType(status?: string) {
  const map: Record<string, 'danger' | 'info' | 'primary' | 'success' | 'warning'> = {
    draft: 'info',
    pending: 'warning',
    approved: 'success',
    processing: 'primary',
    completed: 'success',
    cancelled: 'danger',
  };
  return map[status || ''] || 'info';
}

function getActionTagType(label?: string) {
  const map: Record<string, 'danger' | 'info' | 'success' | 'warning'> = {
    已通过: 'success',
    已拒绝: 'danger',
    已转交: 'info',
    已跳过: 'info',
    待审批: 'warning',
  };
  return map[label || ''] || 'info';
}

function formatDate(value?: string) {
  if (!value) return '-';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}

function handlePageChange(page: number) {
  emit('pageChange', props.mode, page);
}

function handlePageSizeChange(pageSize: number) {
  emit('pageSizeChange', props.mode, pageSize);
}
</script>

<template>
  <div class="workbench-list" v-loading="loading">
    <div v-if="items.length" class="workbench-list__body">
      <div
        v-for="item in items"
        :key="item.id"
        class="workbench-ticket"
        @click="emit('open', item)"
      >
        <div class="workbench-ticket__head">
          <div class="workbench-ticket__title">{{ item.title }}</div>
          <div class="workbench-ticket__tags">
            <ElTag v-if="mode === 'done'" :type="getActionTagType(item.latest_action_label)" size="small">
              {{ item.latest_action_label || '已处理' }}
            </ElTag>
            <ElTag v-else :type="getBusinessStatusType(item.business_status)" size="small">
              {{ item.business_status || 'pending' }}
            </ElTag>
          </div>
        </div>

        <div class="workbench-ticket__meta">
          <span>{{ item.workflow_name || '-' }}</span>
          <span>{{ item.state_name || '-' }}</span>
          <span>{{ item.business_number || item.sn }}</span>
        </div>

        <div class="workbench-ticket__desc">
          <template v-if="mode === 'todo'">
            发起人：{{ item.applicant_name || item.applicant || '-' }} ｜ 当前审批人：
            {{ item.current_approver_names?.join('、') || '-' }}
          </template>
          <template v-else-if="mode === 'created'">
            发起时间：{{ formatDate(item.created_at) }} ｜ 当前节点：{{ item.state_name || '-' }}
          </template>
          <template v-else>
            处理时间：{{ formatDate(item.latest_action_time) }} ｜ 发起人：
            {{ item.applicant_name || item.applicant || '-' }}
          </template>
        </div>

        <div class="workbench-ticket__footer">
          <span>更新时间：{{ formatDate(item.updated_at || item.created_at) }}</span>
          <div class="workbench-ticket__actions" @click.stop>
            <ElButton link type="primary" @click="emit('open', item)">查看</ElButton>
            <template v-if="mode === 'todo' && item.can_approve">
              <ElButton link type="success" @click="emit('approve', item)">通过</ElButton>
              <ElButton link type="danger" @click="emit('reject', item)">驳回</ElButton>
            </template>
          </div>
        </div>
      </div>
    </div>

    <ElEmpty v-else :description="emptyText" />

    <div v-if="total" class="workbench-list__pager">
      <ElPagination
        background
        layout="total, sizes, prev, pager, next"
        :current-page="currentPage || 1"
        :page-size="pageSize || 6"
        :page-sizes="[4, 6, 8, 10]"
        :total="total || 0"
        @current-change="handlePageChange"
        @size-change="handlePageSizeChange"
      />
    </div>
  </div>
</template>

<style scoped>
.workbench-list {
  min-height: 420px;
}

.workbench-list__body {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.workbench-ticket {
  cursor: pointer;
  border: 1px solid var(--el-border-color-light);
  border-radius: 14px;
  padding: 16px;
  background: var(--el-fill-color-blank);
  transition:
    border-color 0.2s ease,
    box-shadow 0.2s ease,
    transform 0.2s ease;
}

.workbench-ticket:hover {
  border-color: var(--el-color-primary-light-5);
  box-shadow: 0 10px 24px rgb(0 0 0 / 6%);
  transform: translateY(-1px);
}

.workbench-ticket__head,
.workbench-ticket__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.workbench-ticket__title {
  color: var(--el-text-color-primary);
  font-size: 15px;
  font-weight: 600;
}

.workbench-ticket__tags,
.workbench-ticket__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.workbench-ticket__meta,
.workbench-ticket__desc {
  margin-top: 10px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.workbench-ticket__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.workbench-ticket__footer {
  margin-top: 14px;
  color: var(--el-text-color-placeholder);
  font-size: 12px;
}

.workbench-list__pager {
  margin-top: 18px;
  display: flex;
  justify-content: flex-end;
}

@media (max-width: 768px) {
  .workbench-list__body {
    grid-template-columns: 1fr;
  }

  .workbench-ticket__head,
  .workbench-ticket__footer {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>

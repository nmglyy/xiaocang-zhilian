<script lang="ts" setup>
import type { BusinessTicketInfo } from '#/api/core/workflow-business';

import { computed, ref, watch } from 'vue';

import { ElButton, ElEmpty, ElTag } from 'element-plus';

const props = withDefaults(defineProps<{
  approvalInfo: BusinessTicketInfo | null;
  canSubmit?: boolean;
}>(), {
  canSubmit: false,
});

const emit = defineEmits<{
  submit: [];
  approve: [];
  reject: [];
}>();

type FlowNodeViewModel = {
  badge: string;
  caption?: string;
  isCurrent: boolean;
  key: string;
  status?: number;
  subtitle: string;
  time?: string;
  title: string;
  tone: 'danger' | 'info' | 'success' | 'warning';
};

function getApprovalStatusText(status: number) {
  const map: Record<number, string> = {
    0: '待审批',
    1: '已通过',
    2: '已拒绝',
    3: '已转交',
    4: '已跳过',
  };
  return map[status] || '未知';
}

function getApprovalStatusType(status: number) {
  const map: Record<number, 'danger' | 'info' | 'success' | 'warning'> = {
    0: 'warning',
    1: 'success',
    2: 'danger',
    3: 'info',
    4: 'info',
  };
  return map[status] || 'info';
}

function formatDate(value?: string) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}

const historyRecords = computed(() => props.approvalInfo?.approval_history || []);
const currentRecords = computed(() => props.approvalInfo?.current_approvers || []);
const expandedKeys = ref<string[]>([]);

const currentApproverSummary = computed(() => {
  if (!currentRecords.value.length) return '暂无待审批人';
  return currentRecords.value
    .map((item) => item.approver_name || item.approver)
    .join('、');
});

function getLastNodeKey(nodes: FlowNodeViewModel[]) {
  return nodes.at(-1)?.key || 'start';
}

const flowNodes = computed<FlowNodeViewModel[]>(() => {
  if (!props.approvalInfo) return [];

  if (props.approvalInfo.workflow_nodes?.length) {
    return props.approvalInfo.workflow_nodes.map((node) => {
      const approverText = node.approvers?.length ? node.approvers.join('、') : '';
      const batchText = node.batch_names?.length ? node.batch_names.join(' / ') : '';
      const modeText = node.approval_mode_labels?.length ? node.approval_mode_labels.join(' / ') : '';
      const configuredText = node.configured_approvers?.length
        ? node.configured_approvers.join('；')
        : '';
      const statusMap: Record<string, {
        badge: string;
        subtitle: string;
        tone: 'danger' | 'info' | 'success' | 'warning';
      }> = {
        start: {
          badge: '开始',
          subtitle: '流程发起节点',
          tone: 'info',
        },
        current: {
          badge: '当前',
          subtitle: approverText || '待审批',
          tone: 'warning',
        },
        approved: {
          badge: '已通过',
          subtitle: approverText || '节点已完成',
          tone: 'success',
        },
        finished: {
          badge: '完成',
          subtitle: '流程已结束',
          tone: 'success',
        },
        rejected: {
          badge: '已拒绝',
          subtitle: approverText || '审批被驳回',
          tone: 'danger',
        },
        transferred: {
          badge: '已转交',
          subtitle: approverText || '审批已转交',
          tone: 'info',
        },
        pending: {
          badge: '未到达',
          subtitle: '等待流转',
          tone: 'info',
        },
        done: {
          badge: '已处理',
          subtitle: approverText || '节点已完成',
          tone: 'success',
        },
      };
      const stateMeta = statusMap[node.status] ?? statusMap.pending ?? {
        badge: '未到达',
        subtitle: '等待流转',
        tone: 'info' as const,
      };
      const captionParts = [
        batchText ? `批次：${batchText}` : '',
        modeText ? `方式：${modeText}` : '',
        configuredText ? `配置：${configuredText}` : '',
        node.comment || '',
        node.type_id === 2 ? '结束节点' : '',
      ].filter(Boolean);
      return {
        key: node.state_id,
        isCurrent: node.status === 'current',
        title: node.state_name,
        subtitle: stateMeta.subtitle,
        badge: stateMeta.badge,
        caption: captionParts.join(' | ') || undefined,
        time: formatDate(node.approval_time),
        tone: stateMeta.tone,
      };
    });
  }

  const nodes: FlowNodeViewModel[] = [
    {
      key: 'start',
      isCurrent: false,
      title: props.approvalInfo.business_number || props.approvalInfo.title || '发起审批',
      subtitle: props.approvalInfo.workflow_name || '审批流程',
      badge: '发起',
      caption: `当前节点：${props.approvalInfo.state_name || '-'} / 单据状态：${props.approvalInfo.business_status || '-'}`,
      tone: 'info',
    },
  ];

  historyRecords.value.forEach((record) => {
    nodes.push({
      key: record.id,
      isCurrent: false,
      title: record.approver_name || record.approver,
      subtitle: getApprovalStatusText(record.status),
      badge: getApprovalStatusText(record.status),
      caption: record.comment || '未填写审批意见',
      time: formatDate(record.approval_time || record.sys_create_datetime),
      status: record.status,
      tone: getApprovalStatusType(record.status),
    });
  });

  if (currentRecords.value.length) {
    nodes.push({
      key: 'pending',
      isCurrent: true,
      title: props.approvalInfo.state_name || '当前审批',
      subtitle: currentApproverSummary.value,
      badge: '待审批',
      caption: `待 ${currentRecords.value.length} 人处理`,
      tone: 'warning',
    });
  } else if (
    props.approvalInfo.business_status === 'approved' ||
    props.approvalInfo.business_status === 'completed'
  ) {
    nodes.push({
      key: 'finished',
      isCurrent: false,
      title: '审批结束',
      subtitle: props.approvalInfo.state_name || '流程已完成',
      badge: '完成',
      caption: `单据状态：${props.approvalInfo.business_status}`,
      tone: 'success',
    });
  }

  return nodes;
});

watch(
  flowNodes,
  (nodes) => {
    if (!nodes.length) {
      expandedKeys.value = [];
      return;
    }
    const currentNode = nodes.find((node) => node.isCurrent);
    if (!expandedKeys.value.length) {
      expandedKeys.value = [currentNode?.key || getLastNodeKey(nodes)];
      return;
    }
    expandedKeys.value = expandedKeys.value.filter((key) => nodes.some((node) => node.key === key));
    if (!expandedKeys.value.length) {
      expandedKeys.value = [currentNode?.key || getLastNodeKey(nodes)];
    }
  },
  { immediate: true },
);

function toggleNode(key: string) {
  if (expandedKeys.value.includes(key)) {
    expandedKeys.value = expandedKeys.value.filter((item) => item !== key);
    return;
  }
  expandedKeys.value = [...expandedKeys.value, key];
}

function isExpanded(key: string) {
  return expandedKeys.value.includes(key);
}
</script>

<template>
  <div v-if="approvalInfo" class="workflow-approval-flow">
    <div class="summary-strip" role="list">
      <div class="summary-strip__item" role="listitem">
        <span class="summary-strip__label">流程</span>
        <strong class="summary-strip__value">{{ approvalInfo.workflow_name || '-' }}</strong>
      </div>
      <div class="summary-strip__item" role="listitem">
        <span class="summary-strip__label">当前节点</span>
        <strong class="summary-strip__value">{{ approvalInfo.state_name || '-' }}</strong>
      </div>
      <div class="summary-strip__item" role="listitem">
        <span class="summary-strip__label">业务编号</span>
        <strong class="summary-strip__value">{{ approvalInfo.business_number || '-' }}</strong>
      </div>
      <div class="summary-strip__item" role="listitem">
        <span class="summary-strip__label">单据状态</span>
        <strong class="summary-strip__value">{{ approvalInfo.business_status || '-' }}</strong>
      </div>
    </div>

    <div class="flow-list">
      <div
        v-for="(node, index) in flowNodes"
        :key="node.key"
        class="flow-item"
      >
        <div class="flow-item__axis">
          <div class="flow-item__dot" :class="`is-${node.tone}`" />
          <div
            v-if="index < flowNodes.length - 1"
            class="flow-item__line"
          />
        </div>
        <div
          class="flow-item__card"
          :class="{ 'is-current': node.isCurrent }"
          @click="toggleNode(node.key)"
        >
          <div class="flow-item__header">
            <div class="flow-item__title">{{ node.title }}</div>
            <div class="flow-item__header-right">
              <ElTag
                :type="node.status !== undefined ? getApprovalStatusType(node.status) : node.tone"
                size="small"
              >
                {{ node.badge }}
              </ElTag>
              <span class="flow-item__toggle">{{ isExpanded(node.key) ? '收起' : '展开' }}</span>
            </div>
          </div>
          <div class="flow-item__subtitle">{{ node.subtitle }}</div>
          <div v-if="isExpanded(node.key)" class="flow-item__details">
            <div v-if="node.caption" class="flow-item__caption">{{ node.caption }}</div>
            <div v-if="node.time" class="flow-item__time">{{ node.time }}</div>
            <div v-if="node.isCurrent && approvalInfo.can_approve" class="flow-item__actions">
              <ElButton type="success" size="small" @click.stop="emit('approve')">
                审批通过
              </ElButton>
              <ElButton type="danger" size="small" @click.stop="emit('reject')">
                驳回
              </ElButton>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
  <div v-else class="workflow-empty">
    <ElEmpty description="当前单据还没有审批流程。" :image-size="72" />
    <div v-if="canSubmit" class="flow-empty-actions">
      <ElButton type="warning" @click="emit('submit')">
        提交审批
      </ElButton>
    </div>
  </div>
</template>

<style scoped>
.workflow-approval-flow {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.summary-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: stretch;
  gap: 0;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  background: var(--el-fill-color-blank);
  overflow: hidden;
}

.summary-strip__item {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 2px;
  flex: 1 1 140px;
  min-width: 0;
  padding: 8px 12px;
  border-right: 1px solid var(--el-border-color-extra-light);
}

.summary-strip__item:last-child {
  border-right: none;
}

.summary-strip__label {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  line-height: 1.2;
}

.summary-strip__value {
  color: var(--el-text-color-primary);
  font-size: 13px;
  font-weight: 600;
  line-height: 1.35;
  word-break: break-word;
}

.flow-list {
  display: flex;
  flex-direction: column;
}

.flow-item {
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr);
  gap: 14px;
}

.flow-item__axis {
  position: relative;
  display: flex;
  justify-content: center;
}

.flow-item__dot {
  width: 12px;
  height: 12px;
  border-radius: 999px;
  margin-top: 8px;
  border: 2px solid #fff;
  box-shadow: 0 0 0 2px rgba(148, 163, 184, 0.16);
  z-index: 1;
}

.flow-item__dot.is-info {
  background: var(--el-color-info);
}

.flow-item__dot.is-warning {
  background: var(--el-color-warning);
}

.flow-item__dot.is-success {
  background: var(--el-color-success);
}

.flow-item__dot.is-danger {
  background: var(--el-color-danger);
}

.flow-item__line {
  position: absolute;
  top: 20px;
  bottom: -16px;
  width: 2px;
  background: linear-gradient(180deg, rgba(148, 163, 184, 0.45), rgba(148, 163, 184, 0.12));
}

.flow-item__card {
  margin-bottom: 16px;
  padding: 14px 16px;
  border-radius: 12px;
  border: 1px solid var(--el-border-color-lighter);
  background: #fff;
  box-shadow: 0 8px 20px rgba(15, 23, 42, 0.04);
  cursor: pointer;
  transition:
    border-color 0.2s ease,
    box-shadow 0.2s ease;
}

.flow-item__card:hover {
  border-color: rgba(59, 130, 246, 0.28);
  box-shadow: 0 12px 24px rgba(15, 23, 42, 0.06);
}

.flow-item__card.is-current {
  border-color: rgba(245, 158, 11, 0.58);
  background: linear-gradient(180deg, rgba(255, 251, 235, 0.86), #fff);
  box-shadow: 0 14px 28px rgba(245, 158, 11, 0.12);
}

.flow-item__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.flow-item__header-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.flow-item__title {
  font-size: 15px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.flow-item__toggle {
  font-size: 12px;
  color: var(--el-color-primary);
}

.flow-item__subtitle {
  margin-top: 6px;
  color: var(--el-text-color-regular);
  line-height: 1.5;
}

.flow-item__details {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed var(--el-border-color-lighter);
}

.flow-item__caption {
  color: var(--el-text-color-secondary);
  line-height: 1.6;
}

.flow-item__time {
  margin-top: 8px;
  font-size: 12px;
  color: var(--el-text-color-disabled);
}

.flow-item__actions {
  margin-top: 12px;
  display: flex;
  gap: 10px;
}

.workflow-empty {
  display: flex;
  flex-direction: column;
}

.flow-empty-actions {
  display: flex;
  justify-content: center;
  margin-top: 12px;
}

@media (max-width: 768px) {
  .summary-strip__item {
    flex-basis: calc(50% - 1px);
    border-bottom: 1px solid var(--el-border-color-extra-light);
  }

  .summary-strip__item:nth-child(2n) {
    border-right: none;
  }

  .summary-strip__item:nth-last-child(-n + 2) {
    border-bottom: none;
  }
}
</style>

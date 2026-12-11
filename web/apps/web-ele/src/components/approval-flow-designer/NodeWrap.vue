<script lang="ts" setup>
import type { FlowNode, RoleOption, UserOption } from './types';

import { computed } from 'vue';

import AddNodeBtn from './AddNodeBtn.vue';

defineOptions({ name: 'NodeWrap' });

const props = defineProps<{
  node: FlowNode;
  roleOptions: RoleOption[];
  userOptions: UserOption[];
  readOnly?: boolean;
  /** 位于条件分支内部时，叶子节点不画假「流程结束」，只留竖线汇合 */
  inBranch?: boolean;
}>();

const emit = defineEmits<{
  select: [node: FlowNode];
  addApprover: [parentKey: string];
  addRoute: [parentKey: string];
  addCondition: [routeKey: string];
  remove: [nodeKey: string];
}>();

const summary = computed(() => {
  const n = props.node;
  if (n.type === 'start') return '发起人提交单据';
  if (n.type === 'end') return '流程结束';
  if (n.type === 'condition') {
    const expr = (n.conditionExpression || '').trim();
    return expr || '默认条件（其他情况走此分支）';
  }
  if (n.type === 'route') return '';
  if (n.approverTypeId === 5) return '上一级部门经理';
  if (n.approverTypeId === 7) return '本级部门负责人';
  if (n.approverTypeId === 6) return '发起人';
  if (n.approverTypeId === 4) {
    const ids = new Set(
      n.approvers
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
    );
    const names = props.roleOptions
      .filter((r) => ids.has(r.id))
      .map((r) => r.name || r.code);
    return names.length ? names.join('、') : n.approvers || '';
  }
  const usernames = new Set(
    n.approvers
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean),
  );
  const names = props.userOptions
    .filter((u) => usernames.has(u.username))
    .map((u) => u.name || u.username);
  return names.length ? names.join('、') : n.approvers || '';
});

const modeLabel = computed(() => {
  if (props.node.type !== 'approver') return '';
  return props.node.approvalMode === 2 ? '并行' : '串行';
});

function onClick() {
  if (props.node.type === 'end' || props.node.type === 'route') return;
  emit('select', props.node);
}

function onRemove(e: Event) {
  e.stopPropagation();
  emit('remove', props.node.nodeKey);
}

function bubbleSelect(n: FlowNode) {
  emit('select', n);
}
</script>

<template>
  <div class="afd-node-wrap" :class="{ 'is-branch': inBranch }">
    <!-- 条件路由：横向多分支，底部汇合到 childNode -->
    <template v-if="node.type === 'route'">
      <div class="afd-branch-wrap">
        <div v-if="!readOnly" class="afd-branch-toolbar">
          <button
            type="button"
            class="afd-add-branch-btn"
            @click="emit('addCondition', node.nodeKey)"
          >
            添加条件
          </button>
          <button
            type="button"
            class="afd-del-route-btn"
            @click="emit('remove', node.nodeKey)"
          >
            删除条件分支
          </button>
        </div>

        <div class="afd-branch-box">
          <div
            v-for="cond in node.conditionNodes || []"
            :key="cond.nodeKey"
            class="afd-col-box"
          >
            <div
              class="afd-node afd-node--condition afd-condition-node"
              :class="{ 'is-error': cond.error }"
              @click="emit('select', cond)"
            >
              <div class="afd-node__header">
                <span class="afd-node__title">
                  {{ cond.nodeName }}
                  <template v-if="cond.priorityLevel">
                    · 优先级{{ cond.priorityLevel }}
                  </template>
                </span>
                <span
                  v-if="!readOnly && (node.conditionNodes?.length || 0) > 2"
                  class="afd-node__close"
                  title="删除条件"
                  @click.stop="emit('remove', cond.nodeKey)"
                >
                  ×
                </span>
              </div>
              <div class="afd-node__body">
                {{
                  (cond.conditionExpression || '').trim() ||
                  '默认条件（其他情况走此分支）'
                }}
              </div>
            </div>

            <AddNodeBtn
              v-if="!readOnly"
              @add-approver="emit('addApprover', cond.nodeKey)"
              @add-route="emit('addRoute', cond.nodeKey)"
            />

            <NodeWrap
              v-if="cond.childNode"
              :node="cond.childNode"
              :role-options="roleOptions"
              :user-options="userOptions"
              :read-only="readOnly"
              in-branch
              @select="bubbleSelect"
              @add-approver="(k) => emit('addApprover', k)"
              @add-route="(k) => emit('addRoute', k)"
              @add-condition="(k) => emit('addCondition', k)"
              @remove="(k) => emit('remove', k)"
            />
            <!-- 空分支 / 叶子：竖线占位，拉齐列高汇合到底边 -->
            <div v-else class="afd-branch-spacer" />
          </div>
        </div>

        <!-- 汇合点：可继续添加节点，再接到结束 -->
        <AddNodeBtn
          v-if="!readOnly"
          @add-approver="emit('addApprover', node.nodeKey)"
          @add-route="emit('addRoute', node.nodeKey)"
        />

        <NodeWrap
          v-if="node.childNode"
          :node="node.childNode"
          :role-options="roleOptions"
          :user-options="userOptions"
          :read-only="readOnly"
          @select="bubbleSelect"
          @add-approver="(k) => emit('addApprover', k)"
          @add-route="(k) => emit('addRoute', k)"
          @add-condition="(k) => emit('addCondition', k)"
          @remove="(k) => emit('remove', k)"
        />
      </div>
    </template>

    <!-- 普通节点 -->
    <template v-else>
      <div
        class="afd-node"
        :class="[`afd-node--${node.type}`, { 'is-error': node.error }]"
        @click="onClick"
      >
        <div class="afd-node__header">
          <span class="afd-node__title">{{ node.nodeName }}</span>
          <span
            v-if="node.type === 'approver' && !readOnly"
            class="afd-node__close"
            title="删除"
            @click="onRemove"
          >
            ×
          </span>
        </div>
        <div class="afd-node__body">
          <template v-if="summary">
            <div
              v-if="modeLabel"
              style="margin-bottom: 2px; color: #909399; font-size: 12px"
            >
              {{ modeLabel }}审批
            </div>
            {{ summary }}
          </template>
          <span v-else class="afd-node__placeholder">
            {{ node.type === 'approver' ? '请设置审批人' : '点击设置' }}
          </span>
        </div>
      </div>

      <AddNodeBtn
        v-if="node.type !== 'end' && !readOnly"
        @add-approver="emit('addApprover', node.nodeKey)"
        @add-route="emit('addRoute', node.nodeKey)"
      />

      <NodeWrap
        v-if="node.childNode"
        :node="node.childNode"
        :role-options="roleOptions"
        :user-options="userOptions"
        :read-only="readOnly"
        :in-branch="inBranch"
        @select="bubbleSelect"
        @add-approver="(k) => emit('addApprover', k)"
        @add-route="(k) => emit('addRoute', k)"
        @add-condition="(k) => emit('addCondition', k)"
        @remove="(k) => emit('remove', k)"
      />

      <!-- 主链叶子：真结束文案；分支内叶子只拉竖线汇合 -->
      <template v-else-if="node.type !== 'end'">
        <div v-if="inBranch" class="afd-branch-spacer" />
        <template v-else>
          <div class="afd-end-line" />
          <div class="afd-end-circle" />
          <div class="afd-end-text">流程结束</div>
        </template>
      </template>
    </template>
  </div>
</template>

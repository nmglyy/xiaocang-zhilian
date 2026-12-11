<script lang="ts" setup>
import type { ApprovalBatch, State, Transition } from '#/api/workflow/simple';
import type { FlowNode, RoleOption, UserOption } from './types';

import { computed, ref, watch } from 'vue';

import { ElButton, ElMessage, ElMessageBox } from 'element-plus';

import {
  addConditionBranch,
  backendToTree,
  buildAgreeEdges,
  cloneTree,
  collectStateNodes,
  insertApproverAfter,
  insertRouteAfter,
  removeNodeByKey,
  serializeTreeForLabel,
  updateNodeByKey,
  validateTree,
} from './adapter';
import ApproverDrawer from './ApproverDrawer.vue';
import ConditionDrawer from './ConditionDrawer.vue';
import NodeWrap from './NodeWrap.vue';
import { createDefaultTree } from './types';

import './style.css';

const props = defineProps<{
  states: State[];
  transitions: Transition[];
  batches: ApprovalBatch[];
  roleOptions: RoleOption[];
  userOptions: UserOption[];
  readOnly?: boolean;
}>();

const emit = defineEmits<{
  change: [tree: FlowNode];
}>();

const zoom = ref(100);
const tree = ref<FlowNode>(createDefaultTree());
const approverVisible = ref(false);
const conditionVisible = ref(false);
const editingNode = ref<FlowNode | null>(null);

watch(
  () => [props.states, props.transitions, props.batches] as const,
  () => {
    tree.value = backendToTree(props.states, props.transitions, props.batches);
  },
  { immediate: true, deep: true },
);

const scaleStyle = computed(() => ({
  transform: `scale(${zoom.value / 100})`,
}));

function bump() {
  emit('change', tree.value);
}

function onSelect(node: FlowNode) {
  if (props.readOnly) return;
  editingNode.value = node;
  if (node.type === 'condition') {
    conditionVisible.value = true;
    return;
  }
  if (node.type === 'start' || node.type === 'approver') {
    approverVisible.value = true;
  }
}

function onAddApprover(parentKey: string) {
  tree.value = insertApproverAfter(tree.value, parentKey);
  bump();
}

function onAddRoute(parentKey: string) {
  tree.value = insertRouteAfter(tree.value, parentKey);
  bump();
}

function onAddCondition(routeKey: string) {
  tree.value = addConditionBranch(tree.value, routeKey);
  bump();
}

async function onRemove(nodeKey: string) {
  try {
    await ElMessageBox.confirm('确定删除该节点？', '提示', { type: 'warning' });
  } catch {
    return;
  }
  tree.value = removeNodeByKey(tree.value, nodeKey);
  bump();
}

function onSaveNode(patch: Partial<FlowNode>) {
  if (!editingNode.value) return;
  tree.value = updateNodeByKey(tree.value, editingNode.value.nodeKey, patch);
  bump();
}

function zoomIn() {
  zoom.value = Math.min(150, zoom.value + 10);
}

function zoomOut() {
  zoom.value = Math.max(50, zoom.value - 10);
}

function getTree() {
  return tree.value;
}

function validate() {
  const result = validateTree(tree.value);
  if (!result.ok) {
    ElMessage.warning(result.message || '请完善流程配置');
    tree.value = cloneTree(tree.value);
  }
  return result;
}

function getOrderedNodes() {
  return collectStateNodes(tree.value);
}

function getAgreeEdges() {
  return buildAgreeEdges(tree.value);
}

function getLabelPayload() {
  return serializeTreeForLabel(tree.value);
}

defineExpose({
  getTree,
  validate,
  getOrderedNodes,
  getAgreeEdges,
  getLabelPayload,
});
</script>

<template>
  <div class="afd-designer">
    <div class="afd-zoom">
      <ElButton size="small" @click="zoomOut">－</ElButton>
      <span style="min-width: 48px; text-align: center; font-size: 13px">
        {{ zoom }}%
      </span>
      <ElButton size="small" @click="zoomIn">＋</ElButton>
    </div>
    <div class="afd-box-scale" :style="scaleStyle">
      <NodeWrap
        :node="tree"
        :role-options="roleOptions"
        :user-options="userOptions"
        :read-only="readOnly"
        @select="onSelect"
        @add-approver="onAddApprover"
        @add-route="onAddRoute"
        @add-condition="onAddCondition"
        @remove="onRemove"
      />
    </div>

    <ApproverDrawer
      v-model="approverVisible"
      :node="editingNode"
      :role-options="roleOptions"
      :user-options="userOptions"
      @save="onSaveNode"
    />
    <ConditionDrawer
      v-model="conditionVisible"
      :node="editingNode"
      @save="onSaveNode"
    />
  </div>
</template>

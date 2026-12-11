<script lang="ts" setup>
import type {
  ApprovalBatch,
  State,
  Transition,
  Workflow,
} from '#/api/workflow/simple';
import type { FlowNode } from '#/components/approval-flow-designer';

import { computed, ref } from 'vue';

import { ApprovalFlowDesigner } from '#/components/approval-flow-designer';
import { ZqDrawer } from '#/components/zq-drawer';
import { getSimpleRoleListApi } from '#/api/core/role';
import { getUserOptionsApi } from '#/api/core/user';
import {
  createApprovalBatch,
  createState,
  createTransition,
  deleteApprovalBatch,
  deleteState,
  deleteTransition,
  listApprovalBatches,
  listStates,
  listTransitions,
  updateApprovalBatch,
  updateState,
} from '#/api/workflow/simple';
import { ElButton, ElMessage, ElTag } from 'element-plus';

const drawerVisible = ref(false);
const loading = ref(false);
const saving = ref(false);
const workflow = ref<Workflow | null>(null);
const states = ref<State[]>([]);
const transitions = ref<Transition[]>([]);
const approvalBatches = ref<ApprovalBatch[]>([]);
const roleOptions = ref<Array<{ code: string; id: string; name: string }>>([]);
const userOptions = ref<Array<{ id: string; name: string; username: string }>>([]);
const designerRef = ref<InstanceType<typeof ApprovalFlowDesigner>>();
const dirty = ref(false);

async function ensureRoleOptionsLoaded() {
  if (roleOptions.value.length) return;
  const roles = (await getSimpleRoleListApi()) as Array<{
    code: string;
    id: string;
    name: string;
  }>;
  roleOptions.value = roles || [];
}

async function ensureUserOptionsLoaded() {
  if (userOptions.value.length) return;
  const users = (await getUserOptionsApi()) as Array<{
    id: string;
    name: string;
    username: string;
  }>;
  userOptions.value = users || [];
}

async function load() {
  if (!workflow.value) return;
  loading.value = true;
  try {
    await ensureRoleOptionsLoaded();
    await ensureUserOptionsLoaded();
    const stateResp = await listStates({
      workflow_id: workflow.value.id,
      page: 1,
      pageSize: 200,
    });
    states.value = ((stateResp as any).items ?? []) as State[];

    const edgeResp = await listTransitions({
      workflow_id: workflow.value.id,
      page: 1,
      pageSize: 500,
    });
    transitions.value = ((edgeResp as any).items ?? []) as Transition[];

    const batchResp = await listApprovalBatches({
      workflow_id: workflow.value.id,
      page: 1,
      pageSize: 500,
    });
    approvalBatches.value = ((batchResp as any).items ?? []) as ApprovalBatch[];
    dirty.value = false;
  } finally {
    loading.value = false;
  }
}

function open(data: Workflow) {
  workflow.value = data;
  drawerVisible.value = true;
  load();
}

function close() {
  drawerVisible.value = false;
}

defineExpose({ open, close });

function onTreeChange(_tree: FlowNode) {
  dirty.value = true;
}

function typeIdOf(node: FlowNode) {
  if (node.type === 'start') return 1;
  if (node.type === 'end') return 2;
  return 0;
}

async function saveFlow() {
  if (!workflow.value || !designerRef.value) return;
  const result = designerRef.value.validate();
  if (!result.ok) return;

  const nodes = designerRef.value.getOrderedNodes() as FlowNode[];
  const edges = designerRef.value.getAgreeEdges() as Array<{
    fromKey: string;
    toKey: string;
    name: string;
    expression: string;
  }>;

  saving.value = true;
  try {
    const wfId = workflow.value.id;
    const keyToStateId = new Map<string, string>();
    const keepStateIds = new Set<string>();
    const resolved: Array<FlowNode & { stateId: string }> = [];

    for (const edge of transitions.value) {
      await deleteTransition(edge.id);
    }

    for (let i = 0; i < nodes.length; i++) {
      const node = nodes[i]!;
      const typeId = typeIdOf(node);
      const payload: Partial<State> = {
        workflow_id: wfId,
        name: node.nodeName,
        type_id: typeId,
        order_id: i + 1,
        is_hidden: false,
        participant_type_id: typeId === 1 ? 5 : 1,
        participant: typeId === 1 ? 'creator' : '',
        distribute_type_id: 1,
        state_field_str: '{}',
        // 设计器树可能很长，先写空，最后统一写入初始状态 label
        label: '{}',
      };

      let stateId = node.stateId;
      if (stateId) {
        await updateState(stateId, payload);
      } else {
        const created = (await createState(payload)) as State;
        stateId = created.id;
      }
      keyToStateId.set(node.nodeKey, stateId);
      keepStateIds.add(stateId);
      resolved.push({ ...node, stateId });
    }

    // 更新树里的 stateId 后再写一次 label，保证缓存含最新 id
    const tree = designerRef.value.getTree() as FlowNode;
    const patchIds = (n: FlowNode | null | undefined) => {
      if (!n) return;
      if (keyToStateId.has(n.nodeKey)) {
        n.stateId = keyToStateId.get(n.nodeKey);
      }
      n.conditionNodes?.forEach(patchIds);
      patchIds(n.childNode);
    };
    patchIds(tree);
    const startResolved = resolved.find((n) => n.type === 'start');
    if (startResolved) {
      await updateState(startResolved.stateId, {
        workflow_id: wfId,
        name: startResolved.nodeName,
        type_id: 1,
        order_id: 1,
        is_hidden: false,
        participant_type_id: 5,
        participant: 'creator',
        distribute_type_id: 1,
        state_field_str: '{}',
        label: JSON.stringify({ afd: tree }),
      });
    }

    for (const state of states.value) {
      if (!keepStateIds.has(state.id)) {
        const relatedBatches = approvalBatches.value.filter(
          (b) => b.state_id === state.id,
        );
        for (const batch of relatedBatches) {
          await deleteApprovalBatch(batch.id);
        }
        await deleteState(state.id);
      }
    }

    const endId = resolved.find((n) => n.type === 'end')?.stateId;
    for (const edge of edges) {
      const fromId = keyToStateId.get(edge.fromKey);
      const toId = keyToStateId.get(edge.toKey);
      if (!fromId || !toId || fromId === toId) continue;
      await createTransition({
        workflow_id: wfId,
        name: edge.name || '同意',
        source_state_id: fromId,
        destination_state_id: toId,
        attribute_type_id: 1,
        field_require_check: true,
        condition_expression: edge.expression
          ? JSON.stringify([
              { expression: edge.expression, target_state_id: toId },
            ])
          : '[]',
      });
    }

    // 审批节点拒绝 → 结束
    for (const node of resolved) {
      if (node.type !== 'approver' || !endId) continue;
      await createTransition({
        workflow_id: wfId,
        name: '拒绝',
        source_state_id: node.stateId,
        destination_state_id: endId,
        attribute_type_id: 2,
        field_require_check: false,
        condition_expression: '[]',
      });
    }

    const keepBatchIds = new Set<string>();
    for (const node of resolved) {
      if (node.type !== 'approver') continue;
      const batchPayload = {
        workflow_id: wfId,
        state_id: node.stateId,
        batch_no: 1,
        batch_name: node.nodeName,
        approval_mode: node.approvalMode,
        approver_type_id: node.approverTypeId,
        approvers: node.approvers,
        pass_condition: node.passCondition,
        allow_transfer: node.allowTransfer,
        transfer_scope: node.transferScope,
        time_limit: 0,
        timeout_action: 0,
      };
      if (node.batchId) {
        await updateApprovalBatch(node.batchId, batchPayload);
        keepBatchIds.add(node.batchId);
      } else {
        const created = (await createApprovalBatch(batchPayload)) as ApprovalBatch;
        keepBatchIds.add(created.id);
      }
    }
    for (const batch of approvalBatches.value) {
      if (!keepBatchIds.has(batch.id) && keepStateIds.has(batch.state_id)) {
        await deleteApprovalBatch(batch.id);
      }
    }

    ElMessage.success('流程已保存');
    dirty.value = false;
    await load();
  } catch (error: any) {
    ElMessage.error(error?.message || '保存失败');
  } finally {
    saving.value = false;
  }
}

const title = computed(() =>
  workflow.value?.name ? `工作流配置 · ${workflow.value.name}` : '工作流配置',
);
</script>

<template>
  <ZqDrawer
    v-model="drawerVisible"
    :title="title"
    size="92%"
    :show-footer="false"
    :loading="loading"
  >
    <div class="drawer-head">
      <div>
        <div class="title">{{ workflow?.name || '工作流配置' }}</div>
        <div class="desc">
          点击节点设置审批人/条件；「+」可添加审批人或条件分支
          <el-tag v-if="dirty" size="small" type="warning" class="ml-2">未保存</el-tag>
        </div>
      </div>
      <div class="toolbar">
        <el-button @click="load">刷新</el-button>
        <el-button type="primary" :loading="saving" @click="saveFlow">
          保存流程
        </el-button>
      </div>
    </div>

    <ApprovalFlowDesigner
      ref="designerRef"
      :states="states"
      :transitions="transitions"
      :batches="approvalBatches"
      :role-options="roleOptions"
      :user-options="userOptions"
      @change="onTreeChange"
    />
  </ZqDrawer>
</template>

<style scoped>
.drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.title {
  font-size: 16px;
  font-weight: 600;
}
.desc {
  margin-top: 2px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.toolbar {
  display: flex;
  gap: 8px;
}
.ml-2 {
  margin-left: 8px;
}
</style>

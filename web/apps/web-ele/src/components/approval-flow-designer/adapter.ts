import type { ApprovalBatch, State, Transition } from '#/api/workflow/simple';

import {
  createDefaultTree,
  createEmptyApprover,
  createEmptyCondition,
  createEmptyRoute,
  isStateNode,
  type FlowNode,
} from './types';

/** Vue Proxy 不能 structuredClone，用 JSON 深拷贝 */
export function cloneTree<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

function batchForState(
  batches: ApprovalBatch[],
  stateId: string,
): ApprovalBatch | undefined {
  return batches
    .filter((b) => b.state_id === stateId)
    .sort((a, b) => a.batch_no - b.batch_no)[0];
}

function pickAgreeNext(
  fromId: string,
  transitions: Transition[],
  visited: Set<string>,
): string | null {
  const outs = transitions.filter(
    (t) =>
      t.source_state_id === fromId &&
      (t.attribute_type_id ?? 1) === 1 &&
      !visited.has(t.destination_state_id),
  );
  if (!outs.length) return null;
  outs.sort((a, b) => a.name.localeCompare(b.name));
  return outs[0]!.destination_state_id;
}

function stateToNode(
  state: State,
  type: FlowNode['type'],
  batch?: ApprovalBatch,
): FlowNode {
  return {
    nodeKey: state.id,
    stateId: state.id,
    type,
    nodeName: state.name,
    batchId: batch?.id,
    approvalMode: batch?.approval_mode ?? 1,
    approverTypeId: batch?.approver_type_id ?? (type === 'start' ? 6 : 1),
    approvers: batch?.approvers ?? '',
    passCondition: batch?.pass_condition ?? 100,
    allowTransfer: batch?.allow_transfer ?? type === 'approver',
    transferScope: batch?.transfer_scope ?? '',
    childNode: null,
  };
}

function parseLabel(label?: string): Record<string, any> {
  if (!label) return {};
  try {
    return JSON.parse(label);
  } catch {
    return {};
  }
}

/** 将后端数据转成树；优先使用发起节点 label 中缓存的 afd 树 */
export function backendToTree(
  states: State[],
  transitions: Transition[],
  batches: ApprovalBatch[],
): FlowNode {
  if (!states.length) return createDefaultTree();

  const start = states.find((s) => s.type_id === 1);
  if (start) {
    const meta = parseLabel(start.label);
    if (meta?.afd && typeof meta.afd === 'object') {
      return hydrateTreeIds(meta.afd as FlowNode, states, batches);
    }
  }

  return linearBackendToTree(states, transitions, batches);
}

/** 用最新 state/batch id 回填缓存树 */
function hydrateTreeIds(
  tree: FlowNode,
  states: State[],
  batches: ApprovalBatch[],
): FlowNode {
  const byNameType = new Map<string, State>();
  states.forEach((s) => {
    const key = `${s.type_id}|${s.name}|${s.order_id}`;
    byNameType.set(key, s);
    if (s.id) byNameType.set(s.id, s);
  });

  const walk = (node: FlowNode | null | undefined) => {
    if (!node) return;
    if (isStateNode(node)) {
      const matched =
        (node.stateId && states.find((s) => s.id === node.stateId)) ||
        states.find((s) => s.name === node.nodeName && typeIdOfNode(node) === s.type_id);
      if (matched) {
        node.stateId = matched.id;
        node.nodeKey = matched.id;
        const batch = batchForState(batches, matched.id);
        if (batch) {
          node.batchId = batch.id;
          node.approvalMode = batch.approval_mode;
          node.approverTypeId = batch.approver_type_id;
          node.approvers = batch.approvers;
          node.passCondition = batch.pass_condition;
          node.allowTransfer = batch.allow_transfer;
          node.transferScope = batch.transfer_scope;
        }
      }
    }
    node.conditionNodes?.forEach(walk);
    walk(node.childNode);
  };
  const clone = cloneTree(tree);
  walk(clone);
  return clone;
}

function typeIdOfNode(node: FlowNode) {
  if (node.type === 'start') return 1;
  if (node.type === 'end') return 2;
  return 0;
}

function linearBackendToTree(
  states: State[],
  transitions: Transition[],
  batches: ApprovalBatch[],
): FlowNode {
  const byId = new Map(states.map((s) => [s.id, s]));
  const start =
    states.find((s) => s.type_id === 1) ||
    [...states].sort((a, b) => a.order_id - b.order_id)[0];
  const end = states.find((s) => s.type_id === 2);
  if (!start) return createDefaultTree();

  const visited = new Set<string>([start.id]);
  const chain: State[] = [start];
  let cursor = start.id;
  while (true) {
    const nextId = pickAgreeNext(cursor, transitions, visited);
    if (!nextId) break;
    const next = byId.get(nextId);
    if (!next) break;
    visited.add(nextId);
    chain.push(next);
    cursor = nextId;
    if (next.type_id === 2) break;
  }

  if (chain.length === 1) {
    const middles = states
      .filter((s) => s.id !== start.id && s.type_id !== 2)
      .sort((a, b) => a.order_id - b.order_id);
    chain.push(...middles);
    if (end && !chain.some((s) => s.id === end.id)) chain.push(end);
  } else if (end && !chain.some((s) => s.id === end.id)) {
    chain.push(end);
  }

  let root: FlowNode | null = null;
  let prev: FlowNode | null = null;
  chain.forEach((state, index) => {
    let type: FlowNode['type'] = 'approver';
    if (state.type_id === 1 || index === 0) type = 'start';
    else if (state.type_id === 2 || (end && state.id === end.id)) type = 'end';
    const node = stateToNode(state, type, batchForState(batches, state.id));
    if (!root) root = node;
    if (prev) prev.childNode = node;
    prev = node;
  });

  if (!root) return createDefaultTree();
  let tail: FlowNode = root;
  while (tail.childNode) tail = tail.childNode;
  if (tail.type !== 'end') {
    tail.childNode = {
      nodeKey: end?.id || 'end',
      stateId: end?.id,
      type: 'end',
      nodeName: end?.name || '结束',
      approvalMode: 1,
      approverTypeId: 1,
      approvers: '',
      passCondition: 100,
      allowTransfer: false,
      transferScope: '',
      childNode: null,
    };
  }
  return root;
}

/** 深度优先收集所有状态节点（不含 route/condition） */
export function collectStateNodes(root: FlowNode): FlowNode[] {
  const list: FlowNode[] = [];
  const walk = (node: FlowNode | null | undefined) => {
    if (!node) return;
    if (isStateNode(node)) list.push(node);
    node.conditionNodes?.forEach(walk);
    walk(node.childNode);
  };
  walk(root);
  return list;
}

/** 兼容旧调用 */
export function flattenTree(root: FlowNode): FlowNode[] {
  return collectStateNodes(root);
}

function findParent(
  root: FlowNode,
  nodeKey: string,
): { parent: FlowNode; from: 'child' | 'condition'; index?: number } | null {
  const walk = (
    node: FlowNode,
  ): { parent: FlowNode; from: 'child' | 'condition'; index?: number } | null => {
    if (node.childNode?.nodeKey === nodeKey) {
      return { parent: node, from: 'child' };
    }
    if (node.conditionNodes) {
      for (let i = 0; i < node.conditionNodes.length; i++) {
        if (node.conditionNodes[i]!.nodeKey === nodeKey) {
          return { parent: node, from: 'condition', index: i };
        }
        const hit = walk(node.conditionNodes[i]!);
        if (hit) return hit;
      }
    }
    if (node.childNode) {
      const hit = walk(node.childNode);
      if (hit) return hit;
    }
    return null;
  };
  return walk(root);
}

function findNode(root: FlowNode, nodeKey: string): FlowNode | null {
  if (root.nodeKey === nodeKey) return root;
  if (root.conditionNodes) {
    for (const c of root.conditionNodes) {
      const hit = findNode(c, nodeKey);
      if (hit) return hit;
    }
  }
  if (root.childNode) return findNode(root.childNode, nodeKey);
  return null;
}

/** 在指定节点后插入审批 / 条件路由 */
export function insertNodeAfter(
  root: FlowNode,
  parentKey: string,
  kind: 'approver' | 'route',
): FlowNode {
  const clone = cloneTree(root);
  const target = findNode(clone, parentKey);
  if (!target || target.type === 'end') return clone;

  const next = target.childNode;
  if (kind === 'approver') {
    const created = createEmptyApprover('审批人');
    created.childNode = next;
    target.childNode = created;
  } else {
    const route = createEmptyRoute();
    route.childNode = next;
    target.childNode = route;
  }
  return clone;
}

export function insertApproverAfter(root: FlowNode, parentKey: string): FlowNode {
  return insertNodeAfter(root, parentKey, 'approver');
}

export function insertRouteAfter(root: FlowNode, parentKey: string): FlowNode {
  return insertNodeAfter(root, parentKey, 'route');
}

/** 给路由节点追加条件分支 */
export function addConditionBranch(root: FlowNode, routeKey: string): FlowNode {
  const clone = cloneTree(root);
  const route = findNode(clone, routeKey);
  if (!route || route.type !== 'route') return clone;
  const list = route.conditionNodes || [];
  // 默认条件（无表达式）保持最后
  const defaults = list.filter((c) => !c.conditionExpression?.trim());
  const normals = list.filter((c) => !!c.conditionExpression?.trim());
  normals.push(createEmptyCondition(`条件${normals.length + 1}`, normals.length + 1));
  route.conditionNodes = [
    ...normals.map((c, i) => ({ ...c, priorityLevel: i + 1 })),
    ...(defaults.length
      ? defaults.map((c, i) => ({
          ...c,
          nodeName: '默认',
          priorityLevel: normals.length + i + 1,
        }))
      : [createEmptyCondition('默认', normals.length + 1, true)]),
  ];
  return clone;
}

export function removeNodeByKey(root: FlowNode, nodeKey: string): FlowNode {
  const clone = cloneTree(root);
  if (clone.nodeKey === nodeKey) return clone;

  const hit = findParent(clone, nodeKey);
  if (!hit) return clone;

  if (hit.from === 'condition' && hit.index !== undefined) {
    const list = hit.parent.conditionNodes || [];
    if (list.length <= 2) return clone; // 至少保留两个条件
    list.splice(hit.index, 1);
    list.forEach((c, i) => {
      c.priorityLevel = i + 1;
    });
    return clone;
  }

  const target = hit.parent.childNode;
  if (!target) return clone;
  if (target.type === 'start' || target.type === 'end') return clone;

  if (target.type === 'route') {
    // 删除路由：用其 childNode（汇合后）替换
    hit.parent.childNode = target.childNode;
    return clone;
  }

  hit.parent.childNode = target.childNode;
  return clone;
}

export function updateNodeByKey(
  root: FlowNode,
  nodeKey: string,
  patch: Partial<FlowNode>,
): FlowNode {
  const clone = cloneTree(root);
  const node = findNode(clone, nodeKey);
  if (!node) return clone;
  const keepChild = node.childNode;
  const keepConditions = node.conditionNodes;
  Object.assign(node, patch, {
    nodeKey: node.nodeKey,
    childNode: keepChild,
    conditionNodes: keepConditions,
  });
  return clone;
}

export function validateTree(root: FlowNode): { ok: boolean; message?: string } {
  const approvers = collectStateNodes(root).filter((n) => n.type === 'approver');
  if (!approvers.length) {
    return { ok: false, message: '请至少添加一个审批节点' };
  }

  let invalid: FlowNode | null = null;
  const walk = (node: FlowNode | null | undefined) => {
    if (!node || invalid) return;
    if (node.type === 'approver') {
      if (!node.nodeName.trim()) {
        node.error = true;
        invalid = node;
        return;
      }
      if ([1, 2].includes(node.approverTypeId) && !node.approvers.trim()) {
        node.error = true;
        invalid = node;
        return;
      }
      if (node.approverTypeId === 4 && !node.approvers.trim()) {
        node.error = true;
        invalid = node;
        return;
      }
    }
    if (node.type === 'route') {
      const conditions = node.conditionNodes || [];
      if (conditions.length < 2) {
        node.error = true;
        invalid = node;
        return;
      }
    }
    if (node.type === 'condition') {
      // 非默认分支建议填写表达式，但不强制（最后一个可为空作默认）
    }
    node.conditionNodes?.forEach(walk);
    walk(node.childNode);
  };
  walk(root);

  if (invalid) {
    const n = invalid as FlowNode;
    if (n.type === 'approver') {
      return { ok: false, message: `请完善审批节点「${n.nodeName || '审批人'}」` };
    }
    return { ok: false, message: '请完善条件分支配置' };
  }
  return { ok: true };
}

/** 导出供启动节点 label 缓存 */
export function serializeTreeForLabel(tree: FlowNode): string {
  return JSON.stringify({ afd: tree });
}

/**
 * 遍历树，产出「同意」流转边：
 * { fromKey, toKey, name, expression }
 * from/to 为状态节点的 nodeKey
 */
export function buildAgreeEdges(root: FlowNode): Array<{
  fromKey: string;
  toKey: string;
  name: string;
  expression: string;
}> {
  const edges: Array<{
    fromKey: string;
    toKey: string;
    name: string;
    expression: string;
  }> = [];

  const firstStateKey = (node: FlowNode | null | undefined): string | null => {
    if (!node) return null;
    if (isStateNode(node)) return node.nodeKey;
    if (node.type === 'route') {
      // 路由本身不是状态，取汇合后或第一分支
      return firstStateKey(node.childNode) || firstStateKey(node.conditionNodes?.[0]);
    }
    if (node.type === 'condition') return firstStateKey(node.childNode);
    return firstStateKey(node.childNode);
  };

  const lastStateKeysInBranch = (node: FlowNode | null | undefined): string[] => {
    if (!node) return [];
    if (node.type === 'route') {
      const keys: string[] = [];
      (node.conditionNodes || []).forEach((c) => {
        keys.push(...lastStateKeysInBranch(c.childNode));
      });
      // 若分支为空，则入口直接到汇合，不算 last
      if (node.childNode) {
        // 分支末尾接到汇合前的状态；汇合后的边另算
      }
      if (!keys.length) {
        // 所有分支都空，则没有本段末状态
        return [];
      }
      return keys;
    }
    if (isStateNode(node)) {
      if (!node.childNode) return [node.nodeKey];
      if (node.childNode.type === 'route') {
        const branchEnds = lastStateKeysInBranch(node.childNode);
        if (branchEnds.length) return branchEnds;
        // 路由后还有 child
        const after = firstStateKey(node.childNode.childNode);
        return after ? lastStateKeysInBranch(node.childNode.childNode) : [node.nodeKey];
      }
      const deeper = lastStateKeysInBranch(node.childNode);
      return deeper.length ? deeper : [node.nodeKey];
    }
    if (node.type === 'condition') {
      return lastStateKeysInBranch(node.childNode);
    }
    return lastStateKeysInBranch(node.childNode);
  };

  const walk = (node: FlowNode | null | undefined, prevStateKey: string | null) => {
    if (!node) return;

    if (node.type === 'route') {
      const conditions = node.conditionNodes || [];
      conditions.forEach((cond, idx) => {
        const target = firstStateKey(cond.childNode) || firstStateKey(node.childNode);
        if (prevStateKey && target) {
          const isLast = idx === conditions.length - 1;
          const expr = (cond.conditionExpression || '').trim();
          edges.push({
            fromKey: prevStateKey,
            toKey: target,
            name: cond.nodeName || `条件${idx + 1}`,
            expression: expr || (isLast ? '' : ''),
          });
        }
        // 进入分支内部，prev 为分支内状态链
        if (cond.childNode) {
          if (isStateNode(cond.childNode)) {
            walk(cond.childNode, cond.childNode.nodeKey);
          } else {
            walk(cond.childNode, prevStateKey);
          }
        }
      });
      // 各分支末尾 → 汇合后首个状态
      const mergeTarget = firstStateKey(node.childNode);
      if (mergeTarget) {
        (node.conditionNodes || []).forEach((cond) => {
          const ends = lastStateKeysInBranch(cond.childNode);
          if (ends.length) {
            ends.forEach((endKey) => {
              if (endKey !== mergeTarget) {
                edges.push({
                  fromKey: endKey,
                  toKey: mergeTarget,
                  name: '同意',
                  expression: '',
                });
              }
            });
          } else if (prevStateKey && prevStateKey !== mergeTarget) {
            // 空分支：入口已连到 merge，无需再连
          }
        });
      }
      walk(node.childNode, mergeTarget || prevStateKey);
      return;
    }

    if (isStateNode(node)) {
      const next = node.childNode;
      if (next) {
        if (next.type === 'route') {
          walk(next, node.nodeKey);
        } else {
          const to = firstStateKey(next);
          if (to) {
            edges.push({
              fromKey: node.nodeKey,
              toKey: to,
              name: '同意',
              expression: '',
            });
          }
          walk(next, node.nodeKey);
        }
      }
      return;
    }

    walk(node.childNode, prevStateKey);
  };

  walk(root, null);

  // 去重
  const seen = new Set<string>();
  return edges.filter((e) => {
    const k = `${e.fromKey}->${e.toKey}|${e.name}|${e.expression}`;
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });
}

export type FlowNodeType = 'start' | 'approver' | 'end' | 'route' | 'condition';

export interface FlowNode {
  /** 本地唯一键 */
  nodeKey: string;
  /** 后端 State.id（仅 start/approver/end） */
  stateId?: string;
  type: FlowNodeType;
  nodeName: string;
  batchId?: string;
  approvalMode: number;
  approverTypeId: number;
  approvers: string;
  passCondition: number;
  allowTransfer: boolean;
  transferScope: string;
  /** 条件表达式，如 {amount} > 1000；空表示默认分支 */
  conditionExpression?: string;
  priorityLevel?: number;
  /** 路由节点的条件分支 */
  conditionNodes?: FlowNode[];
  childNode: FlowNode | null;
  error?: boolean;
}

export interface RoleOption {
  id: string;
  name: string;
  code: string;
}

export interface UserOption {
  id: string;
  name: string;
  username: string;
}

function uid(prefix = 'n') {
  return `${prefix}_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

export function createEmptyApprover(name = '审批人'): FlowNode {
  return {
    nodeKey: uid('ap'),
    type: 'approver',
    nodeName: name,
    approvalMode: 1,
    approverTypeId: 1,
    approvers: '',
    passCondition: 100,
    allowTransfer: true,
    transferScope: '',
    childNode: null,
  };
}

export function createEmptyCondition(
  name: string,
  priority: number,
  isDefault = false,
): FlowNode {
  return {
    nodeKey: uid('cd'),
    type: 'condition',
    nodeName: name,
    approvalMode: 1,
    approverTypeId: 1,
    approvers: '',
    passCondition: 100,
    allowTransfer: false,
    transferScope: '',
    conditionExpression: isDefault ? '' : '',
    priorityLevel: priority,
    childNode: null,
  };
}

export function createEmptyRoute(): FlowNode {
  return {
    nodeKey: uid('rt'),
    type: 'route',
    nodeName: '条件分支',
    approvalMode: 1,
    approverTypeId: 1,
    approvers: '',
    passCondition: 100,
    allowTransfer: false,
    transferScope: '',
    conditionNodes: [
      createEmptyCondition('条件1', 1),
      createEmptyCondition('默认', 2, true),
    ],
    childNode: null,
  };
}

export function createDefaultTree(): FlowNode {
  const endNode: FlowNode = {
    nodeKey: 'end',
    type: 'end',
    nodeName: '结束',
    approvalMode: 1,
    approverTypeId: 1,
    approvers: '',
    passCondition: 100,
    allowTransfer: false,
    transferScope: '',
    childNode: null,
  };
  return {
    nodeKey: 'start',
    type: 'start',
    nodeName: '发起人',
    approvalMode: 1,
    approverTypeId: 6,
    approvers: '',
    passCondition: 100,
    allowTransfer: false,
    transferScope: '',
    childNode: endNode,
  };
}

export function isStateNode(node: FlowNode) {
  return node.type === 'start' || node.type === 'approver' || node.type === 'end';
}

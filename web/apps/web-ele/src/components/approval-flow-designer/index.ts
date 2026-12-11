export { default as ApprovalFlowDesigner } from './index.vue';
export {
  addConditionBranch,
  backendToTree,
  buildAgreeEdges,
  collectStateNodes,
  flattenTree,
  insertApproverAfter,
  insertRouteAfter,
  removeNodeByKey,
  serializeTreeForLabel,
  updateNodeByKey,
  validateTree,
} from './adapter';
export type { FlowNode, RoleOption, UserOption } from './types';
export {
  createDefaultTree,
  createEmptyApprover,
  createEmptyRoute,
  isStateNode,
} from './types';

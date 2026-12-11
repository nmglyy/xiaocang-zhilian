import type { PageQuery, PageResult } from '#/api/common';
import { requestClient } from '#/api/request';

export interface Workflow {
  id: string;
  name: string;
  description: string;
  view_permission_check: boolean;
  limit_expression: string;
  display_form_str: string;
  title_template: string;
  content_template: string;
}

export interface WorkflowBusinessBinding {
  id: string;
  workflow_id: string;
  workflow_name: string;
  business_type: string;
  enabled: boolean;
  priority: number;
  remark: string;
}

export interface WorkflowCreate {
  name: string;
  description?: string;
  notices?: string;
  view_permission_check?: boolean;
  limit_expression?: string;
  display_form_str?: string;
  title_template?: string;
  content_template?: string;
}


export interface State {
  id: string;
  name: string;
  workflow_id: string;
  order_id: number;
  type_id: number;
  is_hidden?: boolean;
  enable_retreat?: boolean;
  remember_last_man_enable?: boolean;
  participant_type_id: number;
  participant: string;
  distribute_type_id?: number;
  state_field_str?: string;
  label?: string;
}

export interface Transition {
  id: string;
  name: string;
  workflow_id: string;
  source_state_id: string;
  destination_state_id: string;
  condition_expression?: string;
  attribute_type_id?: number;
  field_require_check?: boolean;
  alert_enable?: boolean;
  alert_text?: string;
}

export interface WorkflowGraph {
  workflow: Workflow;
  states: { id: string; label: string; type_id: number; order_id: number }[];
  transitions: { id: string; label: string; source: string; target: string }[];
}

export function listWorkflows(params?: PageQuery) {
  return requestClient.get<PageResult<Workflow>>(
    '/api/core/workflow/workflows',
    { params },
  );
}

export function createWorkflow(data: WorkflowCreate) {
  return requestClient.post<Workflow>('/api/core/workflow/workflows', data);
}

export function updateWorkflow(id: string, data: WorkflowCreate) {
  return requestClient.put<Workflow>(`/api/core/workflow/workflows/${id}`, data);
}

export function deleteWorkflow(id: string) {
  return requestClient.delete(`/api/core/workflow/workflows/${id}`);
}

export function listWorkflowBusinessBindings(params?: {
  workflow_id?: string;
  business_type?: string;
  enabled?: boolean;
}) {
  return requestClient.get<WorkflowBusinessBinding[]>('/api/core/workflow/business-bindings', {
    params,
  });
}

export function createWorkflowBusinessBinding(data: Omit<WorkflowBusinessBinding, 'id' | 'workflow_name'>) {
  return requestClient.post<WorkflowBusinessBinding>('/api/core/workflow/business-bindings', data);
}

export function updateWorkflowBusinessBinding(
  id: string,
  data: Omit<WorkflowBusinessBinding, 'id' | 'workflow_name'>,
) {
  return requestClient.put<WorkflowBusinessBinding>(`/api/core/workflow/business-bindings/${id}`, data);
}

export function deleteWorkflowBusinessBinding(id: string) {
  return requestClient.delete(`/api/core/workflow/business-bindings/${id}`);
}

export function getWorkflowGraph(workflowId: string) {
  return requestClient.get<WorkflowGraph>(
    `/api/core/workflow/graph/${workflowId}`,
  );
}

export function listStates(params?: { workflow_id?: string; page?: number; pageSize?: number }) {
  return requestClient.get<PageResult<State>>('/api/core/workflow/states', {
    params,
  });
}

export function createState(data: Partial<State>) {
  return requestClient.post<State>('/api/core/workflow/states', data);
}

export function updateState(id: string, data: Partial<State>) {
  return requestClient.put<State>(`/api/core/workflow/states/${id}`, data);
}

export function deleteState(id: string) {
  return requestClient.delete(`/api/core/workflow/states/${id}`);
}

export function listTransitions(params?: { workflow_id?: string; page?: number; pageSize?: number }) {
  return requestClient.get<PageResult<Transition>>(
    '/api/core/workflow/transitions',
    { params },
  );
}

export function createTransition(data: Partial<Transition>) {
  return requestClient.post<Transition>('/api/core/workflow/transitions', data);
}

export function updateTransition(id: string, data: Partial<Transition>) {
  return requestClient.put<Transition>(`/api/core/workflow/transitions/${id}`, data);
}

export function deleteTransition(id: string) {
  return requestClient.delete(`/api/core/workflow/transitions/${id}`);
}

// ========== 审批批次配置 ==========

export interface ApprovalBatch {
  id: string;
  workflow_id: string;
  state_id: string;
  batch_no: number;
  batch_name: string;
  approval_mode: number; // 1.串行 2.并行 3.条件
  approver_type_id: number;
  approvers: string;
  pass_condition: number;
  allow_transfer: boolean;
  transfer_scope: string;
  time_limit: number;
  timeout_action: number;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
}

export function listApprovalBatches(params?: {
  workflow_id?: string;
  state_id?: string;
  page?: number;
  pageSize?: number;
}) {
  return requestClient.get<PageResult<ApprovalBatch>>(
    '/api/core/workflow/approval-batches',
    { params },
  );
}

export function createApprovalBatch(data: Partial<ApprovalBatch>) {
  return requestClient.post<ApprovalBatch>('/api/core/workflow/approval-batches', data);
}

export function updateApprovalBatch(id: string, data: Partial<ApprovalBatch>) {
  return requestClient.put<ApprovalBatch>(`/api/core/workflow/approval-batches/${id}`, data);
}

export function deleteApprovalBatch(id: string) {
  return requestClient.delete(`/api/core/workflow/approval-batches/${id}`);
}

// ========== 审批记录 ==========

export interface ApprovalRecord {
  id: string;
  ticket_id: string;
  workflow_id: string;
  state_id: string;
  state_name: string;
  approver_type_id: number;
  approver: string;
  approver_name: string;
  status: number; // 0.待审批 1.已通过 2.已拒绝 3.已转交 4.已跳过
  comment: string;
  approval_time?: string;
  batch_no: number;
  is_required: boolean;
  transferred_from: string;
  transferred_to: string;
  sys_create_datetime?: string;
}

export interface TicketWithApproval {
  id: string;
  sn: string;
  title: string;
  workflow_id: string;
  state_id: string;
  participant: string;
  participant_type_id: number;
  current_approvers: ApprovalRecord[];
  approval_history: ApprovalRecord[];
  can_approve: boolean;
  can_transfer: boolean;
}

export interface ApprovalAction {
  ticket_id: string;
  action: 'approve' | 'reject' | 'transfer';
  comment?: string;
  transfer_to?: string;
}

export interface Ticket {
  id: string;
  sn: string;
  title: string;
  workflow_id: string;
  workflow_name: string;
  state_id: string;
  state_name: string;
  participant: string;
  participant_type_id: number;
  business_type: string;
  business_id: string;
  business_number: string;
  business_status: string;
  applicant: string;
  applicant_name: string;
  current_approver_names: string[];
  latest_action_status?: number | null;
  latest_action_label: string;
  latest_action_time?: string;
  created_at?: string;
  updated_at?: string;
  can_approve?: boolean;
}

// ========== 待审批/已审批 ==========

export function getTodoTickets(params?: {
  workflow_id?: string;
  keyword?: string;
  page?: number;
  pageSize?: number;
}) {
  return requestClient.get<PageResult<Ticket>>('/api/core/workflow/tickets/todo', {
    params,
  });
}

export function getDoneTickets(params?: {
  workflow_id?: string;
  keyword?: string;
  status?: number;
  page?: number;
  pageSize?: number;
}) {
  return requestClient.get<PageResult<Ticket>>('/api/core/workflow/tickets/done', {
    params,
  });
}

export function getCreatedTickets(params?: {
  workflow_id?: string;
  keyword?: string;
  page?: number;
  pageSize?: number;
}) {
  return requestClient.get<PageResult<Ticket>>('/api/core/workflow/tickets/created', {
    params,
  });
}

// ========== 审批操作 ==========

export function approveTicket(ticketId: string, data: { comment?: string }) {
  return requestClient.post(`/api/core/workflow/tickets/${ticketId}/approve`, {
    ticket_id: ticketId,
    action: 'approve',
    comment: data.comment || '',
  });
}

export function rejectTicket(ticketId: string, data: { comment?: string }) {
  return requestClient.post(`/api/core/workflow/tickets/${ticketId}/reject`, {
    ticket_id: ticketId,
    action: 'reject',
    comment: data.comment || '',
  });
}

export function transferTicket(ticketId: string, data: { transfer_to: string; comment?: string }) {
  return requestClient.post(`/api/core/workflow/tickets/${ticketId}/transfer`, {
    ticket_id: ticketId,
    action: 'transfer',
    transfer_to: data.transfer_to,
    comment: data.comment || '',
  });
}

export function getTicketApprovalInfo(ticketId: string) {
  return requestClient.get<{
    ticket_id: string;
    current_approvers: ApprovalRecord[];
    approval_history: ApprovalRecord[];
    can_approve: boolean;
    can_transfer: boolean;
  }>(`/api/core/workflow/tickets/${ticketId}/approval-info`);
}

// ========== 统计 ==========

export interface TicketStatistics {
  total_todos: number;
  total_dones: number;
  total_created: number;
  overdue_todos: number;
  today_dones: number;
  by_workflow: Array<{
    workflow_id: string;
    workflow_name: string;
    todo: number;
    done: number;
    created: number;
  }>;
  by_result: Record<string, number>;
}

export function getTicketStatistics() {
  return requestClient.get<TicketStatistics>('/api/core/workflow/tickets/statistics');
}

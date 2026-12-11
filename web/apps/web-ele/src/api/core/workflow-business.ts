import { requestClient } from '#/api/request';

export interface ApprovalRecord {
  id: string;
  ticket_id: string;
  workflow_id: string;
  state_id: string;
  state_name: string;
  approver_type_id: number;
  approver: string;
  approver_name: string;
  status: number;
  comment: string;
  approval_time?: string;
  batch_no: number;
  is_required: boolean;
  transferred_from: string;
  transferred_to: string;
  sys_create_datetime?: string;
}

export interface WorkflowStepNode {
  state_id: string;
  state_name: string;
  type_id: number;
  order_id: number;
  status: string;
  batch_names: string[];
  approval_mode_labels: string[];
  configured_approvers: string[];
  approvers: string[];
  comment?: string;
  approval_time?: string;
}

export interface BusinessTicketInfo {
  ticket_id: string;
  title: string;
  workflow_id: string;
  workflow_name: string;
  state_id: string;
  state_name: string;
  business_type: string;
  business_id: string;
  business_number: string;
  business_status: string;
  current_approvers: ApprovalRecord[];
  approval_history: ApprovalRecord[];
  workflow_nodes: WorkflowStepNode[];
  can_approve: boolean;
  can_transfer: boolean;
}

export interface CreateBusinessTicketInput {
  workflow_id?: string;
  business_type: string;
  business_id: string;
  title?: string;
  data?: Record<string, any>;
}

export function createBusinessTicketApi(data: CreateBusinessTicketInput) {
  return requestClient.post<BusinessTicketInfo>('/api/core/workflow/business-tickets', data);
}

export function getBusinessTicketApi(businessType: string, businessId: string) {
  return requestClient.get<BusinessTicketInfo>(`/api/core/workflow/business-tickets/${businessType}/${businessId}`);
}

export function approveWorkflowTicketApi(ticketId: string, comment = '') {
  return requestClient.post(`/api/core/workflow/tickets/${ticketId}/approve`, {
    ticket_id: ticketId,
    action: 'approve',
    comment,
  });
}

export function rejectWorkflowTicketApi(ticketId: string, comment = '') {
  return requestClient.post(`/api/core/workflow/tickets/${ticketId}/reject`, {
    ticket_id: ticketId,
    action: 'reject',
    comment,
  });
}

export function transferWorkflowTicketApi(ticketId: string, transferTo: string, comment = '') {
  return requestClient.post(`/api/core/workflow/tickets/${ticketId}/transfer`, {
    ticket_id: ticketId,
    action: 'transfer',
    transfer_to: transferTo,
    comment,
  });
}

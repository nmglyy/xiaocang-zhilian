/**
 * 工作流审批（待我审批 / 已审 / 我发起）
 */
import type { Paginated } from '@/api/crm'
import { http } from '@/http'

export interface WorkflowTicket {
  id: string
  sn: string
  title: string
  workflow_id: string
  workflow_name?: string
  state_id: string
  state_name?: string
  participant?: string
  participant_type_id?: number
  business_type?: string
  business_id?: string
  business_number?: string
  business_status?: string
  applicant?: string
  applicant_name?: string
  current_approver_names?: string[]
  latest_action_status?: number | null
  latest_action_label?: string
  latest_action_time?: string | null
  created_at?: string | null
  updated_at?: string | null
  can_approve?: boolean
}

/** 0 待审 1 通过 2 拒绝 3 转交 4 跳过 */
export interface ApprovalRecord {
  id: string
  ticket_id: string
  workflow_id: string
  state_id: string
  state_name: string
  approver_type_id: number
  approver: string
  approver_name: string
  status: number
  comment: string
  approval_time?: string | null
  batch_no: number
  is_required: boolean
  transferred_from?: string
  transferred_to?: string
  sys_create_datetime?: string | null
}

export interface TicketApprovalInfo {
  ticket_id: string
  current_approvers: ApprovalRecord[]
  approval_history: ApprovalRecord[]
  can_approve: boolean
  can_transfer: boolean
}

export interface TicketStatistics {
  total_todos: number
  total_dones: number
  total_created: number
  overdue_todos?: number
  today_dones?: number
}

export const APPROVAL_STATUS_LABEL: Record<number, string> = {
  0: '待审批',
  1: '已通过',
  2: '已拒绝',
  3: '已转交',
  4: '已跳过',
}

export function getTodoTickets(params?: {
  page?: number
  pageSize?: number
  workflow_id?: string
  keyword?: string
}) {
  return http.Get<Paginated<WorkflowTicket>>('/workflow/tickets/todo', params)
}

export function getDoneTickets(params?: {
  page?: number
  pageSize?: number
  workflow_id?: string
  keyword?: string
  status?: number
}) {
  return http.Get<Paginated<WorkflowTicket>>('/workflow/tickets/done', params)
}

export function getCreatedTickets(params?: {
  page?: number
  pageSize?: number
  workflow_id?: string
  keyword?: string
}) {
  return http.Get<Paginated<WorkflowTicket>>('/workflow/tickets/created', params)
}

export function getWorkflowTicketDetail(id: string) {
  return http.Get<WorkflowTicket>(`/workflow/tickets/${id}`)
}

export function getTicketApprovalInfo(id: string) {
  return http.Get<TicketApprovalInfo>(`/workflow/tickets/${id}/approval-info`)
}

export function getTicketStatistics() {
  return http.Get<TicketStatistics>('/workflow/tickets/statistics')
}

export function approveTicket(ticketId: string, comment = '') {
  return http.Post(`/workflow/tickets/${ticketId}/approve`, {
    ticket_id: ticketId,
    action: 'approve',
    comment,
  })
}

export function rejectTicket(ticketId: string, comment = '') {
  return http.Post(`/workflow/tickets/${ticketId}/reject`, {
    ticket_id: ticketId,
    action: 'reject',
    comment,
  })
}

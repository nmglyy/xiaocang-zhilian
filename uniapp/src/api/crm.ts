/**
 * CRM API — 对接 Django /api/core/crm/*
 */
import { http } from '@/http'

export interface Paginated<T> {
  items: T[]
  total: number
}

export interface CrmWorkbenchItem {
  id: string
  activity_type: string
  title: string
  related_type?: string
  related_id?: string | null
  due_at?: string | null
  owner_name?: string | null
  client_name?: string | null
  arrears_amount?: number | string | null
  channel?: string | null
  status?: string
  checkin_at?: string | null
}

export interface CrmWorkbenchToday {
  date: string
  summary: {
    follow: number
    visit: number
    task: number
    collection: number
    overdue: number
    ar_alert: number
  }
  follow: CrmWorkbenchItem[]
  visit: CrmWorkbenchItem[]
  task: CrmWorkbenchItem[]
  collection: CrmWorkbenchItem[]
  overdue: CrmWorkbenchItem[]
}

export interface CrmLead {
  id: string
  name: string
  company?: string | null
  phone?: string | null
  email?: string | null
  source: string
  status: string
  intent_category?: string | null
  budget?: number | string | null
  owner_id?: string | null
  owner_name?: string | null
  client_id?: string | null
  discard_reason?: string | null
  remark?: string | null
  last_follow_at?: string | null
  next_follow_at?: string | null
  sys_create_datetime?: string
}

export interface CrmLeadListParams {
  page?: number
  pageSize?: number
  status?: string
  source?: string
  keyword?: string
  phone?: string
}

export interface CrmLeadCreateInput {
  name: string
  company?: string
  phone?: string
  email?: string
  source?: string
  intent_category?: string
  budget?: number
  remark?: string
  next_follow_at?: string
}

export interface CrmActivityCreateInput {
  activity_type: 'follow' | 'visit' | 'task' | string
  related_type: 'lead' | 'client' | 'opportunity'
  related_id: string
  title: string
  content?: string
  status?: string
  due_at?: string
  next_follow_at?: string
  channel?: string
}

export interface CrmLeadConvertInput {
  create_opportunity?: boolean
  opportunity_name?: string
  amount?: number
  stage_id?: string
  client_id?: string
  create_contact?: boolean
  contact_role?: string
  contact_as_primary?: boolean
}

export interface CrmLeadConvertResult {
  lead_id: string
  client_id: string
  profile_id: string
  opportunity_id?: string | null
  contact_id?: string | null
}

export interface CrmActivity {
  id: string
  activity_type: string
  related_type?: string
  related_id?: string
  title: string
  content?: string | null
  status?: string
  due_at?: string | null
  next_follow_at?: string | null
  done_at?: string | null
  channel?: string | null
  owner_name?: string | null
  checkin_at?: string | null
  checkin_lat?: number | string | null
  checkin_lng?: number | string | null
  checkin_address?: string | null
  sys_create_datetime?: string
}

export interface CrmVisitCheckinInput {
  lat?: number
  lng?: number
  address?: string
}

/** 活动列表（按关联对象） */
export function getCrmActivityList(params?: {
  page?: number
  pageSize?: number
  related_type?: string
  related_id?: string
  activity_type?: string
}) {
  return http.Get<Paginated<CrmActivity>>('/crm/activity', params)
}

/** 拜访签到 */
export function checkinCrmActivity(id: string, data?: CrmVisitCheckinInput) {
  return http.Post<CrmActivity>(`/crm/activity/${id}/checkin`, data || {})
}

/** 今日待办工作台 */
export function getCrmWorkbenchToday(day?: string) {
  return http.Get<CrmWorkbenchToday>('/crm/workbench/today', day ? { day } : undefined)
}

/** 完成活动/任务 */
export function doneCrmActivity(id: string, content?: string) {
  return http.Post(`/crm/activity/${id}/done`, { content: content || null })
}

/** 创建跟进/拜访/任务 */
export function createCrmActivity(data: CrmActivityCreateInput) {
  return http.Post('/crm/activity', data)
}

/** 线索列表 */
export function getCrmLeadList(params?: CrmLeadListParams) {
  return http.Get<Paginated<CrmLead>>('/crm/lead', params)
}

/** 线索详情 */
export function getCrmLeadDetail(id: string) {
  return http.Get<CrmLead>(`/crm/lead/${id}`)
}

/** 新建线索 */
export function createCrmLead(data: CrmLeadCreateInput) {
  return http.Post<CrmLead>('/crm/lead', data)
}

/** 线索转化（返回 response_success.data） */
export function convertCrmLead(id: string, data: CrmLeadConvertInput) {
  return http.Post<CrmLeadConvertResult>(`/crm/lead/${id}/convert`, data)
}

/** 废弃线索 */
export function discardCrmLead(id: string, discardReason: string) {
  return http.Post<CrmLead>(`/crm/lead/${id}/discard`, {
    discard_reason: discardReason,
  })
}

// ---------- Account / 360 ----------

export interface CrmAccount {
  id: string
  client_id?: string | null
  client_name?: string | null
  client_phone?: string | null
  owner_id?: string | null
  owner_name?: string | null
  source: string
  stage: string
  pool_status: string
  tags?: string[]
  last_follow_at?: string | null
  next_follow_at?: string | null
  remark?: string | null
  sys_create_datetime?: string
}

export interface CrmAccountListParams {
  page?: number
  pageSize?: number
  stage?: string
  pool_status?: string
  keyword?: string
  source?: string
}

export interface CrmCustomer360 {
  client: {
    id: string
    number?: string
    name?: string
    phone?: string | null
    email?: string | null
    contact?: string | null
    address?: string | null
    arrears_amount?: number | string
    credit_limit?: number | string
  }
  finance?: {
    arrears_amount?: number | string
    credit_limit?: number | string
    over_credit?: boolean
    credit_usage_pct?: number | null
    aging_bucket_label?: string | null
    aging_days?: number | null
  }
  contacts?: Array<{
    id: string
    name: string
    phone?: string | null
    title?: string | null
    role?: string
    is_primary?: boolean
  }>
  profile?: {
    id?: string | null
    owner_name?: string | null
    source?: string | null
    stage?: string | null
    pool_status?: string | null
    tags?: string[]
    last_follow_at?: string | null
    next_follow_at?: string | null
    remark?: string | null
  } | null
  journey_phases?: Array<{ key: string; name: string }>
  phase_summary?: Record<string, number>
  timeline?: Array<{
    type: string
    id: string
    title: string
    subtitle?: string | null
    phase?: string | null
    amount?: number | string
    status?: string
    ref_no?: string | null
    occurred_at?: string | null
  }>
}

export function getCrmAccountList(params?: CrmAccountListParams) {
  return http.Get<Paginated<CrmAccount>>('/crm/account', params)
}

export function getCrmAccountDetail(id: string) {
  return http.Get<CrmAccount>(`/crm/account/${id}`)
}

export function getCrmCustomer360(clientId: string) {
  return http.Get<CrmCustomer360>(`/crm/customer/${clientId}/360`)
}

/** 公海领取 */
export function claimCrmPoolAccount(profileId: string) {
  return http.Post<CrmAccount>(`/crm/pool/${profileId}/claim`, {})
}

// ---------- Opportunity ----------

export interface CrmStage {
  id: string
  code: string
  name: string
  win_rate: number | string
  is_won: boolean
  is_lost: boolean
  is_active: boolean
  sort?: number
}

export interface CrmOpportunity {
  id: string
  name: string
  client_id?: string | null
  client_name?: string | null
  stage_id?: string | null
  stage_name?: string | null
  owner_id?: string | null
  owner_name?: string | null
  lead_id?: string | null
  amount: number | string
  win_rate: number | string
  expected_close_date?: string | null
  status: string
  lost_reason?: string | null
  remark?: string | null
  last_follow_at?: string | null
  next_follow_at?: string | null
  sys_create_datetime?: string
}

export interface CrmOpportunityListParams {
  page?: number
  pageSize?: number
  status?: string
  stage_id?: string
  keyword?: string
  client_id?: string
}

export function getCrmStageList() {
  return http.Get<CrmStage[]>('/crm/stage')
}

export function getCrmOpportunityList(params?: CrmOpportunityListParams) {
  return http.Get<Paginated<CrmOpportunity>>('/crm/opportunity', params)
}

export function getCrmOpportunityDetail(id: string) {
  return http.Get<CrmOpportunity>(`/crm/opportunity/${id}`)
}

export function moveCrmOpportunity(id: string, stageId: string) {
  return http.Post<CrmOpportunity>(`/crm/opportunity/${id}/move`, { stage_id: stageId })
}

export function winCrmOpportunity(id: string) {
  return http.Post<CrmOpportunity>(`/crm/opportunity/${id}/win`, {})
}

export function loseCrmOpportunity(id: string, data: { lost_reason?: string; lost_reason_code?: string }) {
  return http.Post<CrmOpportunity>(`/crm/opportunity/${id}/lose`, data)
}

export function getCrmLostReasons() {
  return http.Get<Array<{ id: string; code: string; name: string }>>('/crm/lost-reason')
}

/** 分配线索（owner_id 为 query） */
export function assignCrmLead(id: string, ownerId: string) {
  return http.Post<CrmLead>(`/crm/lead/${id}/assign`, {}, { owner_id: ownerId })
}

/** 用户下拉（分配用） */
export function getUserOptions() {
  return http.Get<Array<{ id: string; name: string; username: string }>>('/user/options')
}

// ---------- Ticket ----------

export interface CrmTicket {
  id: string
  ticket_no: string
  ticket_type: string
  priority: string
  status: string
  channel: string
  client_id?: string | null
  client_name?: string | null
  contact_name?: string | null
  contact_phone?: string | null
  subject: string
  description?: string | null
  goods_name?: string | null
  assignee_id?: string | null
  assignee_name?: string | null
  appointment_at?: string | null
  address?: string | null
  accepted_at?: string | null
  checkin_at?: string | null
  checkout_at?: string | null
  checkin_address?: string | null
  service_note?: string | null
  fault_phenomenon?: string | null
  treatment_measures?: string | null
  parts_replaced?: string | null
  exception_code?: string | null
  exception_note?: string | null
  remark?: string | null
  sla_breached?: boolean
  sys_create_datetime?: string
}

export interface CrmTicketListParams {
  page?: number
  pageSize?: number
  status?: string
  ticket_type?: string
  keyword?: string
  assignee_id?: string
}

export function getCrmTicketList(params?: CrmTicketListParams) {
  return http.Get<Paginated<CrmTicket>>('/crm/ticket', params)
}

export function getCrmEngineerPool(todayOnly = false) {
  return http.Get<CrmTicket[]>('/crm/ticket/engineer/pool', { today_only: todayOnly })
}

export function getCrmTicketDetail(id: string) {
  return http.Get<CrmTicket>(`/crm/ticket/${id}`)
}

export function acceptCrmTicket(id: string) {
  return http.Post<CrmTicket>(`/crm/ticket/${id}/accept`, {})
}

export function checkinCrmTicket(id: string, data?: { lat?: number; lng?: number; address?: string }) {
  return http.Post<CrmTicket>(`/crm/ticket/${id}/checkin`, data || {})
}

export function saveCrmTicketServiceNote(
  id: string,
  data: {
    service_note?: string
    fault_phenomenon?: string
    treatment_measures?: string
    parts_replaced?: string
  },
) {
  return http.Post<CrmTicket>(`/crm/ticket/${id}/service-note`, data)
}

export function completeCrmTicketVisit(
  id: string,
  data: {
    service_note?: string
    fault_phenomenon?: string
    treatment_measures?: string
    parts_replaced?: string
    close_directly?: boolean
  },
) {
  return http.Post<CrmTicket>(`/crm/ticket/${id}/complete-visit`, data)
}

export function reportCrmTicketException(
  id: string,
  data: {
    exception_code: string
    exception_note?: string
    reschedule_at?: string
  },
) {
  return http.Post<CrmTicket>(`/crm/ticket/${id}/visit-exception`, data)
}

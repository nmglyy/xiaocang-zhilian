import { requestClient } from '#/api/request';

const BASE_URL = '/api/core';

/** 兼容 response_success 包装：{ code, msg, data } 或直接业务数据 */
function unwrapData<T>(res: T | { code?: number | string; data?: T } | null | undefined): T {
  if (res && typeof res === 'object' && 'code' in res && 'data' in res) {
    return (res as { data?: T }).data as T;
  }
  return res as T;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page?: number;
  pageSize?: number;
}

// ---------- Account ----------
export interface CrmAccount {
  id: string;
  client_id?: string | null;
  client_name?: string | null;
  client_phone?: string | null;
  owner_id?: string | null;
  owner_name?: string | null;
  source: string;
  stage: string;
  pool_status: string;
  tags?: string[];
  /** 标签来源：rule / channel / manual / wecom */
  tag_meta?: Record<string, { origin?: string; updated_at?: string }>;
  wecom_tags_synced_at?: string | null;
  collaborator_ids?: string[];
  collaborator_names?: string[];
  notify_preference?: string | null;
  wecom_external_userid?: string | null;
  wecom_friend_status?: string | null;
  wecom_lost_at?: string | null;
  wecom_contact_way_code?: string | null;
  wecom_follow_userids?: string[];
  last_follow_at?: string | null;
  next_follow_at?: string | null;
  remark?: string | null;
  pool_entered_at?: string | null;
  pool_protected_until?: string | null;
  last_claimed_at?: string | null;
  sys_create_datetime?: string;
}

export interface CrmAccountCreateInput {
  client_id: string;
  owner_id?: string;
  source?: string;
  stage?: string;
  pool_status?: string;
  tags?: string[];
  wecom_external_userid?: string;
  next_follow_at?: string;
  remark?: string;
}

export interface CrmAccountListParams {
  page?: number;
  pageSize?: number;
  stage?: string;
  pool_status?: string;
  owner_id?: string;
  source?: string;
  wecom_friend_status?: string;
  keyword?: string;
}

// ---------- Contact ----------
export interface CrmContact {
  id: string;
  client_id?: string | null;
  client_name?: string | null;
  name: string;
  phone?: string | null;
  email?: string | null;
  title?: string | null;
  role: string;
  is_primary: boolean;
  wecom_external_userid?: string | null;
  remark?: string | null;
  sys_create_datetime?: string;
}

export interface CrmContactCreateInput {
  client_id: string;
  name: string;
  phone?: string;
  email?: string;
  title?: string;
  role?: string;
  is_primary?: boolean;
  wecom_external_userid?: string;
  remark?: string;
}

// ---------- Lead ----------
export interface CrmLead {
  id: string;
  name: string;
  company?: string | null;
  phone?: string | null;
  email?: string | null;
  source: string;
  status: string;
  intent_category?: string | null;
  budget?: number | string | null;
  owner_id?: string | null;
  owner_name?: string | null;
  client_id?: string | null;
  discard_reason?: string | null;
  remark?: string | null;
  last_follow_at?: string | null;
  next_follow_at?: string | null;
  sys_create_datetime?: string;
}

export interface CrmLeadCreateInput {
  name: string;
  company?: string;
  phone?: string;
  email?: string;
  source?: string;
  intent_category?: string;
  budget?: number;
  owner_id?: string;
  remark?: string;
  next_follow_at?: string;
}

export interface CrmLeadListParams {
  page?: number;
  pageSize?: number;
  status?: string;
  source?: string;
  owner_id?: string;
  phone?: string;
  keyword?: string;
}

export interface CrmLeadConvertInput {
  create_opportunity?: boolean;
  opportunity_name?: string;
  amount?: number;
  stage_id?: string;
  client_id?: string;
  create_contact?: boolean;
  contact_role?: string;
  contact_as_primary?: boolean;
}

export interface CrmLeadConvertResult {
  lead_id: string;
  client_id: string;
  profile_id: string;
  opportunity_id?: string | null;
  contact_id?: string | null;
}

// ---------- Stage / Opportunity ----------
export interface CrmStage {
  id: string;
  code: string;
  name: string;
  win_rate: number | string;
  is_won: boolean;
  is_lost: boolean;
  is_active: boolean;
  require_amount?: boolean;
  require_next_follow?: boolean;
  min_amount?: number | string | null;
  sort?: number;
}

export interface CrmStageCreateInput {
  code: string;
  name: string;
  win_rate?: number;
  is_won?: boolean;
  is_lost?: boolean;
  is_active?: boolean;
  require_amount?: boolean;
  require_next_follow?: boolean;
  min_amount?: number | null;
  sort?: number;
}

export interface CrmOpportunity {
  id: string;
  name: string;
  client_id?: string | null;
  client_name?: string | null;
  stage_id?: string | null;
  stage_name?: string | null;
  owner_id?: string | null;
  owner_name?: string | null;
  lead_id?: string | null;
  sales_order_id?: string | null;
  amount: number | string;
  win_rate: number | string;
  expected_close_date?: string | null;
  status: string;
  lost_reason?: string | null;
  remark?: string | null;
  last_follow_at?: string | null;
  next_follow_at?: string | null;
  sys_create_datetime?: string;
}

export interface CrmOpportunityCreateInput {
  name: string;
  client_id: string;
  stage_id?: string;
  lead_id?: string;
  owner_id?: string;
  amount?: number;
  win_rate?: number;
  expected_close_date?: string;
  remark?: string;
  next_follow_at?: string;
}

export interface CrmOpportunityListParams {
  page?: number;
  pageSize?: number;
  status?: string;
  stage_id?: string;
  owner_id?: string;
  client_id?: string;
  keyword?: string;
}

export interface CrmBoardItem {
  id: string;
  name: string;
  amount: number | string;
  win_rate: number | string;
  client_name?: string | null;
  owner_name?: string | null;
  expected_close_date?: string | null;
}

export interface CrmBoardStage {
  id: string;
  code: string;
  name: string;
  win_rate: number | string;
  is_won: boolean;
  is_lost: boolean;
  items: CrmBoardItem[];
}

export interface CrmOpportunityBoard {
  stages: CrmBoardStage[];
}

// ---------- Activity ----------
export interface CrmActivity {
  id: string;
  activity_type: string;
  related_type: string;
  related_id: string;
  title: string;
  content?: string | null;
  owner_id?: string | null;
  owner_name?: string | null;
  status: string;
  due_at?: string | null;
  done_at?: string | null;
  next_follow_at?: string | null;
  channel?: string | null;
  checkin_at?: string | null;
  checkin_address?: string | null;
  sys_create_datetime?: string;
}

export interface CrmActivityCreateInput {
  activity_type?: string;
  related_type: string;
  related_id: string;
  title: string;
  content?: string;
  owner_id?: string;
  status?: string;
  due_at?: string;
  next_follow_at?: string;
  channel?: string;
  promise_type?: string;
  promise_due_at?: string;
  promise_note?: string;
}

export interface CrmActivityListParams {
  page?: number;
  pageSize?: number;
  activity_type?: string;
  related_type?: string;
  related_id?: string;
  status?: string;
  owner_id?: string;
}

// ---------- Customer 360 ----------
export interface CrmCustomer360 {
  client: {
    id: string;
    number?: string;
    name?: string;
    phone?: string | null;
    email?: string | null;
    contact?: string | null;
    level?: string;
    address?: string | null;
    arrears_amount?: number | string;
    credit_limit?: number | string;
  };
  finance?: {
    arrears_amount?: number | string;
    credit_limit?: number | string;
    over_credit?: boolean;
    credit_usage_pct?: number | null;
    aging_bucket?: string | null;
    aging_bucket_label?: string | null;
    aging_days?: number | null;
  };
  contacts?: Array<{
    id: string;
    name: string;
    phone?: string | null;
    email?: string | null;
    title?: string | null;
    role?: string;
    is_primary?: boolean;
    remark?: string | null;
  }>;
  profile?: {
    id?: string | null;
    owner_id?: string | null;
    owner_name?: string | null;
    source?: string | null;
    stage?: string | null;
    pool_status?: string | null;
    tags?: string[];
    collaborator_ids?: string[];
    collaborator_names?: string[];
    wecom_external_userid?: string | null;
    last_follow_at?: string | null;
    next_follow_at?: string | null;
    remark?: string | null;
  } | null;
  pos_customer?: {
    id: string;
    total_consumption?: number | string;
    total_orders?: number;
    total_points?: number;
    balance?: number | string | null;
  } | null;
  opportunities?: Array<{
    id: string;
    name: string;
    amount?: number | string;
    status?: string;
    stage_name?: string | null;
    owner_name?: string | null;
  }>;
  leads?: Array<{
    id: string;
    name: string;
    status?: string;
    source?: string | null;
    company?: string | null;
    owner_name?: string | null;
  }>;
  quotes?: Array<{
    id: string;
    quote_no: string;
    name: string;
    status?: string;
    amount?: number | string;
    opportunity_id?: string | null;
  }>;
  sales_orders?: Array<{
    id: string;
    number: string;
    order_date?: string | null;
    total_amount?: number | string;
    status?: string;
  }>;
  sales_outs?: Array<{
    id: string;
    number: string;
    out_date?: string | null;
    total_amount?: number | string;
    status?: string;
  }>;
  receipts?: Array<{
    id: string;
    number: string;
    receipt_date?: string | null;
    total_amount?: number | string;
    status?: string;
  }>;
  pos_orders?: Array<{
    id: string;
    number: string;
    order_date?: string | null;
    total_amount?: number | string;
    order_status?: string;
  }>;
  journey_phases?: Array<{ key: string; name: string }>;
  phase_summary?: Record<string, number>;
  timeline?: Array<{
    type: string;
    id: string;
    title: string;
    subtitle?: string | null;
    phase?: string | null;
    amount?: number | string;
    status?: string;
    stage?: string;
    ref_no?: string | null;
    occurred_at?: string | null;
  }>;
}

export interface CrmWorkbenchItem {
  id: string;
  activity_type: string;
  title: string;
  related_type?: string;
  related_id?: string | null;
  due_at?: string | null;
  owner_name?: string | null;
  client_name?: string | null;
  arrears_amount?: number | string | null;
  channel?: string | null;
  status?: string;
  checkin_at?: string | null;
}

export interface CrmWorkbenchToday {
  date: string;
  summary: {
    follow: number;
    visit: number;
    task: number;
    collection: number;
    overdue: number;
    ar_alert: number;
  };
  follow: CrmWorkbenchItem[];
  visit: CrmWorkbenchItem[];
  task: CrmWorkbenchItem[];
  collection: CrmWorkbenchItem[];
  overdue: CrmWorkbenchItem[];
}

// ============ Account API ============

export async function getCrmAccountListApi(params?: CrmAccountListParams) {
  return requestClient.get<PaginatedResponse<CrmAccount>>(`${BASE_URL}/crm/account`, {
    params,
  });
}

export async function getCrmAccountDetailApi(id: string) {
  return requestClient.get<CrmAccount>(`${BASE_URL}/crm/account/${id}`);
}

export async function createCrmAccountApi(data: CrmAccountCreateInput) {
  return requestClient.post<CrmAccount>(`${BASE_URL}/crm/account`, data);
}

export async function updateCrmAccountApi(id: string, data: CrmAccountCreateInput) {
  return requestClient.put<CrmAccount>(`${BASE_URL}/crm/account/${id}`, data);
}

export async function setCrmAccountCollaboratorsApi(id: string, collaborator_ids: string[]) {
  return requestClient.put<CrmAccount>(`${BASE_URL}/crm/account/${id}/collaborators`, {
    collaborator_ids,
  });
}

export async function getCrmContactsByClientApi(clientId: string) {
  return requestClient.get<CrmContact[]>(`${BASE_URL}/crm/contact/by-client/${clientId}`);
}

export async function createCrmContactApi(data: CrmContactCreateInput) {
  return requestClient.post<CrmContact>(`${BASE_URL}/crm/contact`, data);
}

export async function updateCrmContactApi(id: string, data: CrmContactCreateInput) {
  return requestClient.put<CrmContact>(`${BASE_URL}/crm/contact/${id}`, data);
}

export async function setCrmContactPrimaryApi(id: string) {
  return requestClient.post<CrmContact>(`${BASE_URL}/crm/contact/${id}/primary`);
}

export async function deleteCrmContactApi(id: string) {
  return requestClient.delete<CrmContact>(`${BASE_URL}/crm/contact/${id}`);
}

export interface CrmDedupeMember {
  client_id?: string;
  lead_id?: string;
  number?: string;
  name: string;
  phone?: string | null;
  company?: string | null;
  status?: string;
  profile_id?: string | null;
  owner_name?: string | null;
}

export interface CrmDedupeGroup {
  reason: string;
  key: string;
  members: CrmDedupeMember[];
}

export async function getCrmDedupeCandidatesApi(kind: 'account' | 'lead' = 'account') {
  const res = await requestClient.get<
    | { accounts?: CrmDedupeGroup[]; leads?: CrmDedupeGroup[] }
    | { data?: { accounts?: CrmDedupeGroup[]; leads?: CrmDedupeGroup[] } }
  >(`${BASE_URL}/crm/dedupe/candidates`, { params: { kind } });
  return unwrapData(res);
}

export async function mergeCrmAccountsApi(masterClientId: string, slaveClientIds: string[]) {
  const res = await requestClient.post(`${BASE_URL}/crm/account/merge`, {
    master_client_id: masterClientId,
    slave_client_ids: slaveClientIds,
    fill_empty: true,
  });
  return unwrapData(res);
}

export async function mergeCrmLeadsApi(masterLeadId: string, slaveLeadIds: string[]) {
  const res = await requestClient.post(`${BASE_URL}/crm/lead/merge`, {
    master_lead_id: masterLeadId,
    slave_lead_ids: slaveLeadIds,
  });
  return unwrapData(res);
}

export async function getCrmCustomer360Api(clientId: string) {
  const res = await requestClient.get<CrmCustomer360 | { data?: CrmCustomer360 }>(
    `${BASE_URL}/crm/customer/${clientId}/360`,
  );
  return unwrapData(res);
}

// ============ Lead API ============

export async function getCrmLeadListApi(params?: CrmLeadListParams) {
  return requestClient.get<PaginatedResponse<CrmLead>>(`${BASE_URL}/crm/lead`, { params });
}

export async function getCrmLeadDetailApi(id: string) {
  return requestClient.get<CrmLead>(`${BASE_URL}/crm/lead/${id}`);
}

export async function createCrmLeadApi(data: CrmLeadCreateInput) {
  return requestClient.post<CrmLead>(`${BASE_URL}/crm/lead`, data);
}

export async function updateCrmLeadApi(id: string, data: CrmLeadCreateInput) {
  return requestClient.put<CrmLead>(`${BASE_URL}/crm/lead/${id}`, data);
}

export async function deleteCrmLeadApi(id: string) {
  return requestClient.delete<CrmLead>(`${BASE_URL}/crm/lead/${id}`);
}

export async function assignCrmLeadApi(id: string, ownerId: string) {
  return requestClient.post<CrmLead>(
    `${BASE_URL}/crm/lead/${id}/assign`,
    {},
    { params: { owner_id: ownerId } },
  );
}

export async function convertCrmLeadApi(id: string, data: CrmLeadConvertInput) {
  const res = await requestClient.post<CrmLeadConvertResult | { data?: CrmLeadConvertResult }>(
    `${BASE_URL}/crm/lead/${id}/convert`,
    data,
  );
  return unwrapData(res);
}

export async function discardCrmLeadApi(id: string, discardReason: string) {
  return requestClient.post<CrmLead>(`${BASE_URL}/crm/lead/${id}/discard`, {
    discard_reason: discardReason,
  });
}

// ============ Stage / Opportunity API ============

export async function getCrmStageListApi() {
  return requestClient.get<CrmStage[]>(`${BASE_URL}/crm/stage`);
}

export async function createCrmStageApi(data: CrmStageCreateInput) {
  return requestClient.post<CrmStage>(`${BASE_URL}/crm/stage`, data);
}

export async function updateCrmStageApi(id: string, data: CrmStageCreateInput) {
  return requestClient.put<CrmStage>(`${BASE_URL}/crm/stage/${id}`, data);
}

export async function getCrmOpportunityListApi(params?: CrmOpportunityListParams) {
  return requestClient.get<PaginatedResponse<CrmOpportunity>>(`${BASE_URL}/crm/opportunity`, {
    params,
  });
}

export async function getCrmOpportunityBoardApi() {
  const res = await requestClient.get<CrmOpportunityBoard | { data?: CrmOpportunityBoard }>(
    `${BASE_URL}/crm/opportunity/board`,
  );
  return unwrapData(res);
}

export async function createCrmOpportunityApi(data: CrmOpportunityCreateInput) {
  return requestClient.post<CrmOpportunity>(`${BASE_URL}/crm/opportunity`, data);
}

export async function getCrmOpportunityDetailApi(id: string) {
  return requestClient.get<CrmOpportunity>(`${BASE_URL}/crm/opportunity/${id}`);
}

export async function updateCrmOpportunityApi(id: string, data: CrmOpportunityCreateInput) {
  return requestClient.put<CrmOpportunity>(`${BASE_URL}/crm/opportunity/${id}`, data);
}

export async function deleteCrmOpportunityApi(id: string) {
  return requestClient.delete<CrmOpportunity>(`${BASE_URL}/crm/opportunity/${id}`);
}

export async function moveCrmOpportunityApi(id: string, stageId: string) {
  return requestClient.post<CrmOpportunity>(`${BASE_URL}/crm/opportunity/${id}/move`, {
    stage_id: stageId,
  });
}

export async function winCrmOpportunityApi(
  id: string,
  data?: {
    sales_order_id?: string;
    create_draft_order?: boolean;
    warehouse_id?: string;
    quote_id?: string;
  },
) {
  return requestClient.post<CrmOpportunity>(`${BASE_URL}/crm/opportunity/${id}/win`, data || {});
}

export async function loseCrmOpportunityApi(
  id: string,
  data: { lost_reason?: string; lost_reason_code?: string },
) {
  return requestClient.post<CrmOpportunity>(`${BASE_URL}/crm/opportunity/${id}/lose`, data);
}

export async function getCrmLostReasonListApi() {
  const res = await requestClient.get<
    | Array<{ id: string; code: string; name: string }>
    | { data?: Array<{ id: string; code: string; name: string }> }
  >(`${BASE_URL}/crm/lost-reason`);
  return unwrapData(res) || [];
}

// ---------- Quote ----------
export interface CrmQuoteLine {
  id?: string;
  goods_id?: string | null;
  goods_name?: string;
  unit_id?: string | null;
  unit_name?: string | null;
  quantity: number | string;
  price: number | string;
  discount_rate?: number | string;
  tax_rate?: number | string;
  discount_amount?: number | string;
  tax_amount?: number | string;
  total_amount?: number | string;
  line_no?: number;
  remark?: string | null;
}

export interface CrmQuote {
  id: string;
  quote_no: string;
  name: string;
  client_id?: string | null;
  client_name?: string | null;
  opportunity_id?: string | null;
  opportunity_name?: string | null;
  owner_id?: string | null;
  owner_name?: string | null;
  status: string;
  valid_until?: string | null;
  amount?: number | string;
  contact_name?: string | null;
  contact_phone?: string | null;
  remark?: string | null;
  sales_order_id?: string | null;
  sales_order_number?: string | null;
  lines?: CrmQuoteLine[];
  sys_create_datetime?: string;
}

export interface CrmQuoteLineInput {
  goods_id: string;
  unit_id?: string;
  goods_name?: string;
  quantity: number;
  price?: number;
  discount_rate?: number;
  tax_rate?: number;
  remark?: string;
}

export interface CrmQuoteCreateInput {
  name: string;
  client_id: string;
  opportunity_id?: string;
  owner_id?: string;
  valid_until?: string;
  contact_name?: string;
  contact_phone?: string;
  remark?: string;
  lines: CrmQuoteLineInput[];
}

export interface CrmQuoteListParams {
  page?: number;
  pageSize?: number;
  status?: string;
  client_id?: string;
  opportunity_id?: string;
  keyword?: string;
}

export async function getCrmQuoteListApi(params?: CrmQuoteListParams) {
  return requestClient.get<PaginatedResponse<CrmQuote>>(`${BASE_URL}/crm/quote`, { params });
}

export async function getCrmQuoteDetailApi(id: string) {
  return requestClient.get<CrmQuote>(`${BASE_URL}/crm/quote/${id}`);
}

export async function createCrmQuoteApi(data: CrmQuoteCreateInput) {
  return requestClient.post<CrmQuote>(`${BASE_URL}/crm/quote`, data);
}

export async function updateCrmQuoteApi(id: string, data: CrmQuoteCreateInput) {
  return requestClient.put<CrmQuote>(`${BASE_URL}/crm/quote/${id}`, data);
}

export async function sendCrmQuoteApi(id: string) {
  return requestClient.post<CrmQuote>(`${BASE_URL}/crm/quote/${id}/send`);
}

export async function acceptCrmQuoteApi(id: string) {
  return requestClient.post<CrmQuote>(`${BASE_URL}/crm/quote/${id}/accept`);
}

export async function rejectCrmQuoteApi(id: string, reason?: string) {
  return requestClient.post<CrmQuote>(`${BASE_URL}/crm/quote/${id}/reject`, { reason });
}

export async function cancelCrmQuoteApi(id: string) {
  return requestClient.post<CrmQuote>(`${BASE_URL}/crm/quote/${id}/cancel`);
}

export async function convertCrmQuoteApi(id: string, warehouseId: string) {
  const res = await requestClient.post<
    | { sales_order_id: string; sales_order_number: string; quote_id: string }
    | { data?: { sales_order_id: string; sales_order_number: string; quote_id: string } }
  >(`${BASE_URL}/crm/quote/${id}/convert`, { warehouse_id: warehouseId });
  return unwrapData(res);
}

// ============ Activity API ============

export async function getCrmActivityListApi(params?: CrmActivityListParams) {
  return requestClient.get<PaginatedResponse<CrmActivity>>(`${BASE_URL}/crm/activity`, {
    params,
  });
}

export async function getCrmOverdueActivityListApi(params?: { page?: number; pageSize?: number }) {
  return requestClient.get<PaginatedResponse<CrmActivity>>(`${BASE_URL}/crm/activity/overdue`, {
    params,
  });
}

export async function createCrmActivityApi(data: CrmActivityCreateInput) {
  return requestClient.post<CrmActivity>(`${BASE_URL}/crm/activity`, data);
}

export async function doneCrmActivityApi(id: string, content?: string) {
  return requestClient.post<CrmActivity>(`${BASE_URL}/crm/activity/${id}/done`, {
    content,
  });
}

export async function deleteCrmActivityApi(id: string) {
  return requestClient.delete<CrmActivity>(`${BASE_URL}/crm/activity/${id}`);
}

export async function checkinCrmActivityApi(
  id: string,
  data?: { lat?: number; lng?: number; address?: string },
) {
  return requestClient.post<CrmActivity>(`${BASE_URL}/crm/activity/${id}/checkin`, data || {});
}

export async function importCrmLeadsApi(rows: Record<string, unknown>[]) {
  const res = await requestClient.post<
    | { created: number; skipped: number; errors?: unknown[] }
    | { data?: { created: number; skipped: number; errors?: unknown[] } }
  >(`${BASE_URL}/crm/lead/import`, { rows });
  return unwrapData(res);
}

export async function getCrmWorkbenchTodayApi(day?: string) {
  const res = await requestClient.get<CrmWorkbenchToday | { data?: CrmWorkbenchToday }>(
    `${BASE_URL}/crm/workbench/today`,
    { params: day ? { day } : undefined },
  );
  return unwrapData(res);
}

export async function getCrmCalendarApi(params?: {
  day?: string;
  date_from?: string;
  date_to?: string;
}) {
  const res = await requestClient.get(`${BASE_URL}/crm/calendar`, { params });
  return unwrapData(res);
}

// ============ Collection API (Phase B) ============

export interface CrmCollectionBoardItem {
  client_id: string;
  client_name?: string;
  client_number?: string;
  profile_id?: string;
  owner_id?: string | null;
  owner_name?: string | null;
  arrears_amount: number | string;
  aging_bucket?: string;
  aging_bucket_label?: string;
  aging_days?: number;
  open_collection_tasks?: number;
  last_follow_at?: string | null;
  next_promise_at?: string | null;
  credit_limit?: number | string;
  over_credit?: boolean;
}

export interface CrmCollectionBoard {
  items: CrmCollectionBoardItem[];
  total: number;
  page: number;
  pageSize: number;
}

export async function getCrmCollectionBoardApi(params?: {
  page?: number;
  pageSize?: number;
  aging_bucket?: string;
  owner_id?: string;
  min_arrears?: number;
  only_open_task?: boolean;
  keyword?: string;
}) {
  const res = await requestClient.get<CrmCollectionBoard | { data?: CrmCollectionBoard }>(
    `${BASE_URL}/crm/collection/board`,
    { params },
  );
  return unwrapData(res);
}

export async function scanCrmCollectionApi(data: {
  dry_run?: boolean;
  min_aging_days?: number;
  min_arrears?: number;
  limit?: number;
}) {
  const res = await requestClient.post(`${BASE_URL}/crm/collection/scan`, data);
  return unwrapData(res);
}

export async function createCrmCollectionTaskApi(data: {
  client_id: string;
  due_days?: number;
  title?: string;
}) {
  return requestClient.post<CrmActivity>(`${BASE_URL}/crm/collection/create`, data);
}

export async function resolveCrmCollectionApi(
  id: string,
  data?: { note?: string; receipt_no?: string },
) {
  return requestClient.post<CrmActivity>(`${BASE_URL}/crm/collection/${id}/resolve`, data || {});
}

export async function getCrmCreditAlertApi(clientId: string) {
  const res = await requestClient.get(`${BASE_URL}/crm/collection/credit-alert`, {
    params: { client_id: clientId },
  });
  return unwrapData(res) as {
    over_credit?: boolean;
    message?: string | null;
    arrears_amount?: number | string;
    credit_limit?: number | string;
  };
}

// ============ Pool API (C-09) ============

export interface CrmPoolListParams {
  page?: number;
  pageSize?: number;
  keyword?: string;
  stage?: string;
  source?: string;
}

export interface CrmPoolRules {
  reclaim_days_default: number;
  reclaim_days_by_level: Record<string, number | null>;
  claim_daily_limit: number;
  private_limit: number;
  protect_days: number;
  skip_open_opportunity?: boolean;
  summary?: string;
}

export async function getCrmPoolListApi(params?: CrmPoolListParams) {
  return requestClient.get<PaginatedResponse<CrmAccount>>(`${BASE_URL}/crm/pool`, { params });
}

export async function getCrmPoolRulesApi() {
  const res = await requestClient.get<{ code?: number; data?: CrmPoolRules } | CrmPoolRules>(
    `${BASE_URL}/crm/pool/rules`,
  );
  return unwrapData(res);
}

export async function updateCrmPoolRulesApi(data: {
  reclaim_days_default: number;
  protect_days: number;
  claim_daily_limit: number;
  private_limit: number;
  skip_open_opportunity: boolean;
}) {
  const res = await requestClient.put<{ data?: CrmPoolRules } | CrmPoolRules>(
    `${BASE_URL}/crm/pool/rules`,
    data,
  );
  return unwrapData(res);
}

export async function claimCrmPoolApi(profileId: string) {
  return requestClient.post<CrmAccount>(`${BASE_URL}/crm/pool/${profileId}/claim`);
}

export async function assignCrmPoolApi(profileIds: string[], ownerId: string) {
  return requestClient.post(`${BASE_URL}/crm/pool/assign`, {
    profile_ids: profileIds,
    owner_id: ownerId,
  });
}

export async function releaseCrmPoolApi(profileId: string, reason?: string) {
  return requestClient.post<CrmAccount>(`${BASE_URL}/crm/pool/${profileId}/release`, {
    reason: reason || 'manual_release',
  });
}

export async function reclaimCrmPoolApi(dryRun = false) {
  return requestClient.post(`${BASE_URL}/crm/pool/reclaim`, { dry_run: dryRun });
}

// ============ Ticket API (C-13) ============

export interface CrmTicket {
  id: string;
  ticket_no: string;
  ticket_type: string;
  priority: string;
  status: string;
  channel: string;
  client_id?: string | null;
  client_name?: string | null;
  contact_name?: string | null;
  contact_phone?: string | null;
  subject: string;
  description?: string | null;
  order_ref_type?: string;
  order_ref_id?: string | null;
  order_ref_no?: string | null;
  goods_name?: string | null;
  serial_no?: string | null;
  warranty_status?: string;
  assignee_id?: string | null;
  assignee_name?: string | null;
  appointment_at?: string | null;
  address?: string | null;
  accepted_at?: string | null;
  checkin_at?: string | null;
  checkout_at?: string | null;
  checkin_lat?: number | string | null;
  checkin_lng?: number | string | null;
  checkin_address?: string | null;
  service_note?: string | null;
  fault_phenomenon?: string | null;
  treatment_measures?: string | null;
  parts_replaced?: string | null;
  exception_code?: string | null;
  exception_note?: string | null;
  sla_first_response_at?: string | null;
  sla_resolve_at?: string | null;
  first_responded_at?: string | null;
  resolved_at?: string | null;
  related_erp_return_id?: string | null;
  related_pos_refund_id?: string | null;
  related_erp_return_no?: string | null;
  related_pos_refund_no?: string | null;
  related_erp_return_status?: string | null;
  related_pos_refund_status?: string | null;
  close_reason?: string | null;
  result_note?: string | null;
  satisfaction?: number | string | null;
  remark?: string | null;
  sla_breached?: boolean;
  sys_create_datetime?: string;
}

export interface CrmTicketCreateInput {
  client_id: string;
  subject: string;
  ticket_type?: string;
  priority?: string;
  channel?: string;
  contact_name?: string;
  contact_phone?: string;
  description?: string;
  order_ref_type?: string;
  order_ref_id?: string;
  order_ref_no?: string;
  goods_name?: string;
  serial_no?: string;
  warranty_status?: string;
  assignee_id?: string;
  appointment_at?: string;
  address?: string;
  remark?: string;
}

export interface CrmTicketListParams {
  page?: number;
  pageSize?: number;
  status?: string;
  ticket_type?: string;
  priority?: string;
  assignee_id?: string;
  client_id?: string;
  keyword?: string;
}

export async function getCrmTicketListApi(params?: CrmTicketListParams) {
  return requestClient.get<PaginatedResponse<CrmTicket>>(`${BASE_URL}/crm/ticket`, { params });
}

export async function getCrmTicketDetailApi(id: string) {
  return requestClient.get<CrmTicket>(`${BASE_URL}/crm/ticket/${id}`);
}

export async function createCrmTicketApi(data: CrmTicketCreateInput) {
  return requestClient.post<CrmTicket>(`${BASE_URL}/crm/ticket`, data);
}

export async function assignCrmTicketApi(id: string, assigneeId: string) {
  return requestClient.post<CrmTicket>(`${BASE_URL}/crm/ticket/${id}/assign`, {
    assignee_id: assigneeId,
  });
}

export async function transitionCrmTicketApi(id: string, status: string, note?: string) {
  return requestClient.post<CrmTicket>(`${BASE_URL}/crm/ticket/${id}/transition`, {
    status,
    note,
  });
}

export async function linkCrmTicketReturnApi(
  id: string,
  data: {
    related_erp_return_id?: string;
    related_erp_return_no?: string;
    related_pos_refund_id?: string;
    related_pos_refund_no?: string;
  },
) {
  return requestClient.post<CrmTicket>(`${BASE_URL}/crm/ticket/${id}/link-return`, data);
}

export interface CrmTicketReturnCandidate {
  source: 'erp_return' | 'pos_refund' | string;
  id: string;
  number: string;
  status: string;
  status_label: string;
  amount?: number | string | null;
  client_id?: string | null;
  created_at?: string | null;
  jump_hint?: string | null;
}

export interface CrmTicketReturnSyncResult {
  ticket_id: string;
  ticket_status: string;
  changed: boolean;
  erp_return?: Record<string, unknown> | null;
  pos_refund?: Record<string, unknown> | null;
  message: string;
}

export async function getCrmTicketReturnCandidatesApi(id: string) {
  return requestClient.get<CrmTicketReturnCandidate[]>(
    `${BASE_URL}/crm/ticket/${id}/return-candidates`,
  );
}

export async function syncCrmTicketReturnApi(id: string) {
  return requestClient.post<CrmTicketReturnSyncResult>(
    `${BASE_URL}/crm/ticket/${id}/sync-return`,
  );
}

// ============ Ticket visit C-18 ============

export async function getCrmEngineerPoolApi(todayOnly = false) {
  return requestClient.get<CrmTicket[]>(`${BASE_URL}/crm/ticket/engineer/pool`, {
    params: { today_only: todayOnly },
  });
}

export async function dispatchCrmTicketApi(
  id: string,
  data: { assignee_id: string; appointment_at?: string; address?: string },
) {
  return requestClient.post<CrmTicket>(`${BASE_URL}/crm/ticket/${id}/dispatch`, data);
}

export async function acceptCrmTicketApi(id: string) {
  return requestClient.post<CrmTicket>(`${BASE_URL}/crm/ticket/${id}/accept`);
}

export async function checkinCrmTicketApi(
  id: string,
  data?: { lat?: number; lng?: number; address?: string },
) {
  return requestClient.post<CrmTicket>(`${BASE_URL}/crm/ticket/${id}/checkin`, data || {});
}

export async function saveCrmTicketServiceNoteApi(
  id: string,
  data: {
    service_note?: string;
    fault_phenomenon?: string;
    treatment_measures?: string;
    parts_replaced?: string;
  },
) {
  return requestClient.post<CrmTicket>(`${BASE_URL}/crm/ticket/${id}/service-note`, data);
}

export async function completeCrmTicketVisitApi(
  id: string,
  data: {
    service_note?: string;
    fault_phenomenon?: string;
    treatment_measures?: string;
    parts_replaced?: string;
    close_directly?: boolean;
  },
) {
  return requestClient.post<CrmTicket>(`${BASE_URL}/crm/ticket/${id}/complete-visit`, data);
}

export async function reportCrmTicketVisitExceptionApi(
  id: string,
  data: {
    exception_code: string;
    exception_note?: string;
    reschedule_at?: string;
  },
) {
  return requestClient.post<CrmTicket>(`${BASE_URL}/crm/ticket/${id}/visit-exception`, data);
}

export interface CrmWarrantyResult {
  ticket_id: string;
  warranty_status: string;
  warranty_start_date?: string | null;
  warranty_end_date?: string | null;
  warranty_months: number;
  source?: string | null;
  ref_id?: string | null;
  ref_no?: string | null;
  message: string;
}

export async function evaluateCrmTicketWarrantyApi(
  id: string,
  data?: {
    warranty_months?: number;
    start_date?: string;
    force_status?: string;
  },
) {
  return requestClient.post<CrmWarrantyResult>(
    `${BASE_URL}/crm/ticket/${id}/evaluate-warranty`,
    data || {},
  );
}

export async function registerCrmTicketPartsApi(
  id: string,
  data: {
    items?: Array<{
      name: string;
      qty?: number;
      goods_id?: string;
      unit?: string;
      remark?: string;
    }>;
    related_other_out_id?: string;
    related_other_out_no?: string;
    hang_pending_parts?: boolean;
  },
) {
  return requestClient.post<CrmTicket>(`${BASE_URL}/crm/ticket/${id}/parts`, data);
}

export async function resumeCrmTicketPartsApi(id: string, toStatus = 'processing') {
  return requestClient.post<CrmTicket>(`${BASE_URL}/crm/ticket/${id}/resume-parts`, {
    to_status: toStatus,
  });
}

// ============ WeCom C-15 / C-16 ============

export interface CrmWecomLookup {
  bound: boolean;
  external_userid: string;
  client_id?: string | null;
  profile_id?: string | null;
  client_name?: string | null;
  client_phone?: string | null;
  owner_id?: string | null;
  owner_name?: string | null;
  stage?: string | null;
  pool_status?: string | null;
  lead_id?: string | null;
  lead_name?: string | null;
}

export interface CrmWecomSidebarPortrait {
  stage?: string | null;
  stage_label?: string | null;
  source?: string | null;
  source_label?: string | null;
  pool_status?: string | null;
  pool_label?: string | null;
  tags?: string[];
  owner_name?: string | null;
  remark?: string | null;
  open_opp_count?: number;
  open_ticket_count?: number;
  wecom_follow_userids?: string[];
  notify_preference?: string | null;
}

export interface CrmWecomSidebarMaterial {
  id: string;
  name: string;
  msg_type: string;
  insert_text?: string;
  text?: string;
  link_title?: string | null;
  link_url?: string | null;
  image_url?: string | null;
}

export interface CrmWecomSidebar {
  mode: 'bound' | 'unbound' | string;
  external_userid: string;
  client_id?: string | null;
  profile?: Record<string, unknown> | null;
  portrait?: CrmWecomSidebarPortrait | null;
  client?: Record<string, unknown> | null;
  pos_customer?: Record<string, unknown> | null;
  opportunities?: Array<Record<string, unknown>>;
  tickets?: Array<Record<string, unknown>>;
  open_tickets?: Array<Record<string, unknown>>;
  open_ticket_count?: number;
  recent_follows?: Array<Record<string, unknown>>;
  timeline?: Array<Record<string, unknown>>;
  materials?: CrmWecomSidebarMaterial[];
  wecom_friend_status?: string | null;
  wecom_lost_at?: string | null;
  wecom_contact_way_code?: string | null;
  next_follow_at?: string | null;
  last_follow_at?: string | null;
  next_follow_at?: string | null;
  last_follow_at?: string | null;
  lead?: {
    id: string;
    name: string;
    phone?: string | null;
    status?: string;
    owner_id?: string | null;
    remark?: string | null;
  } | null;
  server_time?: string;
}

export interface CrmFunnelReport {
  days: number;
  since: string;
  process: Array<{
    key: string;
    code: string;
    name: string;
    seq: string;
    count: number;
    amount: number | string;
    amount_wan: number;
    conversion_rate?: number | null;
    avg_dwell_days?: number | null;
    mom_count_change?: number | null;
    note?: string;
  }>;
  metrics: CrmFunnelReport['process'];
  dwell_distribution: Array<{
    key: string;
    label: string;
    hint: string;
    count: number;
  }>;
  velocity: {
    opp_count: number;
    avg_deal_amount: number | string;
    win_rate: number;
    sales_cycle_days?: number | null;
    value?: number | null;
    formula: string;
  };
  health_signals: Array<{
    code: string;
    level: 'ok' | 'warn' | 'danger' | string;
    title: string;
    detail: string;
  }>;
  conclusion: string;
  contract_note?: string;
}

export interface CrmReportSummary {
  days: number;
  since: string;
  funnel: {
    leads: {
      total: number;
      open: number;
      converted: number;
      discarded: number;
      convert_rate: number;
    };
    stages: Array<{
      stage_id: string;
      code: string;
      name: string;
      is_won: boolean;
      is_lost: boolean;
      count: number;
      amount: number | string;
    }>;
    won_count: number;
    won_amount: number | string;
    lost_count: number;
    win_rate: number;
  };
  funnel_report?: CrmFunnelReport;
  activity: {
    follow_or_visit: number;
    task_done: number;
    overdue_open: number;
    by_owner: Array<{
      owner_id?: string | null;
      owner_name?: string;
      count: number;
    }>;
  };
  ticket: {
    total: number;
    by_status: Array<{ status: string; count: number }>;
    by_type: Array<{ ticket_type: string; count: number }>;
    closed: number;
    on_time_closed: number;
    on_time_rate: number;
    sla_breach_open: number;
  };
  wecom: {
    bound_accounts: number;
    active_friends?: number;
    lost_friends?: number;
  };
}

export interface CrmDashboard extends CrmReportSummary {
  customer?: {
    new: number;
    active: number;
    by_stage: {
      prospect: number;
      intent: number;
      won: number;
      dormant: number;
      lost: number;
    };
    pool_public: number;
    pool_entered: number;
    pool_claimed: number;
  };
  wecom: {
    bound_accounts: number;
    leads_period?: number;
    contact_ways?: Array<{
      id: string;
      name: string;
      code: string;
      lead_count: number;
      last_lead_at?: string | null;
      is_active?: boolean;
    }>;
    contact_way_leads_total?: number;
  };
  service?: {
    visit_tickets: number;
    engineer_stats: Array<{
      assignee_id: string;
      assignee_name: string;
      total: number;
      closed: number;
    }>;
    parts_tickets: number;
    return_exchange: number;
    return_ratio: number;
  };
  reconcile?: {
    crm_won_amount: number | string;
    crm_won_count: number;
    erp_sales_amount: number | string;
    erp_sales_count: number;
    pos_sales_amount: number | string;
    pos_sales_count: number;
    gap_crm_vs_erp: number | string;
    gap_crm_vs_pos: number | string;
    note: string;
    since_date?: string;
  };
  outbound?: {
    enabled: boolean;
    note: string;
  };
  collection?: {
    open_tasks: number;
    done_period: number;
    created_period: number;
    done_rate: number;
    ar_clients: number;
  };
  performance?: {
    weighted_pipeline?: number | string;
    people?: Array<{
      owner_id?: string | null;
      owner_name: string;
      follow_count: number;
      won_count: number;
      won_amount?: number | string;
      weighted_pipeline?: number | string;
      month_target?: number | string;
      expected_target?: number | string;
      achieve_rate?: number;
    }>;
    stage_dwell?: Array<{
      stage_id: string;
      name: string;
      avg_days: number;
      sample: number;
    }>;
    lost_reasons?: Array<{ code: string; name: string; count: number }>;
  };
}

export async function lookupCrmWecomExternalApi(externalUserid: string) {
  return requestClient.get<CrmWecomLookup>(`${BASE_URL}/crm/wecom/external/lookup`, {
    params: { external_userid: externalUserid },
  });
}

export async function bindCrmWecomExternalApi(data: {
  client_id: string;
  external_userid: string;
  force?: boolean;
}) {
  return requestClient.post<{
    profile_id: string;
    client_id: string;
    external_userid: string;
  }>(`${BASE_URL}/crm/wecom/external/bind`, data);
}

export async function unbindCrmWecomExternalApi(data: {
  client_id?: string;
  external_userid?: string;
}) {
  return requestClient.post(`${BASE_URL}/crm/wecom/external/unbind`, data);
}

export interface CrmWecomJsapiSignature {
  corpId: string;
  agentId: number | string;
  timestamp: number;
  nonceStr: string;
  signature: string;
  agentSignature: string;
  url?: string;
  jsApiList?: string[];
}

export async function getCrmWecomJsapiSignatureApi(url: string) {
  const res = await requestClient.get<
    CrmWecomJsapiSignature | { data?: CrmWecomJsapiSignature }
  >(`${BASE_URL}/crm/wecom/jsapi/signature`, { params: { url } });
  return unwrapData(res) as CrmWecomJsapiSignature;
}

export async function getCrmWecomSidebarApi(externalUserid: string) {
  const res = await requestClient.get<CrmWecomSidebar | { data?: CrmWecomSidebar }>(
    `${BASE_URL}/crm/wecom/sidebar`,
    { params: { external_userid: externalUserid } },
  );
  return unwrapData(res);
}

export async function createCrmWecomSidebarFollowApi(
  externalUserid: string,
  data: { content: string; next_follow_at?: string },
) {
  return requestClient.post<{ activity_id: string }>(
    `${BASE_URL}/crm/wecom/sidebar/follow`,
    data,
    { params: { external_userid: externalUserid } },
  );
}

export async function createCrmWecomSidebarTicketApi(
  externalUserid: string,
  data: {
    subject: string;
    ticket_type?: string;
    description?: string;
    priority?: string;
    contact_phone?: string;
  },
) {
  return requestClient.post<{ ticket_id: string; ticket_no: string }>(
    `${BASE_URL}/crm/wecom/sidebar/ticket`,
    data,
    { params: { external_userid: externalUserid } },
  );
}

export async function createCrmWecomSidebarOpportunityApi(
  externalUserid: string,
  data: { name: string; amount?: number; stage_id?: string; remark?: string },
) {
  return requestClient.post<{ opportunity_id: string; name: string }>(
    `${BASE_URL}/crm/wecom/sidebar/opportunity`,
    data,
    { params: { external_userid: externalUserid } },
  );
}

export interface CrmWecomOpsSummary {
  days: number;
  since: string;
  summary: {
    bound_accounts: number;
    active_friends: number;
    lost_friends: number;
    lost_in_period: number;
    new_bound_in_period: number;
    new_leads_in_period: number;
    converted_leads_in_period: number;
    lead_convert_rate: number;
    contact_way_active: number;
  };
  contact_ways: Array<{
    id: string;
    name: string;
    code: string;
    state: string;
    is_active: boolean;
    lead_count: number;
    lost_count: number;
    retain_rate: number;
    period_leads?: number;
    period_lost?: number;
    reception_strategy?: string;
    welcome_enabled?: boolean;
    last_lead_at?: string | null;
    last_lost_at?: string | null;
    lead_tag?: string | null;
  }>;
  new_bound_by_way: Array<{ wecom_contact_way_code: string; count: number }>;
  recent_lost: Array<{
    id: string;
    client_id: string;
    client_name?: string | null;
    owner_id?: string | null;
    owner_name?: string | null;
    wecom_lost_at?: string | null;
    wecom_lost_by_userid?: string | null;
    wecom_contact_way_code?: string | null;
    stage?: string;
  }>;
}

export async function getCrmWecomOpsSummaryApi(days = 30) {
  const res = await requestClient.get<CrmWecomOpsSummary | { data?: CrmWecomOpsSummary }>(
    `${BASE_URL}/crm/wecom/ops/summary`,
    { params: { days } },
  );
  return unwrapData(res);
}

export async function getCrmReportSummaryApi(days = 30) {
  const res = await requestClient.get<CrmReportSummary | { data?: CrmReportSummary }>(
    `${BASE_URL}/crm/report/summary`,
    { params: { days } },
  );
  return unwrapData(res);
}

export async function getCrmFunnelReportApi(days = 30) {
  const res = await requestClient.get<CrmFunnelReport | { data?: CrmFunnelReport }>(
    `${BASE_URL}/crm/report/funnel`,
    { params: { days } },
  );
  return unwrapData(res);
}

export async function getCrmDashboardApi(days = 30) {
  const res = await requestClient.get<CrmDashboard | { data?: CrmDashboard }>(
    `${BASE_URL}/crm/report/dashboard`,
    { params: { days } },
  );
  return unwrapData(res);
}

// ============ Tag / Segment C-20 ============

export interface CrmTagRule {
  id: string;
  code: string;
  name: string;
  rule_type: string;
  tag: string;
  params?: Record<string, unknown>;
  also_set_stage?: string | null;
  remove_if_unmatched?: boolean;
  is_active?: boolean;
  sort?: number;
  remark?: string | null;
}

export interface CrmSegment {
  id: string;
  name: string;
  code: string;
  filters?: Record<string, unknown>;
  is_active?: boolean;
  remark?: string | null;
  last_run_at?: string | null;
  last_member_count?: number;
}

export interface CrmSegmentMember {
  profile_id: string;
  client_id: string;
  client_name?: string | null;
  client_phone?: string | null;
  stage?: string;
  tags?: string[];
  owner_name?: string | null;
  total_consumption?: number | string;
  total_orders?: number;
  level?: string | null;
}

export async function getCrmTagRuleListApi() {
  return requestClient.get<CrmTagRule[]>(`${BASE_URL}/crm/tag-rule`);
}

export async function createCrmTagRuleApi(data: Partial<CrmTagRule>) {
  return requestClient.post<CrmTagRule>(`${BASE_URL}/crm/tag-rule`, data);
}

export async function runCrmTagRulesApi(
  dryRun = true,
  limit = 5000,
  options?: { sync_wecom?: boolean; wecom_push_limit?: number },
) {
  return requestClient.post(`${BASE_URL}/crm/tag-rule/run`, {
    dry_run: dryRun,
    limit,
    sync_wecom: !!options?.sync_wecom && !dryRun,
    wecom_push_limit: options?.wecom_push_limit ?? 200,
  });
}

/** 从企微拉取客户标签合并到 CRM（不回写企微） */
export async function syncCrmAccountTagsFromWecomApi(
  profileId: string,
  mode: 'merge_add' | 'align_mapped' = 'merge_add',
) {
  return requestClient.post(`${BASE_URL}/crm/account/${profileId}/tags/sync-from-wecom`, {
    mode,
  });
}

/** 管理员：批量补偿从企微同步客户标签 */
export async function compensateCrmWecomTagsApi(data?: {
  mode?: 'merge_add' | 'align_mapped';
  limit?: number;
  stale_hours?: number;
  only_stale?: boolean;
}) {
  return requestClient.post(`${BASE_URL}/crm/wecom/corp-tag/compensate`, {
    mode: data?.mode ?? 'merge_add',
    limit: data?.limit ?? 200,
    stale_hours: data?.stale_hours ?? 24,
    only_stale: data?.only_stale ?? true,
  });
}

export async function getCrmSegmentListApi() {
  return requestClient.get<CrmSegment[]>(`${BASE_URL}/crm/segment`);
}

export async function createCrmSegmentApi(data: {
  name: string;
  code: string;
  filters?: Record<string, unknown>;
  is_active?: boolean;
  remark?: string;
}) {
  return requestClient.post<CrmSegment>(`${BASE_URL}/crm/segment`, data);
}

export async function updateCrmSegmentApi(
  id: string,
  data: {
    name: string;
    code: string;
    filters?: Record<string, unknown>;
    is_active?: boolean;
    remark?: string;
  },
) {
  return requestClient.put<CrmSegment>(`${BASE_URL}/crm/segment/${id}`, data);
}

export async function deleteCrmSegmentApi(id: string) {
  return requestClient.delete(`${BASE_URL}/crm/segment/${id}`);
}

export async function previewCrmSegmentApi(filters: Record<string, unknown>, limit = 100) {
  return requestClient.post<{
    count: number;
    items: CrmSegmentMember[];
    truncated?: boolean;
  }>(`${BASE_URL}/crm/segment/preview`, { filters, limit });
}

export async function previewCrmSegmentByIdApi(id: string, limit = 100) {
  return requestClient.get<{
    count: number;
    items: CrmSegmentMember[];
    segment_id?: string;
    segment_name?: string;
  }>(`${BASE_URL}/crm/segment/${id}/preview`, { params: { limit } });
}

export async function issueCrmSegmentCouponApi(
  id: string,
  data: {
    name: string;
    coupon_type?: string;
    discount_value: number;
    min_amount?: number;
    start_date: string;
    end_date: string;
    max_usage?: number;
    limit?: number;
  },
) {
  return requestClient.post(`${BASE_URL}/crm/segment/${id}/issue-coupon`, data);
}

// ============ WeCom Contact Way C-21 ============

export interface CrmWecomMaterial {
  id: string;
  name: string;
  msg_type: 'text' | 'link' | 'image' | string;
  text?: string | null;
  link_title?: string | null;
  link_url?: string | null;
  link_picurl?: string | null;
  link_desc?: string | null;
  image_url?: string | null;
  image_pic_url?: string | null;
  is_active?: boolean;
  remark?: string | null;
}

export type CrmWecomMaterialPayload = {
  name: string;
  msg_type: 'text' | 'link' | 'image';
  text?: string;
  link_title?: string;
  link_url?: string;
  link_picurl?: string;
  link_desc?: string;
  image_url?: string;
  is_active?: boolean;
  remark?: string;
};

export interface CrmWecomContactWay {
  id: string;
  name: string;
  code: string;
  state: string;
  config_id?: string | null;
  qr_code?: string | null;
  wecom_userids?: string[];
  reception_strategy?: 'assigned' | 'round_robin' | string;
  reception_daily_limit?: number | null;
  rr_cursor?: number;
  active_reception_userid?: string | null;
  owner_id?: string | null;
  owner_name?: string | null;
  lead_source?: string;
  lead_tag?: string | null;
  skip_verify?: boolean;
  welcome_enabled?: boolean;
  welcome_material_id?: string | null;
  welcome_material_name?: string | null;
  welcome_text?: string | null;
  welcome_link_title?: string | null;
  welcome_link_url?: string | null;
  welcome_link_picurl?: string | null;
  welcome_link_desc?: string | null;
  sop_enabled?: boolean;
  sop_create_task?: boolean;
  sop_follow_hours?: number;
  sop_task_title?: string | null;
  is_active?: boolean;
  lead_count?: number;
  lost_count?: number;
  last_lead_at?: string | null;
  last_lost_at?: string | null;
  remark?: string | null;
}

export type CrmWecomContactWayPayload = {
  name: string;
  code: string;
  state?: string;
  qr_code?: string;
  wecom_userids?: string[];
  reception_strategy?: 'assigned' | 'round_robin';
  reception_daily_limit?: number | null;
  owner_id?: string;
  lead_source?: string;
  lead_tag?: string;
  skip_verify?: boolean;
  welcome_enabled?: boolean;
  welcome_material_id?: string | null;
  welcome_text?: string;
  welcome_link_title?: string;
  welcome_link_url?: string;
  welcome_link_picurl?: string;
  welcome_link_desc?: string;
  sop_enabled?: boolean;
  sop_create_task?: boolean;
  sop_follow_hours?: number;
  sop_task_title?: string;
  is_active?: boolean;
  remark?: string;
  sync_wecom?: boolean;
};

export interface CrmAssignRule {
  id: string;
  name: string;
  priority?: number;
  is_active?: boolean;
  match_source?: string | null;
  match_contact_way_code?: string | null;
  match_lead_tag?: string | null;
  strategy: 'fixed' | 'round_robin' | 'to_public' | string;
  assignee_user_ids?: string[];
  rr_cursor?: number;
  remark?: string | null;
}

export type CrmAssignRulePayload = {
  name: string;
  priority?: number;
  is_active?: boolean;
  match_source?: string;
  match_contact_way_code?: string;
  match_lead_tag?: string;
  strategy: 'fixed' | 'round_robin' | 'to_public';
  assignee_user_ids?: string[];
  remark?: string;
};

export interface CrmWecomGroupChat {
  id: string;
  chat_id: string;
  name?: string;
  owner_userid?: string;
  notice?: string;
  member_count?: number;
  external_member_count?: number;
  create_time?: string | null;
  status?: number;
  tags?: string[];
  last_synced_at?: string | null;
  is_active?: boolean;
  remark?: string | null;
  sop_enabled?: boolean;
  sop_follow_hours?: number;
  sop_task_title?: string | null;
}

export async function getCrmWecomGroupChatListApi(params?: {
  active_only?: boolean;
  keyword?: string;
}) {
  return requestClient.get<CrmWecomGroupChat[]>(`${BASE_URL}/crm/wecom/group-chat`, {
    params,
  });
}

export async function syncCrmWecomGroupChatsApi(data?: {
  owner_userids?: string[];
  max_pages?: number;
}) {
  const res = await requestClient.post<{ data?: Record<string, unknown> } | Record<string, unknown>>(
    `${BASE_URL}/crm/wecom/group-chat/sync`,
    data || {},
  );
  return unwrapData(res) as {
    pages?: number;
    listed?: number;
    upserted?: number;
    error_count?: number;
    errors?: string[];
  };
}

export async function syncOneCrmWecomGroupChatApi(id: string) {
  return requestClient.post<CrmWecomGroupChat>(
    `${BASE_URL}/crm/wecom/group-chat/${id}/sync`,
    {},
  );
}

export async function updateCrmWecomGroupChatApi(
  id: string,
  data: {
    tags?: string[];
    remark?: string;
    is_active?: boolean;
    sop_enabled?: boolean;
    sop_follow_hours?: number;
    sop_task_title?: string;
  },
) {
  return requestClient.put<CrmWecomGroupChat>(`${BASE_URL}/crm/wecom/group-chat/${id}`, data);
}

export interface CrmWecomGroupJoinWay {
  id: string;
  name: string;
  state: string;
  config_id?: string | null;
  qr_code?: string | null;
  scene?: number;
  chat_id_list?: string[];
  auto_create_room?: boolean;
  room_base_name?: string;
  room_base_id?: number;
  wecom_remark?: string;
  is_active?: boolean;
  remark?: string | null;
}

export type CrmWecomGroupJoinWayPayload = {
  name: string;
  state?: string;
  scene?: number;
  chat_id_list?: string[];
  auto_create_room?: boolean;
  room_base_name?: string;
  room_base_id?: number;
  wecom_remark?: string;
  is_active?: boolean;
  remark?: string;
  sync_wecom?: boolean;
};

export async function getCrmWecomGroupJoinWayListApi(params?: { active_only?: boolean }) {
  return requestClient.get<CrmWecomGroupJoinWay[]>(`${BASE_URL}/crm/wecom/group-join-way`, {
    params,
  });
}

export async function createCrmWecomGroupJoinWayApi(data: CrmWecomGroupJoinWayPayload) {
  return requestClient.post<CrmWecomGroupJoinWay>(`${BASE_URL}/crm/wecom/group-join-way`, data);
}

export async function updateCrmWecomGroupJoinWayApi(id: string, data: CrmWecomGroupJoinWayPayload) {
  return requestClient.put<CrmWecomGroupJoinWay>(
    `${BASE_URL}/crm/wecom/group-join-way/${id}`,
    data,
  );
}

export async function syncCrmWecomGroupJoinWayApi(id: string) {
  return requestClient.post<CrmWecomGroupJoinWay>(
    `${BASE_URL}/crm/wecom/group-join-way/${id}/sync`,
    {},
  );
}

export async function deleteCrmWecomGroupJoinWayApi(id: string) {
  return requestClient.delete(`${BASE_URL}/crm/wecom/group-join-way/${id}`);
}

export interface CrmWecomMassTask {
  id: string;
  name: string;
  chat_type: 'single' | 'group' | string;
  sender_userid?: string;
  text?: string;
  link_title?: string;
  link_url?: string;
  link_picurl?: string;
  link_desc?: string;
  external_userids?: string[];
  chat_id_list?: string[];
  status?: string;
  msgid?: string;
  fail_list?: unknown[];
  error_message?: string;
  remark?: string | null;
}

export type CrmWecomMassTaskPayload = {
  name: string;
  chat_type: 'single' | 'group';
  sender_userid?: string;
  text?: string;
  link_title?: string;
  link_url?: string;
  link_picurl?: string;
  link_desc?: string;
  external_userids?: string[];
  chat_id_list?: string[];
  remark?: string;
  submit?: boolean;
};

export async function getCrmWecomMassTaskListApi() {
  return requestClient.get<CrmWecomMassTask[]>(`${BASE_URL}/crm/wecom/mass-task`);
}

export async function createCrmWecomMassTaskApi(data: CrmWecomMassTaskPayload) {
  return requestClient.post<CrmWecomMassTask>(`${BASE_URL}/crm/wecom/mass-task`, data);
}

export async function submitCrmWecomMassTaskApi(id: string) {
  return requestClient.post<CrmWecomMassTask>(`${BASE_URL}/crm/wecom/mass-task/${id}/submit`, {});
}

export async function deleteCrmWecomMassTaskApi(id: string) {
  return requestClient.delete(`${BASE_URL}/crm/wecom/mass-task/${id}`);
}

export interface CrmWecomMomentTask {
  id: string;
  name: string;
  text?: string;
  link_title?: string;
  link_url?: string;
  link_picurl?: string;
  link_desc?: string;
  sender_userids?: string[];
  status?: string;
  jobid?: string;
  error_message?: string;
  remark?: string | null;
}

export type CrmWecomMomentTaskPayload = {
  name: string;
  text?: string;
  link_title?: string;
  link_url?: string;
  link_picurl?: string;
  link_desc?: string;
  sender_userids?: string[];
  remark?: string;
  submit?: boolean;
};

export async function getCrmWecomMomentTaskListApi() {
  return requestClient.get<CrmWecomMomentTask[]>(`${BASE_URL}/crm/wecom/moment-task`);
}

export async function createCrmWecomMomentTaskApi(data: CrmWecomMomentTaskPayload) {
  return requestClient.post<CrmWecomMomentTask>(`${BASE_URL}/crm/wecom/moment-task`, data);
}

export async function submitCrmWecomMomentTaskApi(id: string) {
  return requestClient.post<CrmWecomMomentTask>(
    `${BASE_URL}/crm/wecom/moment-task/${id}/submit`,
    {},
  );
}

export async function deleteCrmWecomMomentTaskApi(id: string) {
  return requestClient.delete(`${BASE_URL}/crm/wecom/moment-task/${id}`);
}

export async function getCrmAssignRuleListApi(params?: { active_only?: boolean }) {
  return requestClient.get<CrmAssignRule[]>(`${BASE_URL}/crm/assign-rule`, { params });
}

export async function createCrmAssignRuleApi(data: CrmAssignRulePayload) {
  return requestClient.post<CrmAssignRule>(`${BASE_URL}/crm/assign-rule`, data);
}

export async function updateCrmAssignRuleApi(id: string, data: CrmAssignRulePayload) {
  return requestClient.put<CrmAssignRule>(`${BASE_URL}/crm/assign-rule/${id}`, data);
}

export async function deleteCrmAssignRuleApi(id: string) {
  return requestClient.delete(`${BASE_URL}/crm/assign-rule/${id}`);
}

export async function getCrmWecomMaterialListApi(params?: { active_only?: boolean }) {
  return requestClient.get<CrmWecomMaterial[]>(`${BASE_URL}/crm/wecom/material`, {
    params,
  });
}

export async function createCrmWecomMaterialApi(data: CrmWecomMaterialPayload) {
  return requestClient.post<CrmWecomMaterial>(`${BASE_URL}/crm/wecom/material`, data);
}

export async function updateCrmWecomMaterialApi(
  id: string,
  data: CrmWecomMaterialPayload,
) {
  return requestClient.put<CrmWecomMaterial>(`${BASE_URL}/crm/wecom/material/${id}`, data);
}

export async function deleteCrmWecomMaterialApi(id: string) {
  return requestClient.delete(`${BASE_URL}/crm/wecom/material/${id}`);
}

export async function getCrmWecomContactWayListApi() {
  return requestClient.get<CrmWecomContactWay[]>(`${BASE_URL}/crm/wecom/contact-way`);
}

export async function createCrmWecomContactWayApi(data: CrmWecomContactWayPayload) {
  return requestClient.post<CrmWecomContactWay>(`${BASE_URL}/crm/wecom/contact-way`, data);
}

export async function updateCrmWecomContactWayApi(
  id: string,
  data: CrmWecomContactWayPayload,
) {
  return requestClient.put<CrmWecomContactWay>(`${BASE_URL}/crm/wecom/contact-way/${id}`, data);
}

export async function syncCrmWecomContactWayApi(id: string) {
  return requestClient.post<CrmWecomContactWay>(`${BASE_URL}/crm/wecom/contact-way/${id}/sync`);
}

export async function copyCrmWecomContactWayApi(id: string) {
  return requestClient.post<CrmWecomContactWay>(`${BASE_URL}/crm/wecom/contact-way/${id}/copy`);
}

export async function batchActiveCrmWecomContactWayApi(ids: string[], is_active: boolean) {
  return requestClient.post(`${BASE_URL}/crm/wecom/contact-way/batch-active`, {
    ids,
    is_active,
  });
}

// ============ WeCom Corp Tags P1-1 ============

export interface CrmWecomCorpTag {
  id: string;
  wecom_group_id: string;
  wecom_group_name?: string;
  wecom_tag_id: string;
  wecom_tag_name: string;
  local_name: string;
  order?: number;
  is_active?: boolean;
  last_synced_at?: string | null;
  remark?: string | null;
}

export async function getCrmWecomCorpTagListApi(params?: { active_only?: boolean }) {
  return requestClient.get<CrmWecomCorpTag[]>(`${BASE_URL}/crm/wecom/corp-tag`, {
    params,
  });
}

export async function pullCrmWecomCorpTagsApi() {
  const res = await requestClient.post<
    | { created?: number; updated?: number; deactivated?: number; total_active?: number }
    | { data?: { created?: number; updated?: number; deactivated?: number; total_active?: number } }
  >(`${BASE_URL}/crm/wecom/corp-tag/pull`);
  return unwrapData(res);
}

export async function updateCrmWecomCorpTagApi(
  id: string,
  data: { local_name?: string; is_active?: boolean; remark?: string },
) {
  return requestClient.put<CrmWecomCorpTag>(`${BASE_URL}/crm/wecom/corp-tag/${id}`, data);
}

export async function pushCrmWecomCorpTagsApi(data: {
  profile_id: string;
  add?: string[];
  remove?: string[];
  follow_userid?: string;
}) {
  const res = await requestClient.post(`${BASE_URL}/crm/wecom/corp-tag/push`, data);
  return unwrapData(res);
}

// ============ WeCom On-job Transfer P1-2 ============

export interface CrmWecomTransferLog {
  id: string;
  transfer_kind?: 'on_job' | 'resigned' | string;
  handover_userid: string;
  takeover_userid: string;
  status: string;
  success_count: number;
  fail_count: number;
  profile_count: number;
  transfer_success_msg?: string;
  created_at?: string | null;
}

export async function transferCrmWecomCustomersApi(data: {
  handover_userid: string;
  takeover_userid: string;
  profile_ids: string[];
  transfer_kind?: 'on_job' | 'resigned';
  transfer_success_msg?: string;
  update_local_owner?: boolean;
}) {
  const res = await requestClient.post<
    | {
        log_id?: string;
        status?: string;
        transfer_kind?: string;
        wecom_success?: number;
        wecom_fail?: number;
        local_updated?: number;
        skipped?: Array<{ profile_id: string; reason: string }>;
        takeover_user_bound?: boolean;
      }
    | { data?: Record<string, any> }
  >(`${BASE_URL}/crm/wecom/transfer`, data);
  return unwrapData(res);
}

export async function getCrmWecomResignedQueueApi(params?: {
  handover_userid?: string;
  limit?: number;
}) {
  const res = await requestClient.get<
    | {
        count?: number;
        items?: Array<Record<string, any>>;
        inactive_owners?: Array<{
          id: string;
          name: string;
          wecom_userid?: string | null;
          user_status?: number;
        }>;
      }
    | { data?: Record<string, any> }
  >(`${BASE_URL}/crm/wecom/transfer/resigned-queue`, { params });
  return unwrapData(res);
}

export async function getCrmWecomTransferLogsApi(
  limit = 50,
  kind?: 'on_job' | 'resigned',
) {
  const res = await requestClient.get<
    CrmWecomTransferLog[] | { data?: CrmWecomTransferLog[] }
  >(`${BASE_URL}/crm/wecom/transfer/logs`, { params: { limit, kind } });
  return unwrapData(res);
}

// ============ Notify orchestration C-23 ============

export interface CrmNotifyPolicy {
  id: string;
  intent: string;
  name: string;
  channel_priority?: string[];
  fallback_until_success?: boolean;
  rate_limit_hours?: number;
  quiet_start?: number | null;
  quiet_end?: number | null;
  allow_in_quiet?: string[];
  is_active?: boolean;
  remark?: string | null;
}

export interface CrmNotifyLogRow {
  id: string;
  intent: string;
  recipient_id: string;
  title: string;
  channels_tried?: string[];
  channel_results?: Record<string, boolean>;
  success: boolean;
  skipped_reason?: string | null;
  link_type?: string | null;
  link_id?: string | null;
  created_at?: string | null;
}

export async function getCrmNotifyPolicyListApi() {
  return requestClient.get<CrmNotifyPolicy[]>(`${BASE_URL}/crm/notify/policy`);
}

export async function updateCrmNotifyPolicyApi(
  intent: string,
  data: {
    name?: string;
    channel_priority?: string[];
    fallback_until_success?: boolean;
    rate_limit_hours?: number;
    quiet_start?: number | null;
    quiet_end?: number | null;
    allow_in_quiet?: string[];
    is_active?: boolean;
    remark?: string | null;
  },
) {
  return requestClient.put<CrmNotifyPolicy>(`${BASE_URL}/crm/notify/policy/${intent}`, data);
}

export async function getCrmNotifyLogsApi(params?: { intent?: string; limit?: number }) {
  return requestClient.get<CrmNotifyLogRow[]>(`${BASE_URL}/crm/notify/logs`, { params });
}

export async function ensureCrmNotifyDefaultsApi() {
  return requestClient.post<{ count: number; intents: string[] }>(
    `${BASE_URL}/crm/notify/ensure-defaults`,
  );
}

export async function testCrmNotifyApi(data: {
  intent?: string;
  title?: string;
  content?: string;
  recipient_ids?: string[];
  force_channels?: string[];
}) {
  return requestClient.post(`${BASE_URL}/crm/notify/test`, data);
}

import { requestClient } from '#/api/request';

export interface BomSubstitute {
  id?: string;
  material_id: string;
  material_number?: string;
  material_name?: string;
  unit_id: string;
  unit_name?: string;
  priority?: number;
  ratio?: number;
  remark?: string | null;
}

export interface BomItem {
  id?: string;
  material_id: string;
  material_number?: string;
  material_name?: string;
  unit_id: string;
  unit_name?: string;
  qty_per: number;
  loss_rate?: number;
  sort?: number;
  remark?: string | null;
  substitute?: BomSubstitute | null;
  substitutes?: BomSubstitute[];
}

export interface Bom {
  id: string;
  number: string;
  product_id: string;
  product_number?: string;
  product_name?: string;
  version: string;
  is_active: boolean;
  approval_status?: 'draft' | 'obsolete' | 'released';
  effective_date?: null | string;
  expiry_date?: null | string;
  released_at?: null | string;
  remark?: string | null;
  items_count?: number;
  items?: BomItem[];
}

export interface BomExplodeNode {
  level: number;
  bom_id?: string;
  bom_number?: string;
  bom_version?: string;
  material_id: string;
  material_number?: string;
  material_name?: string;
  unit_id?: string;
  unit_name?: string;
  qty_per: number;
  loss_rate: number;
  quantity: number;
  has_child_bom: boolean;
  substitutes?: BomSubstitute[];
  children?: BomExplodeNode[];
}

export interface BomExplode {
  bom_id: string;
  bom_number: string;
  version: string;
  product_id: string;
  product_number?: string;
  product_name?: string;
  quantity: number;
  children: BomExplodeNode[];
}

export interface WorkOrderMaterial {
  id: string;
  material_id: string;
  material_number?: string;
  material_name?: string;
  unit_id: string;
  unit_name?: string;
  planned_qty: number;
  issued_qty: number;
  unit_cost: number;
  amount: number;
}

export interface WorkOrder {
  id: string;
  number: string;
  bom_id?: string;
  bom_number?: string;
  routing_id?: string | null;
  routing_number?: string;
  routing_version?: string;
  product_id: string;
  product_number?: string;
  product_name?: string;
  warehouse_id: string;
  warehouse_name?: string;
  project_id?: string | null;
  project_name?: string | null;
  other_out_id?: string | null;
  other_out_number?: string | null;
  plan_qty: number;
  completed_qty: number;
  status: string;
  status_display?: string;
  plan_date?: string | null;
  start_date?: string | null;
  finish_date?: string | null;
  materials_issued: boolean;
  total_material_cost: number;
  source_type?: string;
  source_type_display?: string;
  source_id?: string | null;
  source_number?: string | null;
  close_remark?: string | null;
  remark?: string | null;
  materials?: WorkOrderMaterial[];
  ops?: WorkOrderOp[];
}

export interface WorkOrderOp {
  id?: string;
  seq: number;
  name: string;
  work_center_id?: string | null;
  work_center_name?: string;
  std_hours: number;
  is_outsource: boolean;
  status: string;
  status_display?: string;
  input_qty?: number;
  good_qty?: number;
  scrap_qty?: number;
  transferred_qty?: number;
  actual_hours?: number;
  wip_qty?: number;
  transferable_qty?: number;
  started_at?: string | null;
  finished_at?: string | null;
}

export interface ShopReport {
  id: string;
  number: string;
  work_order_id?: string;
  work_order_number?: string;
  work_order_op_id?: string;
  op_seq?: number;
  op_name?: string;
  work_center_id?: string | null;
  work_center_name?: string;
  report_date?: string;
  good_qty: number;
  scrap_qty: number;
  labor_hours: number;
  operator_name?: string | null;
  status: string;
  status_display?: string;
  void_remark?: string | null;
  remark?: string | null;
}

export interface OpTransfer {
  id: string;
  number: string;
  work_order_id?: string;
  work_order_number?: string;
  from_op_id?: string;
  from_op_seq?: number;
  from_op_name?: string;
  to_op_id?: string;
  to_op_seq?: number;
  to_op_name?: string;
  quantity: number;
  transfer_date?: string;
  status: string;
  status_display?: string;
  remark?: string | null;
}

export interface ShortageLine {
  material_id: string;
  material_number?: string;
  material_name?: string;
  unit_id?: string;
  unit_name?: string;
  planned_qty: number;
  issued_qty: number;
  remain_need: number;
  available_qty: number;
  shortage_qty: number;
  suggest_purchase_qty: number;
}

export interface WorkOrderShortage {
  work_order_id: string;
  work_order_number: string;
  warehouse_id?: string;
  warehouse_name?: string;
  has_shortage: boolean;
  lines: ShortageLine[];
}

export interface WorkOrderIssueLine {
  id?: string;
  material_id: string;
  material_number?: string;
  material_name?: string;
  unit_id?: string;
  unit_name?: string;
  quantity: number;
  unit_cost?: number;
  amount?: number;
}

export interface WorkOrderIssue {
  id: string;
  number: string;
  issue_type: 'issue' | 'return' | string;
  issue_type_display?: string;
  issue_date: string;
  total_quantity: number;
  total_amount: number;
  other_out_id?: string | null;
  other_out_number?: string | null;
  other_in_id?: string | null;
  other_in_number?: string | null;
  remark?: string | null;
  lines?: WorkOrderIssueLine[];
}

export interface ManufactureOverviewAttention {
  id: string;
  number: string;
  product_number?: string | null;
  product_name?: string | null;
  status?: string | null;
  status_display?: string | null;
  plan_date?: string | null;
  days_late?: number | null;
  warehouse_name?: string | null;
  shortage_line_count?: number | null;
  shortage_qty_total?: number | null;
}

export interface ManufactureOverview {
  in_progress: number;
  completed_today: number;
  shortage_orders: number;
  delayed_orders: number;
  as_of?: string | null;
  delayed_items?: ManufactureOverviewAttention[];
  shortage_items?: ManufactureOverviewAttention[];
}

function normalizeList<T>(data: any): T[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

export async function getBomListApi(params?: Record<string, any>) {
  const data = await requestClient.get<any>('/api/core/bom', { params });
  return normalizeList<Bom>(data);
}

export async function getBomDetailApi(id: string) {
  return requestClient.get<Bom>(`/api/core/bom/${id}`);
}

export async function getNextBomNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/bom/number/next');
}

export async function createBomApi(data: {
  number?: string;
  product_id: string;
  version?: string;
  is_active?: boolean;
  remark?: string;
  items: Array<BomItem & { substitute?: BomSubstitute | null }>;
}) {
  return requestClient.post<Bom>('/api/core/bom', data);
}

export async function updateBomApi(id: string, data: {
  number?: string;
  product_id: string;
  version?: string;
  is_active?: boolean;
  remark?: string;
  items: Array<BomItem & { substitute?: BomSubstitute | null }>;
}) {
  return requestClient.put<Bom>(`/api/core/bom/${id}`, data);
}

export async function explodeBomApi(id: string, qty = 1) {
  return requestClient.get<BomExplode>(`/api/core/bom/${id}/explode`, {
    params: { qty },
  });
}

export async function deleteBomApi(id: string) {
  return requestClient.delete(`/api/core/bom/${id}`);
}

export async function releaseBomApi(
  id: string,
  data: {
    effective_date?: string;
    expiry_date?: string;
    supersede_others?: boolean;
  },
) {
  return requestClient.post(`/api/core/bom/${id}/release`, data);
}

export async function obsoleteBomApi(id: string, reason?: string) {
  return requestClient.post(`/api/core/bom/${id}/obsolete`, {}, { params: { reason } });
}

export async function getBomLifecycleApi(id: string) {
  return requestClient.get(`/api/core/bom/${id}/lifecycle`);
}

export async function getActiveBomsByProductApi(productId: string) {
  return requestClient.get<Bom[]>(`/api/core/bom/product/${productId}/active`);
}

export async function getWorkOrderListApi(params?: Record<string, any>) {
  const data = await requestClient.get<any>('/api/core/work-order', { params });
  return normalizeList<WorkOrder>(data);
}

export async function getWorkOrderDetailApi(id: string) {
  return requestClient.get<WorkOrder>(`/api/core/work-order/${id}`);
}

/** S53：工单列表导出 CSV（与列表同 filters） */
export async function exportWorkOrdersApi(params?: {
  number?: string;
  status?: string;
}): Promise<Blob> {
  return requestClient.get<Blob>('/api/core/work-order/export', {
    params,
    responseType: 'blob',
  });
}

export async function getNextWorkOrderNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/work-order/number/next');
}

export async function createWorkOrderApi(data: {
  number?: string;
  bom_id: string;
  routing_id?: string;
  product_id?: string;
  warehouse_id: string;
  plan_qty: number;
  plan_date?: string;
  project_id?: string;
  project_name?: string;
  source_type?: string;
  source_id?: string;
  source_number?: string;
  remark?: string;
}) {
  return requestClient.post<WorkOrder>('/api/core/work-order', data);
}

export async function releaseWorkOrderApi(id: string) {
  return requestClient.post<WorkOrder>(`/api/core/work-order/${id}/release`);
}

export async function issueWorkOrderApi(
  id: string,
  data?: {
    lines?: { material_id: string; quantity: number }[];
    issue_date?: string;
    remark?: string;
  },
) {
  return requestClient.post<WorkOrder>(`/api/core/work-order/${id}/issue`, data || {});
}

export async function createWorkOrderIssueApi(
  id: string,
  data: {
    lines?: {
      material_id: string;
      quantity: number;
      actual_material_id?: string;
      substitute_material_id?: string;
    }[];
    issue_date?: string;
    remark?: string;
    /** S54：超容差领料时绑定已批准的超领单 */
    over_issue_request_id?: string;
  },
) {
  return requestClient.post<WorkOrder>(`/api/core/work-order/${id}/issues`, data);
}

// ---------- S54：超领审批 ----------

export interface IssueLimitRow {
  material_id: string;
  material_number?: string;
  material_name?: string;
  unit_name?: string;
  planned_qty: number;
  issued_qty: number;
  /** 容差内还可领（不含超领单） */
  tol_remain: number;
  /** 所选超领单的剩余额度 */
  approved_extra: number;
  /** 输入框上限 = tol_remain + approved_extra */
  cap: number;
}

export interface OverIssueRequestLineOut {
  material_id: string;
  material_number?: string;
  material_name?: string;
  extra_qty: number;
  used_qty: number;
  remaining: number;
}

export interface OverIssueRequestOut {
  id: string;
  number: string;
  work_order_id: string;
  work_order_number?: string;
  status: string;
  status_display?: string;
  reason: string;
  approved_by?: string;
  approved_at?: string;
  reject_reason?: string;
  lines: OverIssueRequestLineOut[];
}

export interface IssueLimits {
  work_order_id: string;
  work_order_number: string;
  tolerance_pct: number;
  require_approval: boolean;
  over_issue_request_id: null | string;
  approved_requests: {
    id: string;
    number: string;
    reason: string;
    approved_by?: string;
    approved_at?: string;
    lines: OverIssueRequestLineOut[];
  }[];
  rows: IssueLimitRow[];
}

/** 领料上限（含已批超领额度）：前端输入上限的唯一来源 */
export async function getWorkOrderIssueLimitsApi(
  woId: string,
  overIssueRequestId?: string,
): Promise<IssueLimits> {
  return requestClient.get(`/api/core/work-order/${woId}/issue-limits`, {
    params: overIssueRequestId
      ? { over_issue_request_id: overIssueRequestId }
      : undefined,
  });
}

export async function getOverIssueListApi(params?: {
  work_order_id?: string;
}): Promise<OverIssueRequestOut[]> {
  return requestClient.get('/api/core/over-issue', { params });
}

export async function createOverIssueApi(data: {
  work_order_id: string;
  reason: string;
  lines: { material_id: string; extra_qty: number }[];
  remark?: string;
  submit?: boolean;
}): Promise<OverIssueRequestOut> {
  return requestClient.post('/api/core/over-issue', data);
}

export async function submitOverIssueApi(id: string) {
  return requestClient.post<OverIssueRequestOut>(`/api/core/over-issue/${id}/submit`);
}

export async function approveOverIssueApi(id: string) {
  return requestClient.post<OverIssueRequestOut>(`/api/core/over-issue/${id}/approve`);
}

export async function rejectOverIssueApi(id: string, reason?: string) {
  return requestClient.post<OverIssueRequestOut>(
    `/api/core/over-issue/${id}/reject`,
    { reason },
  );
}

export async function returnWorkOrderMaterialsApi(
  id: string,
  data: {
    lines: { material_id: string; quantity: number }[];
    issue_date?: string;
    remark?: string;
  },
) {
  return requestClient.post<WorkOrder>(`/api/core/work-order/${id}/returns`, data);
}

export async function getWorkOrderIssuesApi(id: string) {
  return requestClient.get<WorkOrderIssue[]>(`/api/core/work-order/${id}/issues`);
}

export async function getManufactureOverviewApi() {
  return requestClient.get<ManufactureOverview>('/api/core/manufacture/overview');
}

export async function getManufactureShortageListApi() {
  return requestClient.get<WorkOrderShortage[]>('/api/core/manufacture/shortage');
}

export async function getWorkOrderShortageApi(id: string) {
  return requestClient.get<WorkOrderShortage>(`/api/core/work-order/${id}/shortage`);
}

export async function completeWorkOrderApi(
  id: string,
  quantity?: number,
  incomplete_remark?: string,
) {
  return requestClient.post<WorkOrder>(`/api/core/work-order/${id}/complete`, {
    quantity,
    incomplete_remark,
  });
}

export async function closeWorkOrderApi(
  id: string,
  remark?: string,
  remaining_action: 'return' | 'scrap' | 'waive' = 'return',
) {
  return requestClient.post<WorkOrder>(`/api/core/work-order/${id}/close`, {
    remark,
    remaining_action,
  });
}

export async function cancelWorkOrderApi(id: string) {
  return requestClient.post(`/api/core/work-order/${id}/cancel`);
}

export async function reportWorkOrderOpApi(
  id: string,
  data: {
    op_id: string;
    good_qty?: number;
    scrap_qty?: number;
    labor_hours?: number;
    work_center_id?: string;
    operator_name?: string;
    report_date?: string;
    remark?: string;
  },
) {
  return requestClient.post<ShopReport>(`/api/core/work-order/${id}/report`, data);
}

export async function getWorkOrderReportsApi(id: string) {
  return requestClient.get<ShopReport[]>(`/api/core/work-order/${id}/reports`);
}

export async function voidWorkOrderReportApi(
  woId: string,
  reportId: string,
  remark?: string,
) {
  return requestClient.post<ShopReport>(
    `/api/core/work-order/${woId}/reports/${reportId}/void`,
    { remark },
  );
}

export async function transferWorkOrderOpApi(
  id: string,
  data: {
    from_op_id: string;
    to_op_id?: string;
    quantity: number;
    transfer_date?: string;
    remark?: string;
  },
) {
  return requestClient.post<OpTransfer>(`/api/core/work-order/${id}/transfer`, data);
}

export async function getWorkOrderTransfersApi(id: string) {
  return requestClient.get<OpTransfer[]>(`/api/core/work-order/${id}/transfers`);
}

export async function voidWorkOrderTransferApi(
  woId: string,
  transferId: string,
  remark?: string,
) {
  return requestClient.post<OpTransfer>(
    `/api/core/work-order/${woId}/transfers/${transferId}/void`,
    { remark },
  );
}

export async function skipWorkOrderOpApi(woId: string, opId: string, remark?: string) {
  return requestClient.post<WorkOrder>(`/api/core/work-order/${woId}/ops/${opId}/skip`, {
    remark,
  });
}

// ---------- S42：ECN 执行清单跨单看板 ----------

export interface EcnExecCategoryStat {
  category: string;
  category_display: string;
  total: number;
  pending: number;
  done: number;
  na: number;
}

export interface EcnExecHandlerChip {
  handler: string;
  handler_display: string;
  unassigned: boolean;
  pending: number;
}

export interface EcnExecOverviewRow {
  ecn_id: string;
  ecn_number: string;
  ecn_status: string;
  ecn_status_display: string;
  ecn_stage_display: string;
  product_number: null | string;
  total: number;
  pending: number;
  done: number;
  na: number;
  progress: number;
  oldest_pending_days: null | number;
  is_stale: boolean;
  /** 该 ECN 下待处理事项按处理人的分布（含未指派） */
  handlers: EcnExecHandlerChip[];
}

export interface EcnExecHandlerOption {
  username: string;
  name: string;
}

export interface EcnExecAssignResult {
  ecn_id: string;
  ecn_number: string;
  handler: string;
  updated: number;
  total: number;
  pending: number;
  done: number;
  na: number;
  is_complete: boolean;
}

/** 可被指派的候选人：有 ECN 菜单授权的启用用户 + 超管 */
export async function getEcnExecHandlersApi(): Promise<EcnExecHandlerOption[]> {
  return requestClient.get('/api/core/ecn/exec-handlers');
}

/** 整单指派：把该 ECN 下所有待处理项给一个人（handler 为空 = 退回未指派） */
export async function assignEcnExecApi(
  ecnId: string,
  handler: string,
): Promise<EcnExecAssignResult> {
  return requestClient.post(`/api/core/ecn/${ecnId}/exec-assign`, { handler });
}

export interface EcnExecHandlerStat {
  handler: string;
  handler_display: string;
  /** true 表示没有处理人——管理上最该先解决的一档 */
  unassigned: boolean;
  pending: number;
  stale: number;
  ecn_count: number;
  oldest_pending_days: number;
  share: number;
}

export interface EcnExecOverview {
  summary: {
    ecn_total: number;
    ecn_with_pending: number;
    items_total: number;
    pending: number;
    done: number;
    na: number;
    stale_ecn: number;
    stale_days: number;
    unassigned_pending: number;
  };
  by_category: EcnExecCategoryStat[];
  by_handler: EcnExecHandlerStat[];
  rows: EcnExecOverviewRow[];
}

export async function getEcnExecOverviewApi(params?: {
  only_pending?: boolean;
  stale_days?: number;
}): Promise<EcnExecOverview> {
  return requestClient.get('/api/core/ecn/exec-overview', { params });
}

/** S52：看板导出 CSV（与页面同口径） */
export async function exportEcnExecOverviewApi(params?: {
  only_pending?: boolean;
  stale_days?: number;
}): Promise<Blob> {
  return requestClient.get<Blob>('/api/core/ecn/exec-overview/export', {
    params,
    responseType: 'blob',
  });
}

export interface EcnExecItem {
  id: string;
  category: string;
  category_display: string;
  ref_number?: null | string;
  title: string;
  detail?: null | string;
  qty?: null | number;
  status: string;
  status_display: string;
  handler?: null | string;
  done_at?: null | string;
  remark?: null | string;
}

export async function getEcnExecChecklistApi(ecnId: string): Promise<{
  items: EcnExecItem[];
  progress: { total: number; pending: number; done: number; na: number; is_complete: boolean };
}> {
  return requestClient.get(`/api/core/ecn/${ecnId}/exec-checklist`);
}

export async function updateEcnExecItemApi(
  itemId: string,
  data: { handler?: string; remark?: string; status?: string },
): Promise<EcnExecItem> {
  return requestClient.put(`/api/core/ecn/exec-item/${itemId}`, data);
}

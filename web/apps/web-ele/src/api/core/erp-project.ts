import { requestClient } from '#/api/request';

export interface BusinessProject {
  id: string;
  code: string;
  name: string;
  book_id?: string;
  project_type?: string;
  project_type_display?: string;
  client_id?: string | null;
  client_name?: string | null;
  dept_id?: string | null;
  dept_name?: string | null;
  owner_id?: string | null;
  owner_name?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  status: string;
  status_display?: string;
  accounting_project_id?: string | null;
  accounting_project_code?: string | null;
  accounting_project_name?: string | null;
  budget_version?: number;
  budget_stage?: string;
  budget_stage_display?: string;
  is_archived?: boolean;
  archived_at?: string | null;
  remark?: string | null;
}

export interface ProjectDashboard {
  project_id: string;
  year?: number | null;
  phase?: string | null;
  budget_total: number;
  budget_income: number;
  budget_expenditure: number;
  budget_version?: number;
  actual_expense: number;
  actual_cost: number;
  actual_revenue: number;
  allocated_expense?: number;
  budget_variance: number;
  timesheet_hours: number;
  labor_cost: number;
  labor_posted_to_gl?: boolean;
  gross_margin: number;
  eac?: number;
  etc?: number;
  eac_formula?: string;
  milestone_count: number;
  milestone_done: number;
  progress_pct: number;
}

export interface ProjectBudgetChangeLog {
  id?: string;
  project_id?: string;
  version: number;
  action: string;
  action_display?: string;
  line_id?: string | null;
  summary: string;
  before_amount?: number | null;
  after_amount?: number | null;
  sys_create_datetime?: string;
}

export interface ProjectCloseCheck {
  blockers: string[];
  warnings: string[];
  can_close: boolean;
  open_milestone_count: number;
  budget_line_count: number;
  open_receipt_plan_count?: number;
  unpaid_sales_order_count?: number;
}

export interface ProjectCashChain {
  sales_orders: Array<Record<string, any>>;
  receipt_plans: Array<Record<string, any>>;
  receipts: Array<Record<string, any>>;
  invoices: Array<Record<string, any>>;
  revenue_confirms: Array<Record<string, any>>;
}

export interface ProjectBudgetLine {
  id?: string;
  project_id?: string;
  direction?: 'income' | 'expenditure' | string;
  direction_display?: string;
  expense_type: string;
  subject_code?: string;
  budget_amount: number;
  budget_year?: number | null;
  phase?: string | null;
  wbs_id?: string | null;
  wbs_code?: string | null;
  wbs_name?: string | null;
  remark?: string;
  sort?: number;
}

export interface ProjectReconcile {
  project_id: string;
  project_code: string;
  project_name: string;
  year: number;
  accounting_project_id?: string | null;
  mismatch_count: number;
  rows: Array<{
    category: string;
    metric: string;
    project_side?: number | null;
    gl_side?: number | null;
    diff?: number | null;
    note?: string;
  }>;
}

export interface ProjectCostBreakdown {
  project_id: string;
  project_code: string;
  project_name: string;
  year: number;
  summary: Record<string, number>;
  material: { total: number; lines: Array<Record<string, any>> };
  labor: { total: number; hours?: number; lines: Array<Record<string, any>> };
  expense: {
    total: number;
    voucher_total?: number;
    allocated?: number;
    lines: Array<Record<string, any>>;
  };
  outsourcing: {
    total: number;
    purchase_total?: number;
    voucher_total?: number;
    purchase_lines?: Array<Record<string, any>>;
    voucher_lines?: Array<Record<string, any>>;
  };
  cost_voucher_other?: {
    total: number;
    lines: Array<Record<string, any>>;
    note?: string;
  };
}

export interface ProjectResourcePerson {
  user_name: string;
  user_id?: string | null;
  total_hours: number;
  total_cost: number;
  project_count: number;
  wbs_owner_count: number;
  capacity_hours: number;
  load_pct: number;
  overload: boolean;
  projects: Array<{
    project_id: string;
    project_code: string;
    project_name: string;
    hours: number;
    cost: number;
  }>;
}

export interface ProjectResourceLoad {
  year: number;
  month?: number | null;
  range_start: string;
  range_end: string;
  capacity_hours: number;
  people: ProjectResourcePerson[];
  summary: {
    people_count: number;
    total_hours: number;
    total_cost: number;
    overload_count: number;
  };
}

export interface ProjectBudgetByWbs {
  project_id: string;
  total_income: number;
  total_expenditure: number;
  groups: Array<{
    wbs_id?: string | null;
    wbs_code?: string | null;
    wbs_name?: string;
    income: number;
    expenditure: number;
    net: number;
    line_count: number;
    lines?: Array<Record<string, any>>;
  }>;
}

export interface ProjectBudgetByElement {
  project_id: string;
  year?: number | null;
  phase?: string | null;
  total: number;
  groups: Array<{
    element: string;
    element_name: string;
    amount: number;
    line_count: number;
    type_rows?: Array<{ expense_type: string; amount: number }>;
  }>;
}

export interface ProjectCloseRequest {
  id?: string;
  project_id?: string;
  project_code?: string | null;
  project_name?: string | null;
  number?: string;
  reason?: string;
  force_close?: boolean;
  status?: string;
  status_display?: string;
  approver_name?: string | null;
  approved_at?: string | null;
  remark?: string;
}

export interface ProjectScheduleBar {
  id: string;
  kind: 'wbs' | 'milestone' | string;
  label: string;
  code?: string | null;
  name?: string | null;
  wbs_id?: string | null;
  wbs_code?: string | null;
  plan_start?: string | null;
  plan_end?: string | null;
  progress_pct?: number;
  status?: string;
  status_display?: string;
  overdue: boolean;
  days_overdue: number;
  left_pct: number;
  width_pct: number;
}

export interface ProjectSchedule {
  project_id: string;
  as_of: string;
  range_start: string;
  range_end: string;
  span_days: number;
  bar_count: number;
  overdue_count: number;
  bars: ProjectScheduleBar[];
}

export interface ProjectTimesheet {
  id?: string;
  project_id?: string;
  project_code?: string | null;
  project_name?: string | null;
  user_id?: string;
  user_name: string;
  employee_id?: string | null;
  employee_code?: string | null;
  work_date: string;
  hours: number;
  hourly_rate?: number;
  rate_source?: string;
  labor_cost?: number;
  remark?: string;
}

export interface ProjectBudgetSnapshot {
  id?: string;
  stage: string;
  stage_display?: string;
  version: number;
  budget_income: number;
  budget_expenditure: number;
  actual_revenue: number;
  actual_cost: number;
  actual_expense: number;
  labor_cost: number;
  gross_margin: number;
  remark?: string | null;
  created_at?: string | null;
  lines_json?: any[];
}

export interface ProjectFiveCalc {
  budget_stage: string;
  budget_stage_display?: string;
  budget_version: number;
  accounting: Record<string, number>;
  latest: Record<string, ProjectBudgetSnapshot | null>;
  has_settlement: boolean;
  snapshots: ProjectBudgetSnapshot[];
}

export interface ProjectRisk {
  id?: string;
  project_id?: string;
  project_code?: string | null;
  project_name?: string | null;
  wbs_id?: string | null;
  wbs_code?: string | null;
  wbs_name?: string | null;
  title: string;
  description?: string;
  level?: string;
  level_display?: string;
  probability?: number;
  impact?: number;
  score?: number;
  owner_name?: string;
  mitigation?: string;
  status?: string;
  status_display?: string;
  due_date?: string | null;
  closed_at?: string | null;
  remark?: string;
}

export interface ProjectMember {
  id?: string;
  project_id?: string;
  user_id: string;
  user_name: string;
  can_view?: boolean;
  can_budget?: boolean;
  can_cost?: boolean;
  can_close?: boolean;
  remark?: string;
}

export interface ProjectWbs {
  id?: string;
  project_id?: string;
  parent_id?: string | null;
  code: string;
  name: string;
  owner_name?: string | null;
  plan_start?: string | null;
  plan_end?: string | null;
  progress_pct?: number;
  status?: string;
  status_display?: string;
  sort?: number;
  remark?: string;
  children?: ProjectWbs[];
}

export interface ProjectMilestone {
  id?: string;
  project_id?: string;
  wbs_id?: string | null;
  wbs_code?: string | null;
  wbs_name?: string | null;
  name: string;
  plan_date?: string | null;
  progress_pct?: number;
  status?: string;
  status_display?: string;
  sort?: number;
  remark?: string;
}

export interface ProjectLinkedSalesOrder {
  id: string;
  number: string;
  order_date?: string | null;
  client_name?: string | null;
  total_amount: number;
  received_amount: number;
  status: string;
  status_display?: string;
}

export interface ProjectReceiptPlan {
  id?: string;
  project_id?: string;
  contract_id?: string | null;
  contract_number?: string | null;
  contract_name?: string | null;
  sales_order_id?: string | null;
  sales_order_number?: string | null;
  name: string;
  plan_date?: string | null;
  plan_amount: number;
  received_amount?: number;
  status?: string;
  status_display?: string;
  sort?: number;
  remark?: string;
}

export interface ProjectRevenueConfirm {
  id?: string;
  project_id?: string;
  contract_id?: string | null;
  contract_number?: string | null;
  method?: string;
  method_display?: string;
  milestone_id?: string | null;
  milestone_name?: string | null;
  confirm_date: string;
  progress_pct?: number;
  amount: number;
  contract_amount?: number;
  status?: string;
  status_display?: string;
  voucher_id?: string | null;
  remark?: string;
  auto_post?: boolean;
}

export interface ProjectAlert {
  id?: string;
  project_id?: string;
  project_code?: string;
  project_name?: string;
  alert_type: string;
  alert_type_display?: string;
  severity: string;
  severity_display?: string;
  title: string;
  message?: string;
  status: string;
  status_display?: string;
  metric_value?: number;
  created_at?: string;
}

export interface ProjectPortfolio {
  summary: {
    project_total: number;
    status_counts: Record<string, number>;
    open_alert_total: number;
    open_risk_total?: number;
    alert_by_type: Record<string, number>;
    unhealthy_count: number;
    budget_expenditure_total: number;
    spent_total: number;
    revenue_total: number;
  };
  projects: Array<{
    id: string;
    code: string;
    name: string;
    status: string;
    status_display?: string;
    progress_pct: number;
    budget_expenditure: number;
    spent: number;
    actual_revenue: number;
    gross_margin: number;
    open_alerts: number;
    open_risks?: number;
    health: number;
    client_name?: string | null;
  }>;
  alerts: ProjectAlert[];
}

export interface ProjectPortfolioTrendPoint {
  month: string;
  revenue: number;
  cost: number;
  expense: number;
}

export interface ProjectPortfolioTrend {
  year: number;
  range_start: string;
  range_end: string;
  months: ProjectPortfolioTrendPoint[];
  totals: {
    revenue: number;
    cost: number;
    expense: number;
    gross_margin: number;
  };
  budget_expenditure_total: number;
  spend_rate: number;
}

export async function getBusinessProjectsApi(params?: Record<string, any>) {
  return requestClient.get<{ items: BusinessProject[]; total?: number } | BusinessProject[]>(
    '/api/core/pm/projects',
    { params },
  );
}

export async function getProjectPortfolioApi() {
  return requestClient.get<ProjectPortfolio>('/api/core/pm/portfolio');
}

export async function getProjectPortfolioTrendApi(params?: {
  months?: number;
  year?: number;
}) {
  return requestClient.get<ProjectPortfolioTrend>(
    '/api/core/pm/portfolio/trend',
    { params },
  );
}

export async function scanProjectAlertsApi() {
  return requestClient.post<{ scanned: number; upserted: number }>('/api/core/pm/alerts/scan');
}

export async function getProjectAlertsApi(params?: { status?: string; project_id?: string }) {
  return requestClient.get<ProjectAlert[]>('/api/core/pm/alerts', { params });
}

export async function updateProjectAlertStatusApi(rowId: string, status: string) {
  return requestClient.put(`/api/core/pm/alerts/${rowId}/status`, { status });
}

export async function getBookProjectRisksApi(params?: { status?: string; level?: string }) {
  return requestClient.get<ProjectRisk[]>('/api/core/pm/risks', { params });
}

export async function getBookBudgetAdjustmentsApi(params?: { status?: string }) {
  return requestClient.get<ProjectBudgetAdjustment[]>('/api/core/pm/budget-adjustments', {
    params,
  });
}

export async function getBookContractsApi(params?: { status?: string }) {
  return requestClient.get<ProjectSalesContract[]>('/api/core/pm/contracts', { params });
}

export async function getBookTimesheetsApi(params?: {
  user_name?: string;
  date_from?: string;
  date_to?: string;
}) {
  return requestClient.get<ProjectTimesheet[]>('/api/core/pm/timesheets', { params });
}

export async function getBookCloseRequestsApi(params?: { status?: string }) {
  return requestClient.get<ProjectCloseRequest[]>('/api/core/pm/close-requests', { params });
}

export async function approveProjectCloseRequestApi(rowId: string) {
  return requestClient.post<ProjectCloseRequest>(`/api/core/pm/close-requests/${rowId}/approve`);
}

export async function rejectProjectCloseRequestApi(rowId: string, reason?: string) {
  return requestClient.post<ProjectCloseRequest>(`/api/core/pm/close-requests/${rowId}/reject`, {
    reason,
  });
}

/** 单据下拉：返回业务项目，value 用 accounting_project_id */
export async function getBusinessProjectsAllApi(status?: string) {
  return requestClient.get<BusinessProject[]>('/api/core/pm/projects/all', {
    params: status ? { status } : undefined,
  });
}

/** 单据下拉选项：value=核算项目ID，保证凭证 aux_project 兼容 */
export function mapBusinessProjectsToSelectOptions(projects: BusinessProject[]) {
  const nameById: Record<string, string> = {};
  const options = (projects || [])
    .filter((p) => p.accounting_project_id)
    .map((p) => {
      const id = String(p.accounting_project_id);
      const label = `${p.code || ''} ${p.name || ''}`.trim() || id;
      nameById[id] = p.name || label;
      return { label, value: id, id, name: label };
    });
  return { options, nameById };
}

export async function getBusinessProjectApi(id: string) {
  return requestClient.get<BusinessProject>(`/api/core/pm/projects/${id}`);
}

export async function createBusinessProjectApi(
  data: Partial<BusinessProject> & {
    code: string;
    name: string;
    auto_create_accounting?: boolean;
  },
) {
  return requestClient.post<BusinessProject>('/api/core/pm/projects', data);
}

export async function updateBusinessProjectApi(
  id: string,
  data: Partial<BusinessProject> & { force_close?: boolean },
) {
  return requestClient.put<BusinessProject>(`/api/core/pm/projects/${id}`, data);
}

export async function deleteBusinessProjectApi(id: string) {
  return requestClient.delete(`/api/core/pm/projects/${id}`);
}

export async function archiveBusinessProjectApi(id: string) {
  return requestClient.post<BusinessProject>(`/api/core/pm/projects/${id}/archive`);
}

export async function unarchiveBusinessProjectApi(id: string) {
  return requestClient.post<BusinessProject>(`/api/core/pm/projects/${id}/unarchive`);
}

export async function getProjectScheduleApi(projectId: string) {
  return requestClient.get<ProjectSchedule>(
    `/api/core/pm/projects/${projectId}/schedule`,
  );
}

export async function syncBusinessProjectsFromAccountingApi() {
  return requestClient.post<{ created: number; skipped: number }>(
    '/api/core/pm/projects/sync-from-accounting',
  );
}

export async function getProjectDashboardApi(
  id: string,
  params?: { year?: number; phase?: string },
) {
  return requestClient.get<ProjectDashboard>(`/api/core/pm/projects/${id}/dashboard`, {
    params,
  });
}

export async function getProjectCloseCheckApi(id: string) {
  return requestClient.get<ProjectCloseCheck>(`/api/core/pm/projects/${id}/close-check`);
}

export async function getProjectBudgetsApi(
  projectId: string,
  params?: { year?: number; phase?: string },
) {
  return requestClient.get<ProjectBudgetLine[]>(`/api/core/pm/projects/${projectId}/budgets`, {
    params,
  });
}

export async function getProjectBudgetsByWbsApi(
  projectId: string,
  params?: { year?: number; phase?: string },
) {
  return requestClient.get<ProjectBudgetByWbs>(
    `/api/core/pm/projects/${projectId}/budgets/by-wbs`,
    { params },
  );
}

export async function getProjectBudgetsByElementApi(
  projectId: string,
  params?: { year?: number; phase?: string },
) {
  return requestClient.get<ProjectBudgetByElement>(
    `/api/core/pm/projects/${projectId}/budgets/by-element`,
    { params },
  );
}

export async function submitProjectCloseRequestApi(
  projectId: string,
  data: { reason?: string; force_close?: boolean; remark?: string },
) {
  return requestClient.post<ProjectCloseRequest>(
    `/api/core/pm/projects/${projectId}/close-requests`,
    data,
  );
}

export async function getProjectCloseRequestsApi(projectId: string) {
  return requestClient.get<ProjectCloseRequest[]>(
    `/api/core/pm/projects/${projectId}/close-requests`,
  );
}

export async function getProjectReconcileApi(projectId: string, year?: number) {
  return requestClient.get<ProjectReconcile>(
    `/api/core/pm/projects/${projectId}/reconcile`,
    { params: year ? { year } : undefined },
  );
}

export async function exportProjectReconcileApi(projectId: string, year?: number) {
  return requestClient.get(`/api/core/pm/projects/${projectId}/reconcile/export`, {
    params: year ? { year } : undefined,
    responseType: 'blob',
  });
}

export async function getProjectCostBreakdownApi(projectId: string, year?: number) {
  return requestClient.get<ProjectCostBreakdown>(
    `/api/core/pm/projects/${projectId}/cost-breakdown`,
    { params: year ? { year } : undefined },
  );
}

export async function getProjectResourceLoadApi(params?: {
  year?: number;
  month?: number;
}) {
  return requestClient.get<ProjectResourceLoad>('/api/core/pm/resources/load', {
    params,
  });
}

export interface ProjectBudgetAdjustment {
  id?: string;
  project_id?: string;
  project_code?: string | null;
  project_name?: string | null;
  title: string;
  reason?: string;
  status?: string;
  status_display?: string;
  lines_json?: Array<Record<string, any>>;
  before_version?: number | null;
  after_version?: number | null;
  submitted_at?: string | null;
  approved_at?: string | null;
  approver_name?: string | null;
  reject_reason?: string | null;
  remark?: string;
}

export interface ProjectBudgetCompare {
  project_id: string;
  v1: Record<string, any>;
  v2: Record<string, any>;
  diffs: Array<Record<string, any>>;
  diff_count: number;
}

export interface ProjectSalesContract {
  id?: string;
  project_id?: string;
  project_code?: string | null;
  project_name?: string | null;
  number: string;
  name: string;
  client_id?: string | null;
  client_name?: string | null;
  sign_date?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  amount: number;
  tax_amount?: number;
  payment_terms?: string;
  delivery_terms?: string;
  status?: string;
  status_display?: string;
  sales_order_id?: string | null;
  sales_order_number?: string | null;
  remark?: string;
}

export async function getProjectBudgetAdjustmentsApi(projectId: string) {
  return requestClient.get<ProjectBudgetAdjustment[]>(
    `/api/core/pm/projects/${projectId}/budget-adjustments`,
  );
}

export async function createProjectBudgetAdjustmentApi(
  projectId: string,
  data: ProjectBudgetAdjustment,
) {
  return requestClient.post(`/api/core/pm/projects/${projectId}/budget-adjustments`, data);
}

export async function submitProjectBudgetAdjustmentApi(rowId: string) {
  return requestClient.post(`/api/core/pm/budget-adjustments/${rowId}/submit`);
}

export async function approveProjectBudgetAdjustmentApi(rowId: string) {
  return requestClient.post(`/api/core/pm/budget-adjustments/${rowId}/approve`);
}

export async function rejectProjectBudgetAdjustmentApi(rowId: string, reason?: string) {
  return requestClient.post(`/api/core/pm/budget-adjustments/${rowId}/reject`, {
    reason,
  });
}

export async function compareProjectBudgetVersionsApi(
  projectId: string,
  v1: number,
  v2: number,
) {
  return requestClient.get<ProjectBudgetCompare>(
    `/api/core/pm/projects/${projectId}/budget-versions/compare`,
    { params: { v1, v2 } },
  );
}

export async function getProjectContractsApi(projectId: string) {
  return requestClient.get<ProjectSalesContract[]>(
    `/api/core/pm/projects/${projectId}/contracts`,
  );
}

export async function createProjectContractApi(
  projectId: string,
  data: ProjectSalesContract,
) {
  return requestClient.post(`/api/core/pm/projects/${projectId}/contracts`, data);
}

export async function updateProjectContractApi(
  rowId: string,
  data: ProjectSalesContract,
) {
  return requestClient.put(`/api/core/pm/contracts/${rowId}`, data);
}

export async function deleteProjectContractApi(rowId: string) {
  return requestClient.delete(`/api/core/pm/contracts/${rowId}`);
}

export async function getProjectBudgetLogsApi(projectId: string) {
  return requestClient.get<ProjectBudgetChangeLog[]>(
    `/api/core/pm/projects/${projectId}/budget-logs`,
  );
}

export async function createProjectBudgetApi(projectId: string, data: ProjectBudgetLine) {
  return requestClient.post(`/api/core/pm/projects/${projectId}/budgets`, data);
}

export async function updateProjectBudgetApi(lineId: string, data: ProjectBudgetLine) {
  return requestClient.put(`/api/core/pm/budgets/${lineId}`, data);
}

export async function deleteProjectBudgetApi(lineId: string) {
  return requestClient.delete(`/api/core/pm/budgets/${lineId}`);
}

export async function getProjectTimesheetsApi(projectId: string) {
  return requestClient.get<ProjectTimesheet[]>(`/api/core/pm/projects/${projectId}/timesheets`);
}

export async function createProjectTimesheetApi(projectId: string, data: ProjectTimesheet) {
  return requestClient.post(`/api/core/pm/projects/${projectId}/timesheets`, data);
}

export async function updateProjectTimesheetApi(rowId: string, data: ProjectTimesheet) {
  return requestClient.put(`/api/core/pm/timesheets/${rowId}`, data);
}

export async function deleteProjectTimesheetApi(rowId: string) {
  return requestClient.delete(`/api/core/pm/timesheets/${rowId}`);
}

export async function getProjectFiveCalcApi(projectId: string) {
  return requestClient.get<ProjectFiveCalc>(`/api/core/pm/projects/${projectId}/five-calc`);
}

export async function setProjectBudgetStageApi(projectId: string, stage: string) {
  return requestClient.put(`/api/core/pm/projects/${projectId}/budget-stage`, { stage });
}

export async function getProjectSnapshotsApi(projectId: string) {
  return requestClient.get<ProjectBudgetSnapshot[]>(
    `/api/core/pm/projects/${projectId}/snapshots`,
  );
}

export async function createProjectSnapshotApi(
  projectId: string,
  data: { stage: string; remark?: string },
) {
  return requestClient.post(`/api/core/pm/projects/${projectId}/snapshots`, data);
}

export async function getProjectRisksApi(projectId: string) {
  return requestClient.get<ProjectRisk[]>(`/api/core/pm/projects/${projectId}/risks`);
}

export async function createProjectRiskApi(projectId: string, data: ProjectRisk) {
  return requestClient.post(`/api/core/pm/projects/${projectId}/risks`, data);
}

export async function updateProjectRiskApi(rowId: string, data: Partial<ProjectRisk> & { title: string }) {
  return requestClient.put(`/api/core/pm/risks/${rowId}`, data);
}

export async function deleteProjectRiskApi(rowId: string) {
  return requestClient.delete(`/api/core/pm/risks/${rowId}`);
}

export async function getProjectMembersApi(projectId: string) {
  return requestClient.get<ProjectMember[]>(`/api/core/pm/projects/${projectId}/members`);
}

export async function createProjectMemberApi(projectId: string, data: ProjectMember) {
  return requestClient.post(`/api/core/pm/projects/${projectId}/members`, data);
}

export async function updateProjectMemberApi(rowId: string, data: Partial<ProjectMember>) {
  return requestClient.put(`/api/core/pm/members/${rowId}`, data);
}

export async function deleteProjectMemberApi(rowId: string) {
  return requestClient.delete(`/api/core/pm/members/${rowId}`);
}

export interface ProjectWbsDependency {
  id: string;
  project_id?: string;
  predecessor_id?: string;
  predecessor_code?: string;
  predecessor_name?: string;
  successor_id?: string;
  successor_code?: string;
  successor_name?: string;
  dep_type?: string;
  lag_days?: number;
  remark?: string;
}

export async function getProjectWbsApi(projectId: string, tree = false) {
  return requestClient.get<ProjectWbs[]>(`/api/core/pm/projects/${projectId}/wbs`, {
    params: tree ? { tree: 1 } : undefined,
  });
}

export async function getProjectWbsDependenciesApi(projectId: string) {
  return requestClient.get<ProjectWbsDependency[]>(
    `/api/core/pm/projects/${projectId}/wbs/dependencies`,
  );
}

export async function createProjectWbsDependencyApi(
  projectId: string,
  data: { predecessor_id: string; successor_id: string; lag_days?: number; remark?: string },
) {
  return requestClient.post<ProjectWbsDependency>(
    `/api/core/pm/projects/${projectId}/wbs/dependencies`,
    data,
  );
}

export async function deleteProjectWbsDependencyApi(rowId: string) {
  return requestClient.delete(`/api/core/pm/wbs-dependencies/${rowId}`);
}

export async function createProjectWbsApi(projectId: string, data: ProjectWbs) {
  return requestClient.post(`/api/core/pm/projects/${projectId}/wbs`, data);
}

export async function updateProjectWbsApi(rowId: string, data: ProjectWbs) {
  return requestClient.put(`/api/core/pm/wbs/${rowId}`, data);
}

export async function deleteProjectWbsApi(rowId: string) {
  return requestClient.delete(`/api/core/pm/wbs/${rowId}`);
}

export async function getProjectMilestonesApi(projectId: string) {
  return requestClient.get<ProjectMilestone[]>(`/api/core/pm/projects/${projectId}/milestones`);
}

export async function createProjectMilestoneApi(projectId: string, data: ProjectMilestone) {
  return requestClient.post(`/api/core/pm/projects/${projectId}/milestones`, data);
}

export async function updateProjectMilestoneApi(rowId: string, data: ProjectMilestone) {
  return requestClient.put(`/api/core/pm/milestones/${rowId}`, data);
}

export async function deleteProjectMilestoneApi(rowId: string) {
  return requestClient.delete(`/api/core/pm/milestones/${rowId}`);
}

export async function getProjectLinkedSalesOrdersApi(projectId: string) {
  return requestClient.get<ProjectLinkedSalesOrder[]>(
    `/api/core/pm/projects/${projectId}/sales-orders`,
  );
}

export async function getProjectCashChainApi(projectId: string) {
  return requestClient.get<ProjectCashChain>(
    `/api/core/pm/projects/${projectId}/cash-chain`,
  );
}

export async function getProjectReceiptPlansApi(projectId: string) {
  return requestClient.get<ProjectReceiptPlan[]>(
    `/api/core/pm/projects/${projectId}/receipt-plans`,
  );
}

export async function createProjectReceiptPlanApi(
  projectId: string,
  data: ProjectReceiptPlan,
) {
  return requestClient.post(`/api/core/pm/projects/${projectId}/receipt-plans`, data);
}

export async function updateProjectReceiptPlanApi(
  rowId: string,
  data: ProjectReceiptPlan,
) {
  return requestClient.put(`/api/core/pm/receipt-plans/${rowId}`, data);
}

export async function deleteProjectReceiptPlanApi(rowId: string) {
  return requestClient.delete(`/api/core/pm/receipt-plans/${rowId}`);
}

export async function getProjectRevenueConfirmsApi(projectId: string) {
  return requestClient.get<ProjectRevenueConfirm[]>(
    `/api/core/pm/projects/${projectId}/revenue-confirms`,
  );
}

export async function createProjectRevenueConfirmApi(
  projectId: string,
  data: ProjectRevenueConfirm,
) {
  return requestClient.post(
    `/api/core/pm/projects/${projectId}/revenue-confirms`,
    data,
  );
}

export async function postProjectRevenueConfirmApi(rowId: string) {
  return requestClient.post(`/api/core/pm/revenue-confirms/${rowId}/post`);
}

export async function voidProjectRevenueConfirmApi(rowId: string) {
  return requestClient.post(`/api/core/pm/revenue-confirms/${rowId}/void`);
}

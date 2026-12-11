import { requestClient } from '#/api/request';

export interface ManufactureSetting {
  id: string;
  over_issue_tolerance_pct: number;
  require_over_issue_approval: boolean;
  default_loss_threshold_pct: number;
  kit_complete_ratio: number;
  allow_incomplete_complete: boolean;
  remark?: string | null;
}

export interface PlanParam {
  id: string;
  number: string;
  name: string;
  goods_id?: string | null;
  goods_number?: string | null;
  goods_name?: string | null;
  category_id?: string | null;
  category_name?: string | null;
  lot_size: number;
  lead_time_days: number;
  safety_stock: number;
  scrap_rate: number;
  is_active: boolean;
  remark?: string | null;
}

export interface Factory {
  id: string;
  number: string;
  name: string;
  is_active: boolean;
  remark?: string | null;
}

export interface StandardCost {
  id: string;
  goods_id: string;
  goods_number?: string | null;
  goods_name?: string | null;
  material_cost: number;
  labor_cost: number;
  overhead_cost: number;
  unit_cost: number;
  effective_date: string;
  is_active: boolean;
  remark?: string | null;
}

export interface StandardCostReval {
  id: string;
  number: string;
  reval_date: string;
  goods_id: string;
  goods_number?: string | null;
  goods_name?: string | null;
  old_unit_cost: number;
  new_unit_cost: number;
  inventory_qty: number;
  variance_amount: number;
  status: string;
  status_display?: string;
  voucher_id?: string | null;
  remark?: string | null;
}

export interface AtpCtpResult {
  product_id: string;
  promised_date: string;
  mode: 'ATP' | 'CTP' | string;
  basis: Record<string, unknown>;
  message: string;
}

export async function getManufactureSettingApi() {
  return requestClient.get<ManufactureSetting>('/api/core/manufacture/setting');
}

export async function updateManufactureSettingApi(
  data: Partial<ManufactureSetting>,
) {
  return requestClient.put<ManufactureSetting>(
    '/api/core/manufacture/setting',
    data,
  );
}

export async function getPlanParamListApi(params?: {
  goods_id?: string;
  category_id?: string;
}) {
  return requestClient.get<PlanParam[]>('/api/core/plan-param', { params });
}

export async function createPlanParamApi(data: {
  number?: string;
  name: string;
  goods_id?: string;
  category_id?: string;
  lot_size?: number;
  lead_time_days?: number;
  safety_stock?: number;
  scrap_rate?: number;
  is_active?: boolean;
  remark?: string;
}) {
  return requestClient.post<PlanParam>('/api/core/plan-param', data);
}

export async function updatePlanParamApi(
  id: string,
  data: Parameters<typeof createPlanParamApi>[0],
) {
  return requestClient.put<PlanParam>(`/api/core/plan-param/${id}`, data);
}

export async function deletePlanParamApi(id: string) {
  return requestClient.delete(`/api/core/plan-param/${id}`);
}

export async function getWipCompleteReportApi(params?: {
  product_id?: string;
  project_id?: string;
  work_center_id?: string;
  start_date?: string;
  end_date?: string;
  status?: string;
}) {
  return requestClient.get<any[]>('/api/core/manufacture/report/wip-complete', {
    params,
  });
}

export async function getEfficiencyYieldReportApi(params?: {
  work_center_id?: string;
}) {
  return requestClient.get('/api/core/manufacture/report/efficiency-yield', {
    params,
  });
}

export async function getCostAnalysisReportApi(params?: {
  product_id?: string;
  limit?: number;
}) {
  return requestClient.get('/api/core/manufacture/report/cost-analysis', {
    params,
  });
}

export async function getCostVarianceReportApi(params?: {
  product_id?: string;
  limit?: number;
}) {
  return requestClient.get('/api/core/manufacture/report/cost-variance', {
    params,
  });
}

export async function getBomCostRollupApi(params: {
  product_id: string;
  quantity?: number;
}) {
  return requestClient.get('/api/core/manufacture/report/bom-cost-rollup', {
    params,
  });
}

export async function getFactoryListApi() {
  return requestClient.get<Factory[]>('/api/core/factory');
}

export async function createFactoryApi(data: {
  number?: string;
  name: string;
  is_active?: boolean;
  remark?: string;
}) {
  return requestClient.post<Factory>('/api/core/factory', data);
}

export async function updateFactoryApi(
  id: string,
  data: { number?: string; name: string; is_active?: boolean; remark?: string },
) {
  return requestClient.put<Factory>(`/api/core/factory/${id}`, data);
}

export async function deleteFactoryApi(id: string) {
  return requestClient.delete(`/api/core/factory/${id}`);
}

export async function queryAtpCtpApi(data: {
  product_id: string;
  quantity: number;
  as_of?: string;
}) {
  return requestClient.post<AtpCtpResult>('/api/core/manufacture/atp-ctp', data);
}

export async function getStandardCostListApi(params?: {
  goods_id?: string;
  active_only?: boolean;
}) {
  return requestClient.get<StandardCost[]>('/api/core/standard-cost', {
    params,
  });
}

export async function upsertStandardCostApi(data: {
  goods_id: string;
  material_cost?: number;
  labor_cost?: number;
  overhead_cost?: number;
  effective_date?: string;
  remark?: string;
}) {
  return requestClient.post<StandardCost>('/api/core/standard-cost', data);
}

export async function getStandardCostRevalListApi() {
  return requestClient.get<StandardCostReval[]>(
    '/api/core/standard-cost-reval',
  );
}

export async function createStandardCostRevalApi(data: {
  goods_id: string;
  new_unit_cost: number;
  reval_date?: string;
  remark?: string;
}) {
  return requestClient.post<StandardCostReval>(
    '/api/core/standard-cost-reval',
    data,
  );
}

export async function postStandardCostRevalApi(id: string) {
  return requestClient.post<StandardCostReval>(
    `/api/core/standard-cost-reval/${id}/post`,
  );
}

export async function createOpSubcontractApi(data: {
  work_order_id: string;
  work_order_op_id: string;
  supplier_id: string;
  process_unit_price?: number;
  due_date?: string;
  remark?: string;
}) {
  return requestClient.post('/api/core/subcontract/op', data);
}

export async function changeWorkOrderApi(
  woId: string,
  data: {
    plan_qty?: number;
    plan_date?: string;
    project_id?: string;
    project_name?: string;
    remark?: string;
  },
) {
  return requestClient.post(`/api/core/work-order/${woId}/change`, data);
}

export async function getWorkOrderChangeLogsApi(woId: string) {
  return requestClient.get(`/api/core/work-order/${woId}/change-logs`);
}

export async function postOverloadHintsApi(params?: {
  start_date?: string;
  end_date?: string;
  work_center_id?: string;
}) {
  return requestClient.post('/api/core/schedule/overload-hints', null, {
    params,
  });
}

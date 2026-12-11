import { requestClient } from '#/api/request';

export interface DemandSource {
  id: string;
  number: string;
  source_type: string;
  source_type_display?: string;
  product_id: string;
  product_number?: string;
  product_name?: string;
  quantity: number;
  due_date: string;
  warehouse_id?: string | null;
  source_number?: string | null;
  status: string;
  status_display?: string;
  remark?: string | null;
}

export interface MpsLine {
  id?: string;
  product_id: string;
  product_number?: string;
  product_name?: string;
  period_start: string;
  period_end: string;
  quantity: number;
  is_locked?: boolean;
  remark?: string | null;
}

export interface MpsPlan {
  id: string;
  number: string;
  name: string;
  period_type: string;
  start_date: string;
  end_date: string;
  is_active: boolean;
  remark?: string | null;
  lines?: MpsLine[];
}

export interface MrpSuggestion {
  id: string;
  suggest_type: string;
  suggest_type_display?: string;
  product_id: string;
  product_number?: string;
  product_name?: string;
  quantity: number;
  due_date?: string;
  start_date?: string;
  gross_qty: number;
  on_hand_qty: number;
  supply_qty: number;
  net_qty: number;
  level: number;
  status: string;
  status_display?: string;
  released_doc_number?: string | null;
  source_sales_order_number?: string | null;
}

export interface MrpException {
  id: string;
  product_number?: string;
  product_name?: string;
  severity: string;
  action: string;
  action_display?: string;
  message: string;
  due_date?: string;
  quantity: number;
  status: string;
}

export interface MrpRun {
  id: string;
  number: string;
  run_type: string;
  run_type_display?: string;
  status: string;
  run_date?: string;
  is_simulate: boolean;
  demand_count: number;
  suggestion_count: number;
  exception_count: number;
  sales_order_number?: string | null;
  remark?: string | null;
  suggestions?: MrpSuggestion[];
  exceptions?: MrpException[];
}

export async function getDemandSourceListApi() {
  return requestClient.get<DemandSource[]>('/api/core/demand-source');
}

export async function createDemandSourceApi(data: Partial<DemandSource>) {
  return requestClient.post<DemandSource>('/api/core/demand-source', data);
}

export async function syncSalesDemandApi() {
  return requestClient.post<{ message: string }>('/api/core/demand-source/sync-sales');
}

export async function deleteDemandSourceApi(id: string) {
  return requestClient.delete(`/api/core/demand-source/${id}`);
}

export async function getMpsListApi() {
  return requestClient.get<MpsPlan[]>('/api/core/mps');
}

export async function createMpsApi(data: {
  name: string;
  period_type?: string;
  start_date: string;
  end_date: string;
  lines: MpsLine[];
  remark?: string;
}) {
  return requestClient.post<MpsPlan>('/api/core/mps', data);
}

export async function toggleMpsLockApi(planId: string, lineId: string, locked: boolean) {
  return requestClient.post(`/api/core/mps/${planId}/lines/${lineId}/lock`, null, {
    params: { locked },
  });
}

export async function getMrpRunListApi() {
  return requestClient.get<MrpRun[]>('/api/core/mrp/runs');
}

export async function getMrpRunDetailApi(id: string) {
  return requestClient.get<MrpRun>(`/api/core/mrp/runs/${id}`);
}

export async function runMrpApi(data: {
  run_type?: string;
  horizon_start?: string;
  horizon_end?: string;
  mps_plan_id?: string;
  sales_order_id?: string;
  is_simulate?: boolean;
  sync_so?: boolean;
  remark?: string;
}) {
  return requestClient.post<MrpRun>('/api/core/mrp/run', data);
}

export async function releaseMrpSuggestionsApi(data: {
  suggestion_ids: string[];
  warehouse_id?: string;
}) {
  return requestClient.post('/api/core/mrp/release', data);
}

export async function handleMrpExceptionsApi(data: {
  exception_ids: string[];
  status?: string;
}) {
  return requestClient.post('/api/core/mrp/exceptions/handle', data);
}

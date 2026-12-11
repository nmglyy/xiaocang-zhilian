import { requestClient } from '#/api/request';

function normalizeList<T>(data: any): T[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

export interface LaborRate {
  id: string;
  number: string;
  name: string;
  rate_type: 'labor' | 'overhead' | string;
  rate_type_display?: string;
  work_center_id?: string | null;
  work_center_name?: string | null;
  hourly_rate: number;
  is_active: boolean;
  remark?: string | null;
}

export interface EquivalentFactor {
  id: string;
  number: string;
  name: string;
  material_pct: number;
  conversion_pct: number;
  is_default: boolean;
  is_active: boolean;
  remark?: string | null;
}

export interface CostAllocLine {
  id?: string;
  work_order_id: string;
  work_order_number?: string;
  work_center_id?: string | null;
  work_center_name?: string | null;
  basis_value?: number;
  hours: number;
  rate: number;
  amount: number;
}

export interface CostAlloc {
  id: string;
  number: string;
  alloc_date?: string;
  cost_type: string;
  cost_type_display?: string;
  basis: string;
  basis_display?: string;
  status: string;
  status_display?: string;
  pool_amount: number;
  total_amount: number;
  period_start?: string | null;
  period_end?: string | null;
  voucher_id?: string | null;
  voucher_number?: string | null;
  remark?: string | null;
  lines?: CostAllocLine[];
}

export interface CostCard {
  work_order_id: string;
  work_order_number: string;
  product_id?: string;
  product_number?: string;
  product_name?: string;
  status?: string;
  status_display?: string;
  material_cost: number;
  labor_cost: number;
  overhead_cost: number;
  total_cost: number;
  cost_share?: Record<string, number>;
  equivalent?: Record<string, number>;
  equivalent_factor?: {
    id: string;
    name: string;
    material_pct: number;
    conversion_pct: number;
  } | null;
  issues?: any[];
  reports?: any[];
  alloc_lines?: any[];
  vouchers?: any[];
}

export async function getLaborRateListApi() {
  return requestClient.get<LaborRate[]>('/api/core/labor-rate');
}

export async function createLaborRateApi(data: Partial<LaborRate>) {
  return requestClient.post<LaborRate>('/api/core/labor-rate', data);
}

export async function updateLaborRateApi(id: string, data: Partial<LaborRate>) {
  return requestClient.put<LaborRate>(`/api/core/labor-rate/${id}`, data);
}

export async function deleteLaborRateApi(id: string) {
  return requestClient.delete(`/api/core/labor-rate/${id}`);
}

export async function getEquivalentFactorListApi() {
  return requestClient.get<EquivalentFactor[]>('/api/core/equivalent-factor');
}

export async function createEquivalentFactorApi(data: Partial<EquivalentFactor>) {
  return requestClient.post<EquivalentFactor>('/api/core/equivalent-factor', data);
}

export async function updateEquivalentFactorApi(id: string, data: Partial<EquivalentFactor>) {
  return requestClient.put<EquivalentFactor>(`/api/core/equivalent-factor/${id}`, data);
}

export async function deleteEquivalentFactorApi(id: string) {
  return requestClient.delete(`/api/core/equivalent-factor/${id}`);
}

export async function previewCostAllocApi(data: {
  cost_type: string;
  basis?: string;
  pool_amount?: number;
  work_order_ids: string[];
  period_start?: string;
  period_end?: string;
}) {
  return requestClient.post<CostAllocLine[]>('/api/core/cost-alloc/preview', data);
}

export async function getCostAllocListApi() {
  const data = await requestClient.get<any>('/api/core/cost-alloc');
  return normalizeList<CostAlloc>(data);
}

export async function createCostAllocApi(data: {
  cost_type: string;
  basis?: string;
  alloc_date?: string;
  pool_amount?: number;
  work_order_ids: string[];
  period_start?: string;
  period_end?: string;
  remark?: string;
  auto_post?: boolean;
}) {
  return requestClient.post<CostAlloc>('/api/core/cost-alloc', data);
}

export async function voidCostAllocApi(id: string, remark?: string) {
  return requestClient.post<CostAlloc>(`/api/core/cost-alloc/${id}/void`, null, {
    params: { remark },
  });
}

export async function getWorkOrderCostCardApi(id: string) {
  return requestClient.get<CostCard>(`/api/core/work-order/${id}/cost-card`);
}

import { requestClient } from '#/api/request';

export interface QcOrder {
  id: string;
  number: string;
  qc_type: string;
  qc_type_display?: string;
  scheme: string;
  scheme_display?: string;
  sample_qty: number;
  inspect_qty: number;
  pass_qty: number;
  fail_qty: number;
  product_id: string;
  product_number?: string;
  product_name?: string;
  supplier_id?: string | null;
  supplier_name?: string | null;
  work_order_id?: string | null;
  work_order_number?: string | null;
  batch_no?: string | null;
  status: string;
  status_display?: string;
  judgment: string;
  judgment_display?: string;
  defect_code?: string | null;
  defect_reason?: string | null;
  inspect_date?: string | null;
  judge_date?: string | null;
  remark?: string | null;
}

export interface QcGateConfig {
  id: string;
  block_complete_on_fail: boolean;
  require_ipqc_before_report: boolean;
  require_fqc_before_complete: boolean;
  remark?: string | null;
}

export interface DefectStatRow {
  group_id: string;
  group_number?: string;
  group_name?: string;
  order_count: number;
  inspect_qty: number;
  fail_qty: number;
  defect_rate: number;
}

export async function getQcListApi(params?: {
  qc_type?: string;
  status?: string;
  work_order_id?: string;
}) {
  return requestClient.get<QcOrder[]>('/api/core/qc', { params });
}

export async function createQcApi(data: {
  qc_type: string;
  product_id: string;
  inspect_qty: number;
  scheme?: string;
  sample_qty?: number;
  supplier_id?: string;
  work_order_id?: string;
  batch_no?: string;
  remark?: string;
}) {
  return requestClient.post<QcOrder>('/api/core/qc', data);
}

export async function judgeQcApi(
  id: string,
  data: {
    judgment: string;
    pass_qty?: number;
    fail_qty?: number;
    defect_code?: string;
    defect_reason?: string;
    remark?: string;
  },
) {
  return requestClient.post<QcOrder>(`/api/core/qc/${id}/judge`, data);
}

export async function cancelQcApi(id: string) {
  return requestClient.post(`/api/core/qc/${id}/cancel`);
}

export async function getQcGateApi() {
  return requestClient.get<QcGateConfig>('/api/core/qc/gate-config');
}

export async function updateQcGateApi(data: Partial<QcGateConfig>) {
  return requestClient.put<QcGateConfig>('/api/core/qc/gate-config', data);
}

export async function getDefectStatsApi(params?: {
  group_by?: string;
  qc_type?: string;
}) {
  return requestClient.get<DefectStatRow[]>('/api/core/qc/defect-stats', { params });
}

export async function traceQcApi(params: {
  batch_no?: string;
  work_order_id?: string;
  work_order_number?: string;
  supplier_id?: string;
}) {
  return requestClient.get('/api/core/qc/trace', { params });
}

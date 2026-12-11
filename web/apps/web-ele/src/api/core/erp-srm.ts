import { requestClient } from '#/api/request';

/**
 * S27 供应商协同：分级、合作状态（冻结/拉黑）
 */
export interface SrmSupplier {
  id: string;
  number: string;
  name: string;
  grade?: null | string;
  grade_updated_at?: null | string;
  category?: null | string;
  coop_status: string;
  coop_status_updated_at?: null | string;
  settle_method?: null | string;
  is_active: boolean;
  contact?: null | string;
}

export interface SrmSupplierListParams {
  page?: number;
  size?: number;
  grade?: string;
  coop_status?: string;
  category?: string;
  name?: string;
}

export async function getSrmSupplierListApi(
  params?: SrmSupplierListParams,
): Promise<{ items: SrmSupplier[]; total: number }> {
  return requestClient.get('/api/core/supplier', { params });
}

export async function setSupplierGradeApi(supplierId: string, grade: string) {
  return requestClient.post<SrmSupplier>(
    `/api/core/srm/supplier/${supplierId}/grade`,
    { grade },
  );
}

export async function setSupplierCoopStatusApi(
  supplierId: string,
  coopStatus: string,
) {
  return requestClient.post<SrmSupplier>(
    `/api/core/srm/supplier/${supplierId}/coop-status`,
    { coop_status: coopStatus },
  );
}

// ==================== S28 RFQ 询比价 ====================

export interface RfqLine {
  id?: string;
  goods_id: string;
  unit_id: string;
  quantity: number;
  due_date?: null | string;
  mrp_suggestion_id?: null | string;
  remark?: null | string;
}

export interface RfqQuote {
  id: string;
  supplier_id: string;
  supplier_name?: string;
  supplier_grade?: null | string;
  price: string;
  tax_rate: string;
  lead_time_days?: null | number;
  selected: boolean;
  score?: number;
}

export interface RfqDetail {
  id: string;
  number: string;
  name?: null | string;
  status: string;
  status_display?: string;
  order_date: string;
  expected_date?: null | string;
  converted_po_number?: null | string;
  remark?: null | string;
  lines: (RfqLine & { goods_name?: string; quotes: RfqQuote[] })[];
}

export interface RfqCreateInput {
  name?: string;
  expected_date?: string;
  remark?: string;
  lines: RfqLine[];
}

export async function createRfqApi(data: RfqCreateInput) {
  return requestClient.post<{ id: string; number: string }>('/api/core/srm/rfq', data);
}

export async function getRfqListApi(params?: {
  page?: number;
  size?: number;
  status?: string;
  number?: string;
}): Promise<{ items: RfqDetail[]; total: number }> {
  return requestClient.get('/api/core/srm/rfq', { params });
}

export async function getRfqDetailApi(rfqId: string): Promise<RfqDetail> {
  return requestClient.get(`/api/core/srm/rfq/${rfqId}`);
}

export async function sendRfqApi(rfqId: string) {
  return requestClient.post(`/api/core/srm/rfq/${rfqId}/send`, {});
}

export async function recordRfqQuoteApi(
  rfqId: string,
  data: {
    line_id: string;
    supplier_id: string;
    price: string;
    tax_rate?: number;
    lead_time_days?: null | number;
    remark?: string;
  },
) {
  return requestClient.post(`/api/core/srm/rfq/${rfqId}/quote`, data);
}

export async function compareRfqQuotesApi(rfqId: string): Promise<{
  lines: { line_id: string; goods_id: string; quantity: string; quotes: RfqQuote[] }[];
  weights: { price: number; lead: number; grade: number };
}> {
  return requestClient.get(`/api/core/srm/rfq/${rfqId}/compare`);
}

export async function convertRfqApi(
  rfqId: string,
  data: { warehouse_id: string; selections: { line_id: string; supplier_id: string }[] },
) {
  return requestClient.post<{ po_numbers: string[]; rfq_number: string }>(
    `/api/core/srm/rfq/${rfqId}/convert`,
    data,
  );
}

export async function closeRfqApi(rfqId: string) {
  return requestClient.post(`/api/core/srm/rfq/${rfqId}/close`, {});
}

export async function voidRfqApi(rfqId: string) {
  return requestClient.post(`/api/core/srm/rfq/${rfqId}/void`, {});
}

// ==================== S29 供应商绩效 ====================

export interface ScoreCard {
  period_start: string;
  period_end: string;
  on_time_rate: string;
  qualified_rate: string;
  return_rate: string;
  score: string;
  suggested_grade: null | string;
  receipt_count: number;
  iqc_qty: string;
  return_qty: string;
  computed_at: null | string;
}

export interface ScoreRankRow {
  supplier_id: string;
  supplier_number: string;
  supplier_name: string;
  grade: null | string;
  on_time_rate: string;
  qualified_rate: string;
  return_rate: string;
  score: string;
  suggested_grade: null | string;
}

export async function refreshSupplierScoresApi(data: {
  period?: string;
  supplier_ids?: string[];
}) {
  return requestClient.post<{ period: string; refreshed: number }>(
    '/api/core/srm/score/refresh',
    data,
  );
}

export async function applySuggestedGradesApi(data: {
  period?: string;
  supplier_ids?: string[];
  only_if_changed?: boolean;
}) {
  return requestClient.post<{
    period: string;
    applied_count: number;
    applied: any[];
    skipped: any[];
  }>('/api/core/srm/score/apply-grade', data);
}

export async function getScoreRankingApi(params?: { period?: string; limit?: number }): Promise<{
  items: ScoreRankRow[];
}> {
  return requestClient.get('/api/core/srm/score/ranking', { params });
}

export async function getSupplierScoreApi(
  supplierId: string,
  months = 3,
): Promise<{ cards: ScoreCard[]; latest_detail: any; supplier: any }> {
  return requestClient.get(`/api/core/srm/supplier/${supplierId}/score`, {
    params: { months },
  });
}

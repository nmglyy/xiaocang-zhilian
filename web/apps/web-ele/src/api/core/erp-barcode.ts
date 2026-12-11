import { requestClient } from '#/api/request';
import type { WorkOrder } from '#/api/core/erp-manufacture';

export interface BarcodeRule {
  id: string;
  number: string;
  name: string;
  object_type: string;
  object_type_display?: string;
  prefix: string;
  pattern: string;
  is_active: boolean;
  is_default: boolean;
  remark?: string | null;
}

export interface WorkOrderBarcode {
  id: string;
  code: string;
  object_type: string;
  object_type_display?: string;
  work_order_id?: string;
  work_order_number?: string;
  work_order_op_id?: string | null;
  op_seq?: number | null;
  op_name?: string | null;
  print_count: number;
  last_printed_at?: string | null;
  is_active: boolean;
}

export interface ScanIssueLine {
  material_id: string;
  material_number?: string;
  material_name?: string;
  material_barcode?: string | null;
  unit_id?: string;
  unit_name?: string;
  planned_qty: number;
  issued_qty: number;
  remain_qty: number;
  suggest_qty: number;
  quantity?: number;
}

export interface ScanIssuePreview {
  work_order_id: string;
  work_order_number: string;
  status: string;
  status_display?: string;
  product_id?: string;
  product_number?: string;
  product_name?: string;
  warehouse_id?: string;
  can_issue: boolean;
  lines: ScanIssueLine[];
}

export async function getBarcodeRuleListApi() {
  return requestClient.get<BarcodeRule[]>('/api/core/barcode-rule');
}

export async function createBarcodeRuleApi(data: Partial<BarcodeRule>) {
  return requestClient.post<BarcodeRule>('/api/core/barcode-rule', data);
}

export async function updateBarcodeRuleApi(id: string, data: Partial<BarcodeRule>) {
  return requestClient.put<BarcodeRule>(`/api/core/barcode-rule/${id}`, data);
}

export async function deleteBarcodeRuleApi(id: string) {
  return requestClient.delete(`/api/core/barcode-rule/${id}`);
}

export async function generateWorkOrderBarcodesApi(woId: string, force = false) {
  return requestClient.post<WorkOrderBarcode[]>(
    `/api/core/work-order/${woId}/barcodes/generate`,
    null,
    { params: { force } },
  );
}

export async function getWorkOrderBarcodesApi(woId: string) {
  return requestClient.get<WorkOrderBarcode[]>(`/api/core/work-order/${woId}/barcodes`);
}

export async function printBarcodesApi(barcodeIds: string[]) {
  return requestClient.post<{ printed: number }>('/api/core/barcode/print', {
    barcode_ids: barcodeIds,
  });
}

export async function resolveBarcodeApi(code: string) {
  return requestClient.post<Record<string, any>>('/api/core/barcode/resolve', { code });
}

export async function getScanIssuePreviewApi(woId: string) {
  return requestClient.get<ScanIssuePreview>(
    `/api/core/work-order/${woId}/scan-issue-preview`,
  );
}

export async function matchScanMaterialApi(woId: string, materialCode: string) {
  return requestClient.post<ScanIssueLine>(
    `/api/core/work-order/${woId}/scan-issue/match`,
    { material_code: materialCode },
  );
}

export async function confirmScanIssueApi(
  woId: string,
  data: {
    lines: { material_id: string; quantity: number; actual_material_id?: string }[];
    issue_date?: string;
    remark?: string;
  },
) {
  return requestClient.post<WorkOrder>(`/api/core/work-order/${woId}/scan-issue`, data);
}

export interface ScanReportOp {
  op_id: string;
  op_seq: number;
  op_name?: string;
  op_status?: string;
  work_center_name?: string;
  remain_qty: number;
  suggest_good_qty: number;
  can_report: boolean;
  good_qty?: number;
  scrap_qty?: number;
  labor_hours?: number;
}

export interface ScanReportPreview {
  work_order_id: string;
  work_order_number: string;
  status: string;
  status_display?: string;
  product_number?: string;
  product_name?: string;
  plan_qty?: number;
  can_report: boolean;
  ops: ScanReportOp[];
}

export interface BatchBarcode {
  id: string;
  code: string;
  batch_id: string;
  batch_number?: string;
  goods_id: string;
  goods_number?: string;
  goods_name?: string;
  warehouse_id: string;
  print_count: number;
  last_printed_at?: string | null;
  is_active: boolean;
}

export async function getScanReportPreviewApi(woId: string, opId?: string) {
  return requestClient.get<ScanReportPreview>(
    `/api/core/work-order/${woId}/scan-report-preview`,
    { params: opId ? { op_id: opId } : undefined },
  );
}

export async function confirmScanReportApi(
  woId: string,
  data: {
    op_id: string;
    good_qty?: number;
    scrap_qty?: number;
    labor_hours?: number;
    operator_name?: string;
    remark?: string;
  },
) {
  return requestClient.post(`/api/core/work-order/${woId}/scan-report`, data);
}

export async function generateBatchBarcodeApi(batchId: string, force = false) {
  return requestClient.post<BatchBarcode>(
    `/api/core/batch/${batchId}/barcodes/generate`,
    null,
    { params: { force } },
  );
}

export async function listBatchBarcodesApi(params?: {
  goods_id?: string;
  warehouse_id?: string;
}) {
  return requestClient.get<BatchBarcode[]>('/api/core/batch-barcode', { params });
}

export async function printBatchBarcodesApi(barcodeIds: string[]) {
  return requestClient.post<{ printed: number }>('/api/core/batch-barcode/print', {
    barcode_ids: barcodeIds,
  });
}

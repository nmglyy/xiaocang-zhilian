import type { PaginatedResponse } from './user';

import { requestClient } from '#/api/request';

export interface TaxInvoiceItem {
  id?: string;
  goods_name: string;
  goods_id?: string;
  spec?: string;
  unit_name?: string;
  quantity: number;
  price: number;
  amount: number;
  tax_rate: number;
  tax_amount: number;
  remark?: string;
}

export interface TaxInvoiceAttachment {
  id?: string;
  file: string;
  name: string;
  file_ext?: string;
  mime_type?: string;
  sort?: number;
}

export interface TaxInvoice {
  id: string;
  number: string;
  direction: 'output' | 'input';
  direction_display?: string;
  invoice_type: string;
  invoice_type_display?: string;
  invoice_code?: string;
  invoice_no: string;
  invoice_date: string;
  status: string;
  status_display?: string;
  buyer_name: string;
  buyer_tax_no?: string;
  seller_name: string;
  seller_tax_no?: string;
  client_id?: string;
  supplier_id?: string;
  sales_out_id?: string;
  purchase_in_id?: string;
  project_id?: string | null;
  project_name?: string | null;
  amount: number;
  tax_amount: number;
  total_amount: number;
  tax_rate: number;
  match_status?: string;
  match_diff_amount?: number;
  deductible?: boolean;
  certify_period?: string;
  certify_voucher_id?: string;
  remark?: string;
  items?: TaxInvoiceItem[];
  attachments?: TaxInvoiceAttachment[];
}

export interface TaxInvoiceInput {
  direction: 'output' | 'input';
  invoice_type?: string;
  invoice_code?: string;
  invoice_no: string;
  invoice_date: string;
  buyer_name: string;
  buyer_tax_no?: string;
  seller_name: string;
  seller_tax_no?: string;
  client_id?: string;
  supplier_id?: string;
  sales_out_id?: string;
  purchase_in_id?: string;
  project_id?: string;
  project_name?: string;
  amount?: number;
  tax_amount?: number;
  total_amount?: number;
  tax_rate?: number;
  remark?: string;
  items?: TaxInvoiceItem[];
  attachment_ids?: string[];
}

export interface InvoiceOcrResult {
  file_id: string;
  file_name?: string;
  engine: string;
  raw_text: string;
  lines: string[];
  fields: Record<string, any>;
}

export function getTaxInvoiceListApi(params?: Record<string, any>) {
  return requestClient.get<PaginatedResponse<TaxInvoice>>('/api/core/tax-invoice', {
    params,
  });
}

export function getTaxInvoiceDetailApi(id: string) {
  return requestClient.get<TaxInvoice>(`/api/core/tax-invoice/${id}`);
}

export function createTaxInvoiceApi(data: TaxInvoiceInput) {
  return requestClient.post<TaxInvoice>('/api/core/tax-invoice', data);
}

export function updateTaxInvoiceApi(id: string, data: TaxInvoiceInput) {
  return requestClient.put<TaxInvoice>(`/api/core/tax-invoice/${id}`, data);
}

export function updateTaxInvoiceStatusApi(id: string, status: string, remark?: string) {
  return requestClient.put(`/api/core/tax-invoice/${id}/status`, { status, remark });
}

export function deleteTaxInvoiceApi(id: string) {
  return requestClient.delete(`/api/core/tax-invoice/${id}`);
}

export function recognizeTaxInvoiceOcrApi(fileId: string) {
  return requestClient.post<InvoiceOcrResult>('/api/core/tax-invoice/ocr/recognize', {
    file_id: fileId,
  });
}

export function matchTaxInvoiceApi(id: string, force = false) {
  return requestClient.post(`/api/core/tax-invoice/${id}/match`, { force });
}

export function certifyTaxInvoiceApi(id: string, certifyPeriod: string) {
  return requestClient.post<TaxInvoice>(`/api/core/tax-invoice/${id}/certify`, {
    certify_period: certifyPeriod,
  });
}

export function getVatSummaryApi(period: string) {
  return requestClient.get<Record<string, any>>('/api/core/tax-invoice/summary', {
    params: { period },
  });
}

export function getTaxInvoicesByDocApi(params: {
  purchase_in_id?: string;
  sales_out_id?: string;
}) {
  return requestClient.get<TaxInvoice[]>('/api/core/tax-invoice/by-doc', { params });
}

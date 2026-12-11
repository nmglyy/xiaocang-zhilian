import { requestClient } from '#/api/request';

/**
 * 往来核销记录（FIN-P1-01）
 */
export interface WriteOffRecord {
  id: string;
  number: string;
  direction: 'payable' | 'receivable';
  client_id?: null | string;
  supplier_id?: null | string;
  client_name?: null | string;
  supplier_name?: null | string;
  writeoff_date: string;
  amount: number;
  receipt_id?: null | string;
  payment_id?: null | string;
  target_type: string;
  target_type_display?: null | string;
  target_id: string;
  target_number?: null | string;
  status: 'confirmed' | 'reversed';
  status_display?: null | string;
  operator?: null | string;
  remark?: null | string;
}

/**
 * 未结清单据
 */
export interface UnsettledRow {
  target_type: string;
  target_id: string;
  target_number: string;
  doc_date?: null | string;
  total_amount: number;
  settled_amount: number;
  open_amount: number;
}

export interface WriteOffQuery {
  direction?: string;
  client_id?: string;
  supplier_id?: string;
  target_type?: string;
  target_id?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
}

export async function getWriteOffsApi(params?: WriteOffQuery) {
  return requestClient.get<WriteOffRecord[]>('/api/core/finance/writeoff', {
    params,
  });
}

export async function getUnsettledDocumentsApi(params: {
  client_id?: string;
  direction: string;
  supplier_id?: string;
}) {
  return requestClient.get<UnsettledRow[]>(
    '/api/core/finance/writeoff/unsettled',
    {
      params,
    },
  );
}

/** 自动核销必须指定资金来源单，且仅消耗该单入池的预收/预付余额。 */
export async function autoWriteOffApi(
  data: {
    amount: number;
    client_id?: string;
    direction: string;
    supplier_id?: string;
    writeoff_date: string;
  } & (
    | { receipt_id: string; payment_id?: never }
    | { payment_id: string; receipt_id?: never }
  ),
) {
  return requestClient.post<{
    applied_amount: number;
    direction: string;
    remaining_amount: number;
    request_amount: number;
    writeoffs: Array<{
      amount: number;
      id: string;
      number: string;
      target_number: string;
      target_type: string;
    }>;
  }>('/api/core/finance/writeoff/auto', data);
}

export async function previewAutoWriteOffApi(data: {
  direction: string;
  amount: number;
  client_id?: string;
  supplier_id?: string;
}) {
  return requestClient.post<{
    plan: Array<{
      target_type: string;
      target_id: string;
      target_number: string;
      amount: number;
      open_amount: number;
    }>;
    applied_amount: number;
    remaining_amount: number;
  }>('/api/core/finance/writeoff/auto/preview', data);
}

export async function applyAdvanceApi(data: {
  direction: 'receivable' | 'payable';
  apply_date: string;
  client_id?: string;
  supplier_id?: string;
  advance_id?: string;
  applications: Array<{
    target_type: string;
    target_id: string;
    amount: number;
  }>;
}) {
  return requestClient.post('/api/core/finance/advance/apply', data);
}

export async function getAdvancesApi(params: {
  direction: string;
  client_id?: string;
  supplier_id?: string;
}) {
  return requestClient.get<any[]>('/api/core/finance/advance', { params });
}

export async function downloadStatementApi(params: {
  direction: string;
  partner_id: string;
}) {
  return requestClient.get<Blob>('/api/core/finance/statement/export', {
    params,
    responseType: 'blob',
  });
}

export function triggerBlobDownload(blob: Blob, filename: string) {
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  window.URL.revokeObjectURL(url);
}

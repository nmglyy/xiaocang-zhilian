import { requestClient } from '#/api/request';

export interface ReturnRefund {
  id: string;
  number: string;
  refund_type: 'customer' | 'supplier';
  sales_return_id?: string | null;
  purchase_return_id?: string | null;
  account_id: string;
  refund_date: string;
  amount: number;
  status: 'draft' | 'completed' | 'cancelled';
  voucher_id?: string | null;
  remark?: string | null;
}

export interface ReturnRefundCreateInput {
  account_id: string;
  refund_date: string;
  amount: number;
  remark?: string;
}

export function getSalesReturnRefundsApi(returnId: string) {
  return requestClient.get<ReturnRefund[]>(`/api/core/sales-return/${returnId}/refunds`);
}

export function createSalesReturnRefundApi(returnId: string, data: ReturnRefundCreateInput) {
  return requestClient.post<ReturnRefund>(`/api/core/sales-return/${returnId}/refunds`, data);
}

export function getPurchaseReturnRefundsApi(returnId: string) {
  return requestClient.get<ReturnRefund[]>(`/api/core/purchase-return/${returnId}/refunds`);
}

export function createPurchaseReturnRefundApi(returnId: string, data: ReturnRefundCreateInput) {
  return requestClient.post<ReturnRefund>(`/api/core/purchase-return/${returnId}/refunds`, data);
}

export function updateReturnRefundStatusApi(refundId: string, status: 'completed' | 'cancelled') {
  return requestClient.put(`/api/core/refunds/${refundId}/status`, { status });
}

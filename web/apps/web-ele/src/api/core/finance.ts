import { requestClient } from '#/api/request';
import { normalizeStatusUpdatePayload } from './common';
import type { StatusUpdatePayload } from './common';

/**
 * 付款单明细
 */
export interface PaymentItem {
  id?: string;
  purchase_order_id?: string;
  purchase_order_number?: string;
  purchase_in_id?: string;
  purchase_in_number?: string;
  /** purchase_in | opening | advance */
  settle_type?: string;
  amount: number;
  remark?: string;
}

/**
 * 付款单
 */
export interface Payment {
  id: string;
  number: string;
  supplier_id: string;
  supplier_name?: string;
  account_id: string;
  account_name?: string;
  charge_item_id?: string;
  charge_item_name?: string;
  project_id?: string;
  project_name?: string;
  payment_date: string;
  total_amount: number;
  paid_amount: number;
  status: string;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  items?: PaymentItem[];
}

export interface PaymentCreateInput {
  number: string;
  supplier_id: string;
  account_id: string;
  charge_item_id?: string;
  project_id?: string;
  project_name?: string;
  payment_date: string;
  remark?: string;
  items: PaymentItem[];
}

export interface PaymentUpdateInput extends Partial<PaymentCreateInput> {}

export interface PaymentListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  supplier_id?: string;
  account_id?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
}

/**
 * 收款单明细
 */
export interface ReceiptItem {
  id?: string;
  sales_order_id?: string;
  sales_order_number?: string;
  sales_out_id?: string;
  sales_out_number?: string;
  /** sales_out | opening | advance */
  settle_type?: string;
  amount: number;
  remark?: string;
}

/**
 * 收款单
 */
export interface Receipt {
  id: string;
  number: string;
  client_id: string;
  client_name?: string;
  account_id: string;
  account_name?: string;
  charge_item_id?: string;
  charge_item_name?: string;
  project_id?: string;
  project_name?: string;
  receipt_date: string;
  total_amount: number;
  received_amount: number;
  status: string;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  items?: ReceiptItem[];
}

export interface ReceiptCreateInput {
  number: string;
  client_id: string;
  account_id: string;
  charge_item_id?: string;
  project_id?: string;
  project_name?: string;
  receipt_date: string;
  remark?: string;
  items: ReceiptItem[];
}

export interface ReceiptUpdateInput extends Partial<ReceiptCreateInput> {}

export interface ReceiptListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  client_id?: string;
  account_id?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
}

/**
 * 收支记录
 */
export interface Charge {
  id: string;
  number: string;
  type: 'income' | 'expenditure';
  account_id: string;
  account_name?: string;
  charge_item_id: string;
  charge_item_name?: string;
  charge_date: string;
  amount: number;
  dept_id?: string;
  dept_name?: string;
  project_id?: string;
  project_name?: string;
  status: string;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
}

export interface ChargeCreateInput {
  number: string;
  type: 'income' | 'expenditure';
  account_id: string;
  charge_item_id: string;
  charge_date: string;
  amount: number;
  dept_id?: string;
  project_id?: string;
  project_name?: string;
  remark?: string;
}

export interface ChargeUpdateInput extends Partial<ChargeCreateInput> {}

export interface ChargeListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  type?: string;
  account_id?: string;
  charge_item_id?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
}

/**
 * 账户转账
 */
export interface AccountTransfer {
  id: string;
  number: string;
  out_account_id: string;
  out_account_name?: string;
  in_account_id: string;
  in_account_name?: string;
  transfer_amount: number;
  service_charge: number;
  transfer_date: string;
  remark?: string;
  sys_create_datetime?: string;
}

export interface AccountTransferCreateInput {
  number: string;
  out_account_id: string;
  in_account_id: string;
  transfer_amount: number;
  service_charge?: number;
  transfer_date: string;
  remark?: string;
}

export interface AccountTransferListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  out_account_id?: string;
  in_account_id?: string;
  start_date?: string;
  end_date?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
}

export interface ReceivablePayableItem {
  partner_id: string;
  partner_number?: string;
  partner_name: string;
  initial_arrears_amount: number;
  opening_open_amount?: number;
  total_business_amount: number;
  total_paid_amount: number;
  document_open_amount?: number;
  advance_amount?: number;
  arrears_amount: number;
  has_arrears: boolean;
  overdue_count?: number;
}

export interface OpenItem {
  item_type: string;
  item_id: string;
  partner_id?: string;
  partner_number?: string;
  partner_name?: string;
  number?: string;
  biz_date?: string | null;
  original_amount: number;
  settled_amount: number;
  open_amount: number;
  age_days?: number | null;
  is_advance?: boolean;
}

// ============ 付款单 API ============

/**
 * 获取付款单编号
 */
export async function getPaymentNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/payment/number');
}

/**
 * 创建付款单
 */
export async function createPaymentApi(data: PaymentCreateInput) {
  return requestClient.post<Payment>('/api/core/payment', data);
}

/**
 * 获取付款单列表
 */
export async function getPaymentListApi(params?: PaymentListParams) {
  return requestClient.get<PaginatedResponse<Payment>>('/api/core/payment', { params });
}

/**
 * 获取付款单详情
 */
export async function getPaymentDetailApi(paymentId: string) {
  return requestClient.get<Payment>(`/api/core/payment/${paymentId}`);
}

/**
 * 更新付款单
 */
export async function updatePaymentApi(paymentId: string, data: PaymentUpdateInput) {
  return requestClient.put<Payment>(`/api/core/payment/${paymentId}`, data);
}

/**
 * 删除付款单
 */
export async function deletePaymentApi(paymentId: string) {
  return requestClient.delete<Payment>(`/api/core/payment/${paymentId}`);
}

/**
 * 更新付款单状态
 */
export async function updatePaymentStatusApi(
  paymentId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/payment/${paymentId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

// ============ 收款单 API ============

/**
 * 获取收款单编号
 */
export async function getReceiptNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/receipt/number');
}

/**
 * 创建收款单
 */
export async function createReceiptApi(data: ReceiptCreateInput) {
  return requestClient.post<Receipt>('/api/core/receipt', data);
}

/**
 * 获取收款单列表
 */
export async function getReceiptListApi(params?: ReceiptListParams) {
  return requestClient.get<PaginatedResponse<Receipt>>('/api/core/receipt', { params });
}

/**
 * 获取收款单详情
 */
export async function getReceiptDetailApi(receiptId: string) {
  return requestClient.get<Receipt>(`/api/core/receipt/${receiptId}`);
}

/**
 * 更新收款单
 */
export async function updateReceiptApi(receiptId: string, data: ReceiptUpdateInput) {
  return requestClient.put<Receipt>(`/api/core/receipt/${receiptId}`, data);
}

/**
 * 删除收款单
 */
export async function deleteReceiptApi(receiptId: string) {
  return requestClient.delete<Receipt>(`/api/core/receipt/${receiptId}`);
}

/**
 * 更新收款单状态
 */
export async function updateReceiptStatusApi(
  receiptId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/receipt/${receiptId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

// ============ 收支记录 API ============

/**
 * 获取收支记录编号
 */
export async function getChargeNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/charge/number');
}

/**
 * 创建收支记录
 */
export async function createChargeApi(data: ChargeCreateInput) {
  return requestClient.post<Charge>('/api/core/charge', data);
}

/**
 * 获取收支记录列表
 */
export async function getChargeListApi(params?: ChargeListParams) {
  return requestClient.get<PaginatedResponse<Charge>>('/api/core/charge', { params });
}

/**
 * 获取收支记录详情
 */
export async function getChargeDetailApi(chargeId: string) {
  return requestClient.get<Charge>(`/api/core/charge/${chargeId}`);
}

/**
 * 更新收支记录
 */
export async function updateChargeApi(chargeId: string, data: ChargeUpdateInput) {
  return requestClient.put<Charge>(`/api/core/charge/${chargeId}`, data);
}

/**
 * 删除收支记录
 */
export async function deleteChargeApi(chargeId: string) {
  return requestClient.delete<Charge>(`/api/core/charge/${chargeId}`);
}

/**
 * 更新收支记录状态
 */
export async function updateChargeStatusApi(
  chargeId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/charge/${chargeId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

// ============ 账户转账 API ============

/**
 * 获取账户转账编号
 */
export async function getAccountTransferNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/account-transfer/number');
}

/**
 * 创建账户转账
 */
export async function createAccountTransferApi(data: AccountTransferCreateInput) {
  return requestClient.post<AccountTransfer>('/api/core/account-transfer', data);
}

/**
 * 获取账户转账列表
 */
export async function getAccountTransferListApi(params?: AccountTransferListParams) {
  return requestClient.get<PaginatedResponse<AccountTransfer>>('/api/core/account-transfer', { params });
}

/**
 * 获取账户转账详情
 */
export async function getAccountTransferDetailApi(transferId: string) {
  return requestClient.get<AccountTransfer>(`/api/core/account-transfer/${transferId}`);
}

/**
 * 删除账户转账
 */
export async function deleteAccountTransferApi(transferId: string) {
  return requestClient.delete<AccountTransfer>(`/api/core/account-transfer/${transferId}`);
}

// ============ 应收应付 API ============

/**
 * 获取客户应收账款
 */
export async function getClientReceivableApi(clientId?: string) {
  return requestClient.get<ReceivablePayableItem[]>('/api/core/finance/client-receivable', {
    params: { client_id: clientId },
  });
}

/**
 * 获取供应商应付账款
 */
export async function getSupplierPayableApi(supplierId?: string) {
  return requestClient.get<ReceivablePayableItem[]>('/api/core/finance/supplier-payable', {
    params: { supplier_id: supplierId },
  });
}

/** 往来未结明细 */
export async function getOpenItemsApi(params: {
  direction: 'receivable' | 'payable';
  client_id?: string;
  supplier_id?: string;
  include_advance?: boolean;
}) {
  return requestClient.get<OpenItem[]>('/api/core/finance/open-items', { params });
}

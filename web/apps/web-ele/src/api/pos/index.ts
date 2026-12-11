/**
 * POS API
 */

import { requestClient } from '#/api/request';

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}

export interface PosStore {
  id: string;
  code: string;
  name: string;
  logo?: string;
  phone?: string;
  address?: string;
  currency: string;
  is_active: boolean;
  warehouse_id?: string;
  user_ids?: string[];
  warehouse_name?: string;
  cash_account_id?: string;
  cash_account_name?: string;
  wechat_account_id?: string;
  wechat_account_name?: string;
  alipay_account_id?: string;
  alipay_account_name?: string;
  recharge_enabled: boolean;
  recharge_min_amount: number;
  recharge_suggested_amounts: number[];
  recharge_bonus_rules: any[];
  sys_create_datetime?: string;
  sys_update_datetime?: string;
}

export interface PosStoreCreateInput {
  code: string;
  name: string;
  logo?: string;
  phone?: string;
  address?: string;
  currency?: string;
  is_active?: boolean;
  warehouse_id?: string;
  user_ids?: string[];
  cash_account_id?: string;
  wechat_account_id?: string;
  alipay_account_id?: string;
  recharge_enabled?: boolean;
  recharge_min_amount?: number;
  recharge_suggested_amounts?: number[];
  recharge_bonus_rules?: any[];
}

export interface PosStoreUpdateInput extends Partial<PosStoreCreateInput> {}

export interface PosStoreListParams {
  page?: number;
  pageSize?: number;
  code?: string;
  name?: string;
  is_active?: boolean;
  phone?: string;
}

export interface PosOrderItem {
  id: string;
  goods_id?: string;
  goods_number?: string;
  goods_name: string;
  goods_spec: string;
  unit_name: string;
  quantity: number;
  unit_price: number;
  total_amount: number;
  discount_rate: number;
  discount_amount: number;
  remark?: string;
}

export interface PosPaymentSimple {
  id: string;
  payment_method: string;
  payment_method_display: string;
  payment_amount: number;
  payment_status: string;
  payment_status_display: string;
  transaction_id?: string;
  payment_time: string;
  remark?: string;
}

export interface PosRefundSimple {
  id: string;
  refund_number: string;
  refund_amount: number;
  refund_status: string;
  refund_status_display: string;
  refund_time: string;
  refund_reason: string;
  refunded_by_name?: string;
  remark?: string;
}

export interface PosOrder {
  id: string;
  number: string;
  order_type: string;
  order_type_display: string;
  order_status: string;
  order_status_display: string;
  client_id?: string;
  client_name?: string;
  cashier_id?: string;
  cashier_name?: string;
  warehouse_id?: string;
  warehouse_name?: string;
  coupon_name?: string;
  total_amount: number;
  received_amount: number;
  discount_amount: number;
  points_deducted: number;
  points_earned: number;
  payment_amount: number;
  refunded_amount: number;
  item_count: number;
  payment_methods?: string;
  remark?: string;
  order_date: string;
  sys_create_datetime?: string;
  items?: PosOrderItem[];
  payments?: PosPaymentSimple[];
  refunds?: PosRefundSimple[];
}

export interface PosOrderListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  client_id?: string;
  cashier_id?: string;
  warehouse_id?: string;
  order_status?: string;
  order_type?: string;
}

export interface PosRefund {
  id: string;
  refund_number: string;
  refund_reason: string;
  refund_amount: number;
  refund_status: string;
  refund_status_display: string;
  refund_time: string;
  order_id: string;
  order_number: string;
  client_id?: string;
  client_name?: string;
  cashier_name?: string;
  refunded_by_id?: string;
  refunded_by_name?: string;
  order_total_amount: number;
  remark?: string;
  items?: PosOrderItem[];
}

export interface PosRefundListParams {
  page?: number;
  pageSize?: number;
  refund_number?: string;
  order_number?: string;
  client_id?: string;
  refunded_by_id?: string;
  refund_status?: string;
}

export interface PosPayment {
  id: string;
  pos_order_id: string;
  order_number: string;
  client_id?: string;
  client_name?: string;
  cashier_id?: string;
  cashier_name?: string;
  payment_method: string;
  payment_method_display: string;
  payment_amount: number;
  payment_status: string;
  payment_status_display: string;
  transaction_id?: string;
  payment_time: string;
  order_total_amount: number;
  remark?: string;
}

export interface PosPaymentListParams {
  page?: number;
  pageSize?: number;
  order_number?: string;
  client_id?: string;
  cashier_id?: string;
  payment_method?: string;
  payment_status?: string;
  transaction_id?: string;
}

export async function createPosStoreApi(data: PosStoreCreateInput) {
  return requestClient.post<PosStore>('/api/pos/pos-store', data);
}

export async function getPosStoreListApi(params?: PosStoreListParams) {
  return requestClient.get<PaginatedResponse<PosStore>>('/api/pos/pos-store', {
    params,
  });
}

export async function getPosStoreDetailApi(storeId: string) {
  return requestClient.get<PosStore>(`/api/pos/pos-store/${storeId}`);
}

export async function updatePosStoreApi(
  storeId: string,
  data: PosStoreUpdateInput,
) {
  return requestClient.put<PosStore>(`/api/pos/pos-store/${storeId}`, data);
}

export async function deletePosStoreApi(storeId: string) {
  return requestClient.delete<PosStore>(`/api/pos/pos-store/${storeId}`);
}

export async function getAllPosStoreApi() {
  return requestClient.get<PosStore[]>('/api/pos/pos-store-options');
}

export async function getAllPosStoresApi() {
  return requestClient.get<PosStore[]>('/api/pos/pos-stores/all');
}

export async function getPosOrderListApi(params?: PosOrderListParams) {
  return requestClient.get<PaginatedResponse<PosOrder>>('/api/pos/pos-order', {
    params,
  });
}

export async function getPosOrderDetailApi(orderId: string) {
  return requestClient.get<PosOrder>(`/api/pos/pos-order/${orderId}`);
}

export async function getPosRefundListApi(params?: PosRefundListParams) {
  return requestClient.get<PaginatedResponse<PosRefund>>('/api/pos/pos-refund', {
    params,
  });
}

export async function getPosRefundDetailApi(refundId: string) {
  return requestClient.get<PosRefund>(`/api/pos/pos-refund/${refundId}`);
}

export async function getPosPaymentListApi(params?: PosPaymentListParams) {
  return requestClient.get<PaginatedResponse<PosPayment>>('/api/pos/pos-payment', {
    params,
  });
}

export async function getPosPaymentDetailApi(paymentId: string) {
  return requestClient.get<PosPayment>(`/api/pos/pos-payment/${paymentId}`);
}

export interface DayClosePreview {
  biz_date: string;
  cashier_id: string;
  shift_id?: string | null;
  shift_started_at?: string | null;
  opening_cash: number;
  total_orders: number;
  total_revenue: number;
  cash_revenue: number;
  non_cash_revenue: number;
  refund_amount: number;
  refund_count: number;
  expected_cash: number;
  by_method: Array<{ payment_method: string; amount: number; count: number }>;
}

export interface DayCloseRecord {
  id: string;
  cashier_id?: string | null;
  cashier_name?: string | null;
  start_time?: string | null;
  end_time?: string | null;
  opening_cash: number;
  closing_cash: number;
  expected_cash: number;
  cash_diff?: number | null;
  total_orders: number;
  total_revenue: number;
  cash_revenue: number;
  non_cash_revenue: number;
  remark?: string | null;
  status: string;
}

export async function getDayClosePreviewApi(params?: {
  biz_date?: string;
  cashier_id?: string;
}) {
  return requestClient.get<DayClosePreview>('/api/pos/day-close/preview', { params });
}

export async function openDayCloseApi(data: { opening_cash?: number; remark?: string }) {
  return requestClient.post<{
    shift_id: string;
    start_time?: string;
    opening_cash: number;
  }>('/api/pos/day-close/open', data);
}

export async function closeDayCloseApi(data: {
  closing_cash: number;
  remark?: string;
  biz_date?: string;
}) {
  return requestClient.post('/api/pos/day-close/close', data);
}

export async function getDayCloseRecordsApi(limit = 30) {
  return requestClient.get<DayCloseRecord[]>('/api/pos/day-close/records', {
    params: { limit },
  });
}
export interface PosLevelPointsRule {
  level: string;
  label: string;
  ratio: number;
}

export interface PosSystemConfig {
  id: string;
  code: string;
  name: string;
  enable_member_discount: boolean;
  enable_coupon: boolean;
  enable_points: boolean;
  enable_refund: boolean;
  default_tax_rate: number;
  enable_inventory_check: boolean;
  amount_per_point: number;
  deduction_amount_per_point: number;
  points_rounding_rule: string;
  enable_level_points_ratio: boolean;
  level_points_rules: PosLevelPointsRule[];
  require_auth_price_change: boolean;
  price_change_auth_min_diff: number;
  require_auth_large_refund: boolean;
  large_refund_auth_amount: number;
  walk_in_client_id?: string | null;
  walk_in_client_name?: string | null;
}

export interface PosSystemConfigUpdateInput {
  name: string;
  enable_member_discount: boolean;
  enable_coupon: boolean;
  enable_points: boolean;
  enable_refund: boolean;
  default_tax_rate: number;
  enable_inventory_check: boolean;
  amount_per_point: number;
  deduction_amount_per_point: number;
  points_rounding_rule: string;
  enable_level_points_ratio: boolean;
  level_points_rules: PosLevelPointsRule[];
  require_auth_price_change: boolean;
  price_change_auth_min_diff: number;
  require_auth_large_refund: boolean;
  large_refund_auth_amount: number;
  walk_in_client_id?: string | null;
}

export interface PosCoupon {
  id: string;
  name: string;
  coupon_type: string;
  coupon_type_display?: string;
  discount_value: number;
  min_amount: number;
  client_id?: string | null;
  client_name?: string | null;
  start_date: string;
  end_date: string;
  usage_count: number;
  max_usage: number;
  is_active: boolean;
  is_valid?: boolean;
  status_display?: string;
  sys_create_datetime?: string;
}

export interface PosCouponCreateInput {
  name: string;
  coupon_type: string;
  discount_value: number;
  min_amount?: number;
  client_id?: string | null;
  start_date: string;
  end_date: string;
  max_usage?: number;
  is_active?: boolean;
}

export interface PosCouponUpdateInput extends Partial<PosCouponCreateInput> {}

export interface PosCouponListParams {
  page?: number;
  pageSize?: number;
  name?: string;
  client_id?: string;
  coupon_type?: string;
  is_active?: boolean;
  status?: string;
}

export interface PosCouponBatchIssueInput {
  name: string;
  coupon_type: string;
  discount_value: number;
  min_amount?: number;
  client_ids: string[];
  start_date: string;
  end_date: string;
  max_usage?: number;
  is_active?: boolean;
}

export async function getPosSystemConfigApi() {
  return requestClient.get<PosSystemConfig>('/api/pos/pos-config');
}

export async function updatePosSystemConfigApi(data: PosSystemConfigUpdateInput) {
  return requestClient.put<PosSystemConfig>('/api/pos/pos-config', data);
}

export async function getPosCouponListApi(params?: PosCouponListParams) {
  return requestClient.get<PaginatedResponse<PosCoupon>>('/api/pos/pos-coupon', {
    params,
  });
}

export async function getPosCouponDetailApi(couponId: string) {
  return requestClient.get<PosCoupon>(`/api/pos/pos-coupon/${couponId}`);
}

export async function createPosCouponApi(data: PosCouponCreateInput) {
  return requestClient.post<PosCoupon>('/api/pos/pos-coupon', data);
}

export async function updatePosCouponApi(couponId: string, data: PosCouponUpdateInput) {
  return requestClient.put<PosCoupon>(`/api/pos/pos-coupon/${couponId}`, data);
}

export async function deletePosCouponApi(couponId: string) {
  return requestClient.delete<PosCoupon>(`/api/pos/pos-coupon/${couponId}`);
}

export async function batchIssuePosCouponApi(data: PosCouponBatchIssueInput) {
  return requestClient.post<{ count: number; ids: string[] }>(
    '/api/pos/pos-coupon/batch-issue',
    data,
  );
}

/** 团购套餐 → 商品映射 */
export interface PosGrouponDealMap {
  id: string;
  channel: 'meituan' | 'douyin' | string;
  deal_id: string;
  deal_title?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  quantity: number;
  is_active: boolean;
  remark?: string;
  created_at?: string;
}

export interface PosGrouponDealMapInput {
  channel: string;
  deal_id: string;
  goods_id: string;
  quantity?: number;
  deal_title?: string;
  remark?: string;
  is_active?: boolean;
}

export async function getGrouponDealMapListApi(params?: {
  channel?: string;
  page?: number;
  limit?: number;
}) {
  return requestClient.get<{
    list: PosGrouponDealMap[];
    count: number;
    page: number;
    limit: number;
  }>('/api/pos/groupon/deal-map', { params });
}

export async function createGrouponDealMapApi(data: PosGrouponDealMapInput) {
  return requestClient.post<PosGrouponDealMap>('/api/pos/groupon/deal-map', data);
}

export async function updateGrouponDealMapApi(
  mapId: string,
  data: PosGrouponDealMapInput,
) {
  return requestClient.put<PosGrouponDealMap>(
    `/api/pos/groupon/deal-map/${mapId}`,
    data,
  );
}

export async function deleteGrouponDealMapApi(mapId: string) {
  return requestClient.delete(`/api/pos/groupon/deal-map/${mapId}`);
}


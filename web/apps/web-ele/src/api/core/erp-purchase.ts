import { requestClient } from '#/api/request';
import { normalizeStatusUpdatePayload } from './common';
import type { StatusUpdatePayload } from './common';



/**
 * 采购订单项类型定义
 */
export interface PurchaseOrderItem {
  id?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_spec?: string;
  goods_specification?: string;
  unit_id?: string;
  unit_name?: string;
  quantity?: number;
  price?: number;
  purchase_quantity: number;
  purchase_price: number;
  discount_rate?: number;
  discount_amount?: number;
  tax_rate?: number;
  tax_profile_id?: string;
  tax_profile_name?: string;
  price_includes_tax?: boolean;
  tax_amount?: number;
  total_amount?: number;
  remark?: string;
}

/**
 * 采购单编号响应类型
 */
export interface PurchaseOrderNumberResponse {
  number: string;
}

/**
 * 采购订单类型定义
 */
export interface PurchaseOrder {
  id: string;
  number: string;
  supplier_id: string;
  supplier_name?: string;
  warehouse_id: string;
  warehouse_name?: string;
  handler?: string;
  dept_id?: string;
  dept_name?: string;
  project_id?: string;
  project_name?: string;
  handle_time?: string;
  order_date?: string;
  other_amount?: number;
  total_amount?: number;
  paid_amount?: number;
  status: string;
  remark?: string;
  in_status?: 'none' | 'partial' | 'full' | string;
  in_status_label?: string;
  return_status?: 'none' | 'partial' | 'full' | string;
  return_status_label?: string;
  ordered_quantity?: number;
  received_quantity?: number;
  returned_quantity?: number;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  items?: PurchaseOrderItem[];
}

/**
 * 采购订单创建输入
 */
export interface PurchaseOrderCreateInput {
  number: string;
  supplier_id: string;
  warehouse_id: string;
  handler?: string;
  dept_id?: string;
  project_id?: string;
  project_name?: string;
  handle_time?: string;
  order_date?: string;
  other_amount?: number;
  remark?: string;
  items: PurchaseOrderItem[];
}

/**
 * 采购订单更新输入
 */
export interface PurchaseOrderUpdateInput extends Partial<PurchaseOrderCreateInput> {}

/**
 * 采购订单列表查询参数
 */
export interface PurchaseOrderListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  supplier_id?: string;
  warehouse_id?: string;
  status?: string;
  handler?: string;
  start_date?: string;
  end_date?: string;
}

/**
 * 采购入库项类型定义
 */
export interface PurchaseInItem {
  id?: string;
  purchase_order_item_id?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_spec?: string;
  goods_specification?: string;
  unit_id?: string;
  unit_name?: string;
  batch_id?: string;
  batch_number?: string;
  supplier_batch_no?: string;
  production_date?: string;
  expiration_date?: string;
  quantity: number;
  price: number;
  discount_rate?: number;
  discount_amount?: number;
  tax_rate?: number;
  tax_profile_id?: string;
  tax_profile_name?: string;
  price_includes_tax?: boolean;
  tax_amount?: number;
  total_amount?: number;
  remark?: string;
}

/**
 * 采购入库单类型定义
 */
export interface PurchaseIn {
  id: string;
  number: string;
  supplier_id: string;
  supplier_name?: string;
  warehouse_id: string;
  warehouse_name?: string;
  purchase_order_id?: string;
  purchase_order_number?: string;
  dept_id?: string;
  dept_name?: string;
  project_id?: string;
  project_name?: string;
  in_date: string;
  handler?: string;
  other_amount?: number;
  total_amount?: number;
  paid_amount?: number;
  status: string;
  remark?: string;
  items_count?: number;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  items?: PurchaseInItem[];
}

/**
 * 采购入库单创建输入
 */
export interface PurchaseInCreateInput {
  number: string;
  supplier_id: string;
  warehouse_id: string;
  purchase_order_id?: string;
  dept_id?: string;
  project_id?: string;
  project_name?: string;
  in_date: string;
  handler?: string;
  other_amount?: number;
  remark?: string;
  items: PurchaseInItem[];
}

/**
 * 采购入库单更新输入
 */
export interface PurchaseInUpdateInput extends Partial<PurchaseInCreateInput> {}

/**
 * 采购入库单列表查询参数
 */
export interface PurchaseInListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  supplier_id?: string;
  warehouse_id?: string;
  purchase_order_id?: string;
  status?: string;
  handler?: string;
  in_date_start?: string;
  in_date_end?: string;
}

/**
 * 采购退货项类型定义
 */
export interface PurchaseReturnItem {
  id?: string;
  purchase_in_item_id?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_spec?: string;
  goods_specification?: string;
  unit_id?: string;
  unit_name?: string;
  batch_id?: string;
  batch_number?: string;
  quantity: number;
  price: number;
  discount_rate?: number;
  discount_amount?: number;
  tax_rate?: number;
  tax_profile_id?: string;
  tax_profile_name?: string;
  price_includes_tax?: boolean;
  tax_amount?: number;
  total_amount?: number;
  remark?: string;
}

/**
 * 采购退货单类型定义
 */
export interface PurchaseReturn {
  id: string;
  number: string;
  supplier_id: string;
  supplier_name?: string;
  warehouse_id: string;
  warehouse_name?: string;
  purchase_in_id?: string;
  purchase_in_number?: string;
  project_id?: string;
  project_name?: string;
  return_date: string;
  handler?: string;
  other_amount?: number;
  total_amount?: number;
  refund_amount?: number;
  status: string;
  remark?: string;
  items_count?: number;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  items?: PurchaseReturnItem[];
}

/**
 * 采购退货单创建输入
 */
export interface PurchaseReturnCreateInput {
  number: string;
  supplier_id: string;
  warehouse_id: string;
  purchase_in_id?: string;
  project_id?: string;
  project_name?: string;
  return_date: string;
  handler?: string;
  other_amount?: number;
  remark?: string;
  items: PurchaseReturnItem[];
}

/**
 * 采购退货单更新输入
 */
export interface PurchaseReturnUpdateInput extends Partial<PurchaseReturnCreateInput> {}

/**
 * 采购退货单列表查询参数
 */
export interface PurchaseReturnListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  supplier_id?: string;
  warehouse_id?: string;
  purchase_in_id?: string;
  status?: string;
  handler?: string;
  return_date_start?: string;
  return_date_end?: string;
}

/**
 * 采购账户结算项
 */
export interface PurchaseAccountItem {
  account_id: string;
  account_name?: string;
  payment_amount: number;
  remark?: string;
}

/**
 * 分页响应类型
 */
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}



// ============ 采购订单API ============

/**
 * 获取采购订单编号
 */
export async function getPurchaseOrderNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/purchase-order/number');
}


/**
 * 创建采购订单
 */
export async function createPurchaseOrderApi(data: PurchaseOrderCreateInput) {
  return requestClient.post<PurchaseOrder>('/api/core/purchase-order', data);
}

/**
 * 获取采购订单列表（分页）
 */
export async function getPurchaseOrderListApi(params?: PurchaseOrderListParams) {
  return requestClient.get<PaginatedResponse<PurchaseOrder>>('/api/core/purchase-order', {
    params,
  });
}

/**
 * 获取采购订单详情
 */
export async function getPurchaseOrderDetailApi(orderId: string) {
  return requestClient.get<PurchaseOrder>(`/api/core/purchase-order/${orderId}`);
}

export interface PurchaseOrderFulfillmentItem {
  purchase_order_item_id: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_specification?: string;
  unit_id?: string;
  unit_name?: string;
  ordered_quantity: number;
  received_quantity: number;
  returned_quantity?: number;
  remaining_quantity: number;
  price?: number;
  discount_rate?: number;
  tax_rate?: number;
  tax_profile_id?: string;
  tax_profile_name?: string;
  price_includes_tax?: boolean;
  remark?: string;
}

export interface PurchaseOrderFulfillment {
  purchase_order_id: string;
  number: string;
  supplier_id?: string;
  warehouse_id?: string;
  status: string;
  fully_received: boolean;
  any_received: boolean;
  fully_returned?: boolean;
  any_returned?: boolean;
  in_status?: 'none' | 'partial' | 'full' | string;
  in_status_label?: string;
  return_status?: 'none' | 'partial' | 'full' | string;
  return_status_label?: string;
  ordered_quantity?: number;
  received_quantity?: number;
  returned_quantity?: number;
  items: PurchaseOrderFulfillmentItem[];
}

/**
 * 获取采购订单履约进度（已入/可入数量）
 */
export async function getPurchaseOrderFulfillmentApi(
  orderId: string,
  params?: { exclude_purchase_in_id?: string },
) {
  return requestClient.get<PurchaseOrderFulfillment>(
    `/api/core/purchase-order/${orderId}/fulfillment`,
    { params },
  );
}

/**
 * 更新采购订单
 */
export async function updatePurchaseOrderApi(orderId: string, data: PurchaseOrderUpdateInput) {
  return requestClient.put<PurchaseOrder>(`/api/core/purchase-order/${orderId}`, data);
}

/**
 * 删除采购订单
 */
export async function deletePurchaseOrderApi(orderId: string) {
  return requestClient.delete<PurchaseOrder>(`/api/core/purchase-order/${orderId}`);
}

/**
 * 更新采购订单状态
 */
export async function updatePurchaseOrderStatusApi(
  orderId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/purchase-order/${orderId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

// ============ 采购入库单API ============

/**
 * 获取采购入库单编号
 */
export async function getPurchaseInNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/purchase-in/number');
}

/**
 * 创建采购入库单
 */
export async function createPurchaseInApi(data: PurchaseInCreateInput) {
  return requestClient.post<PurchaseIn>('/api/core/purchase-in', data);
}

/**
 * 获取采购入库单列表（分页）
 */
export async function getPurchaseInListApi(params?: PurchaseInListParams) {
  return requestClient.get<PaginatedResponse<PurchaseIn>>('/api/core/purchase-in', {
    params,
  });
}

/**
 * 获取采购入库单详情
 */
export async function getPurchaseInDetailApi(inId: string) {
  return requestClient.get<PurchaseIn>(`/api/core/purchase-in/${inId}`);
}

/**
 * 更新采购入库单
 */
export async function updatePurchaseInApi(inId: string, data: PurchaseInUpdateInput) {
  return requestClient.put<PurchaseIn>(`/api/core/purchase-in/${inId}`, data);  
}

/**
 * 删除采购入库单
 */
export async function deletePurchaseInApi(inId: string) {
  return requestClient.delete<PurchaseIn>(`/api/core/purchase-in/${inId}`);
}

/**
 * 更新采购入库单状态
 */
export async function updatePurchaseInStatusApi(
  inId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/purchase-in/${inId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

// ============ 采购退货单API ============

/**
 * 获取采购退货单编号
 */
export async function getPurchaseReturnNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/purchase-return/number');
}

/**
 * 创建采购退货单
 */
export async function createPurchaseReturnApi(data: PurchaseReturnCreateInput) {
  return requestClient.post<PurchaseReturn>('/api/core/purchase-return', data);
}

/**
 * 获取采购退货单列表（分页）
 */
export async function getPurchaseReturnListApi(params?: PurchaseReturnListParams) {
  return requestClient.get<PaginatedResponse<PurchaseReturn>>('/api/core/purchase-return', {
    params,
  });
}

/**
 * 获取采购退货单详情
 */
export async function getPurchaseReturnDetailApi(returnId: string) {
  return requestClient.get<PurchaseReturn>(`/api/core/purchase-return/${returnId}`);
}

/**
 * 更新采购退货单
 */
export async function updatePurchaseReturnApi(returnId: string, data: PurchaseReturnUpdateInput) {
  return requestClient.put<PurchaseReturn>(`/api/core/purchase-return/${returnId}`, data);
}

/**
 * 删除采购退货单
 */
export async function deletePurchaseReturnApi(returnId: string) {
  return requestClient.delete<PurchaseReturn>(`/api/core/purchase-return/${returnId}`); 
}

/**
 * 更新采购退货单状态
 */
export async function updatePurchaseReturnStatusApi(
  returnId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/purchase-return/${returnId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

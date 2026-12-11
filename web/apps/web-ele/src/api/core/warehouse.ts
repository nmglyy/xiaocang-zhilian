import { requestClient } from '#/api/request';
import { normalizeStatusUpdatePayload } from './common';
import type { StatusUpdatePayload } from './common';

/**
 * 入库单明细
 */
export interface StockInItem {
  id?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_spec?: string;
  unit_name?: string;
  unit_id?: string;
  batch_id?: string;
  batch_number?: string;
  supplier_batch_no?: string;
  production_date?: string;
  expiration_date?: string;
  location_id?: string;
  location_code?: string;
  quantity: number;
  price: number;
  remark?: string;
}

/**
 * 入库单
 */
export interface StockIn {
  id: string;
  number: string;
  warehouse_id: string;
  warehouse_name?: string;
  type: 'return' | 'overage' | 'transfer_in' | 'production' | 'other';
  source_order_id?: string;
  source_order_number?: string;
  in_date: string;
  total_quantity: number;
  completed_quantity: number;
  status: string;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  items?: StockInItem[];
}

export interface StockInCreateInput {
  number: string;
  warehouse_id: string;
  type: 'return' | 'overage' | 'transfer_in' | 'production' | 'other';
  source_order_id?: string;
  in_date: string;
  remark?: string;
  items: StockInItem[];
}

export interface StockInUpdateInput extends Partial<StockInCreateInput> {}

export interface StockInListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  warehouse_id?: string;
  type?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
}

/**
 * 出库单明细
 */
export interface StockOutItem {
  id?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_spec?: string;
  unit_name?: string;
  batch_id?: string;
  batch_number?: string;
  location_id?: string;
  location_code?: string;
  quantity: number;
  price: number;
  remark?: string;
}

/**
 * 出库单
 */
export interface StockOut {
  id: string;
  number: string;
  warehouse_id: string;
  warehouse_name?: string;
  type: 'sales' | 'purchase_return' | 'transfer' | 'check';
  source_order_id?: string;
  source_order_number?: string;
  out_date: string;
  total_quantity: number;
  completed_quantity: number;
  status: string;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  items?: StockOutItem[];
}

export interface StockOutCreateInput {
  number: string;
  warehouse_id: string;
  type: 'sales' | 'purchase_return' | 'transfer' | 'check';
  source_order_id?: string;
  out_date: string;
  remark?: string;
  items: StockOutItem[];
}

export interface StockOutUpdateInput extends Partial<StockOutCreateInput> {}

export interface StockOutListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  warehouse_id?: string;
  type?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
}

/**
 * 调拨单明细
 */
export interface StockTransferItem {
  id?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_spec?: string;
  batch_id?: string;
  batch_number?: string;
  unit_id?: string;
  unit_name?: string;
  from_location_id?: string;
  from_location_code?: string;
  to_location_id?: string;
  to_location_code?: string;
  quantity: number;
  remark?: string;
}

/**
 * 调拨单
 */
export interface StockTransfer {
  id: string;
  number: string;
  out_warehouse_id: string;
  out_warehouse_name?: string;
  in_warehouse_id: string;
  in_warehouse_name?: string;
  transfer_date: string;
  total_quantity: number;
  completed_quantity: number;
  status: string;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  items?: StockTransferItem[];
}

export interface StockTransferCreateInput {
  number: string;
  out_warehouse_id: string;
  in_warehouse_id: string;
  transfer_date: string;
  remark?: string;
  items: StockTransferItem[];
}

export interface StockTransferUpdateInput extends Partial<StockTransferCreateInput> {}

export interface StockTransferListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  out_warehouse_id?: string;
  in_warehouse_id?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
}

/**
 * 盘点单明细
 */
export interface StockCheckItem {
  id?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_spec?: string;
  batch_id?: string;
  batch_number?: string;
  unit_id?: string;
  unit_name?: string;
  book_quantity: number;
  check_quantity?: number;
  price?: number;
  actual_quantity: number;
  difference_quantity: number;
  location_id?: string;
  location_code?: string;
  remark?: string;
}

/**
 * 盘点单
 */
export interface StockCheck {
  id: string;
  number: string;
  warehouse_id: string;
  warehouse_name?: string;
  check_date: string;
  total_difference: number;
  status: string;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  items?: StockCheckItem[];
}

export interface StockCheckCreateInput {
  number: string;
  warehouse_id: string;
  check_date: string;
  remark?: string;
  items: StockCheckItem[];
}

export interface StockCheckUpdateInput extends Partial<StockCheckCreateInput> {}

export interface StockCheckListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  warehouse_id?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
}

/**
 * 库存流水
 */
export interface StockFlow {
  id: string;
  warehouse_id: string;
  warehouse_name?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  business_type: string;
  order_type: string;
  order_id: string;
  order_number: string;
  change_quantity: number;
  before_quantity: number;
  after_quantity: number;
  price?: number;
  amount?: number;
  flow_date: string;
  remark?: string;
  sys_create_datetime?: string;
}

export interface StockFlowListParams {
  page?: number;
  pageSize?: number;
  warehouse_id?: string;
  goods_id?: string;
  business_type?: string;
  order_type?: string;
  flow_date_start?: string;
  flow_date_end?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
}

// ============ 入库单 API ============

/**
 * 获取入库单编号
 */
export async function getStockInNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/stock-in/number');
}

/**
 * 创建入库单
 */
export async function createStockInApi(data: StockInCreateInput) {
  return requestClient.post<StockIn>('/api/core/stock-in', data);
}

/**
 * 获取入库单列表
 */
export async function getStockInListApi(params?: StockInListParams) {
  return requestClient.get<PaginatedResponse<StockIn>>('/api/core/stock-in', { params });
}

/**
 * 获取入库单详情
 */
export async function getStockInDetailApi(inId: string) {
  return requestClient.get<StockIn>(`/api/core/stock-in/${inId}`);
}

/**
 * 更新入库单
 */
export async function updateStockInApi(inId: string, data: StockInUpdateInput) {
  return requestClient.put<StockIn>(`/api/core/stock-in/${inId}`, data);
}

/**
 * 删除入库单
 */
export async function deleteStockInApi(inId: string) {
  return requestClient.delete<StockIn>(`/api/core/stock-in/${inId}`);
}

/**
 * 更新入库单状态
 */
export async function updateStockInStatusApi(
  inId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/stock-in/${inId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

// ============ 出库单 API ============

/**
 * 获取出库单编号
 */
export async function getStockOutNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/stock-out/number');
}

/**
 * 创建出库单
 */
export async function createStockOutApi(data: StockOutCreateInput) {
  return requestClient.post<StockOut>('/api/core/stock-out', data);
}

/**
 * 获取出库单列表
 */
export async function getStockOutListApi(params?: StockOutListParams) {
  return requestClient.get<PaginatedResponse<StockOut>>('/api/core/stock-out', { params });
}

/**
 * 获取出库单详情
 */
export async function getStockOutDetailApi(outId: string) {
  return requestClient.get<StockOut>(`/api/core/stock-out/${outId}`);
}

/**
 * 更新出库单
 */
export async function updateStockOutApi(outId: string, data: StockOutUpdateInput) {
  return requestClient.put<StockOut>(`/api/core/stock-out/${outId}`, data);
}

/**
 * 删除出库单
 */
export async function deleteStockOutApi(outId: string) {
  return requestClient.delete<StockOut>(`/api/core/stock-out/${outId}`);
}

/**
 * 更新出库单状态
 */
export async function updateStockOutStatusApi(
  outId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/stock-out/${outId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

// ============ 调拨单 API ============

/**
 * 获取调拨单编号
 */
export async function getStockTransferNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/stock-transfer/number');
}

/**
 * 创建调拨单
 */
export async function createStockTransferApi(data: StockTransferCreateInput) {
  return requestClient.post<StockTransfer>('/api/core/stock-transfer', data);
}

/**
 * 获取调拨单列表
 */
export async function getStockTransferListApi(params?: StockTransferListParams) {
  return requestClient.get<PaginatedResponse<StockTransfer>>('/api/core/stock-transfer', { params });
}

/**
 * 获取调拨单详情
 */
export async function getStockTransferDetailApi(transferId: string) {
  return requestClient.get<StockTransfer>(`/api/core/stock-transfer/${transferId}`);
}

/**
 * 更新调拨单
 */
export async function updateStockTransferApi(transferId: string, data: StockTransferUpdateInput) {
  return requestClient.put<StockTransfer>(`/api/core/stock-transfer/${transferId}`, data);
}

/**
 * 删除调拨单
 */
export async function deleteStockTransferApi(transferId: string) {
  return requestClient.delete<StockTransfer>(`/api/core/stock-transfer/${transferId}`);
}

/**
 * 更新调拨单状态
 */
export async function updateStockTransferStatusApi(
  transferId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/stock-transfer/${transferId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

// ============ 盘点单 API ============

/**
 * 获取盘点单编号
 */
export async function getStockCheckNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/stock-check/number');
}

/**
 * 创建盘点单
 */
export async function createStockCheckApi(data: StockCheckCreateInput) {
  return requestClient.post<StockCheck>('/api/core/stock-check', data);
}

/**
 * 获取盘点单列表
 */
export async function getStockCheckListApi(params?: StockCheckListParams) {
  return requestClient.get<PaginatedResponse<StockCheck>>('/api/core/stock-check', { params });
}

/**
 * 获取盘点单详情
 */
export async function getStockCheckDetailApi(checkId: string) {
  return requestClient.get<StockCheck>(`/api/core/stock-check/${checkId}`);
}

/**
 * 更新盘点单
 */
export async function updateStockCheckApi(checkId: string, data: StockCheckUpdateInput) {
  return requestClient.put<StockCheck>(`/api/core/stock-check/${checkId}`, data);
}

/**
 * 删除盘点单
 */
export async function deleteStockCheckApi(checkId: string) {
  return requestClient.delete<StockCheck>(`/api/core/stock-check/${checkId}`);
}

/**
 * 更新盘点单状态
 */
export async function updateStockCheckStatusApi(
  checkId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/stock-check/${checkId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

// ============ 库存流水 API ============

/**
 * 获取库存流水列表
 */
export async function getStockFlowListApi(params?: StockFlowListParams) {
  return requestClient.get<PaginatedResponse<StockFlow>>('/api/core/stock-flow', { params });
}

/**
 * 获取库存流水详情
 */
export async function getStockFlowDetailApi(flowId: string) {
  return requestClient.get<StockFlow>(`/api/core/stock-flow/${flowId}`);
}

/**
 * 获取商品库存流水
 */
export async function getGoodsStockFlowApi(
  goodsId: string,
  params: { end_date: string; start_date: string },
) {
  return requestClient.get(`/api/core/stock-flow/goods/${goodsId}/summary`, { params });
}

/**
 * 获取仓库库存流水
 */
export async function getWarehouseStockFlowApi(
  warehouseId: string,
  params: { end_date: string; start_date: string },
) {
  return requestClient.get(`/api/core/stock-flow/warehouse/${warehouseId}/summary`, { params });
}

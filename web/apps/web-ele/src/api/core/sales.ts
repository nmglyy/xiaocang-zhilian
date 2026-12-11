import { requestClient } from '#/api/request';
import { presentUnitPrice, submitUnitPrice } from '#/utils/goods-tax';
import { normalizeStatusUpdatePayload } from './common';
import type { StatusUpdatePayload } from './common';

function normalizeSalesOrderItem(item: Record<string, any>): SalesOrderItem {
  const taxMeta = {
    tax_rate: Number(item.tax_rate || 0),
    price_includes_tax: !!item.price_includes_tax,
  };
  const exclusive = Number(item.sales_price ?? item.price ?? 0);
  const shown = presentUnitPrice(exclusive, taxMeta);
  return {
    ...item,
    unit_id: item.unit_id,
    tax_profile_id: item.tax_profile_id || '',
    price_includes_tax: taxMeta.price_includes_tax,
    sales_quantity: Number(item.sales_quantity ?? item.quantity ?? 0),
    sales_price: shown,
    quantity: Number(item.quantity ?? item.sales_quantity ?? 0),
    price: shown,
  } as SalesOrderItem;
}

function normalizeSalesOutItem(item: Record<string, any>): SalesOutItem {
  const taxMeta = {
    tax_rate: Number(item.tax_rate || 0),
    price_includes_tax: !!item.price_includes_tax,
  };
  const exclusive = Number(item.price ?? 0);
  return {
    ...item,
    unit_id: item.unit_id,
    tax_profile_id: item.tax_profile_id || '',
    price_includes_tax: taxMeta.price_includes_tax,
    price: presentUnitPrice(exclusive, taxMeta),
    out_quantity: Number(item.out_quantity ?? item.quantity ?? 0),
    quantity: Number(item.quantity ?? item.out_quantity ?? 0),
  } as SalesOutItem;
}

function normalizeSalesReturnItem(item: Record<string, any>): SalesReturnItem {
  const taxMeta = {
    tax_rate: Number(item.tax_rate || 0),
    price_includes_tax: !!item.price_includes_tax,
  };
  const exclusive = Number(item.price ?? 0);
  return {
    ...item,
    unit_id: item.unit_id,
    tax_profile_id: item.tax_profile_id || '',
    price_includes_tax: taxMeta.price_includes_tax,
    price: presentUnitPrice(exclusive, taxMeta),
    return_quantity: Number(item.return_quantity ?? item.quantity ?? 0),
    quantity: Number(item.quantity ?? item.return_quantity ?? 0),
  } as SalesReturnItem;
}

function normalizeSalesOrderPayload(data: SalesOrderCreateInput | SalesOrderUpdateInput) {
  return {
    ...data,
    items: (data.items || []).map((item) => {
      const taxMeta = {
        tax_rate: Number(item.tax_rate || 0),
        price_includes_tax: !!(item as any).price_includes_tax,
      };
      return {
        goods_id: item.goods_id,
        unit_id: item.unit_id,
        quantity: item.quantity ?? item.sales_quantity,
        price: submitUnitPrice(item.price ?? item.sales_price, taxMeta),
        discount_rate: item.discount_rate ?? 0,
        tax_rate: item.tax_rate ?? 0,
        tax_profile_id: (item as any).tax_profile_id || null,
        remark: item.remark,
      };
    }),
  };
}

function normalizeSalesOutPayload(data: SalesOutCreateInput | SalesOutUpdateInput) {
  return {
    ...data,
    items: (data.items || []).map((item) => {
      const taxMeta = {
        tax_rate: Number(item.tax_rate || 0),
        price_includes_tax: !!(item as any).price_includes_tax,
      };
      return {
        sales_order_item_id: item.sales_order_item_id,
        goods_id: item.goods_id,
        batch_id: item.batch_id,
        unit_id: item.unit_id,
        quantity: item.quantity ?? item.out_quantity,
        price: submitUnitPrice(item.price, taxMeta),
        discount_rate: item.discount_rate ?? 0,
        tax_rate: item.tax_rate ?? 0,
        tax_profile_id: (item as any).tax_profile_id || null,
        remark: item.remark,
      };
    }),
  };
}

function normalizeSalesReturnPayload(data: SalesReturnCreateInput | SalesReturnUpdateInput) {
  return {
    ...data,
    orphan_allowed: !!(data as any).orphan_allowed,
    orphan_reason: (data as any).orphan_reason || '',
    items: (data.items || []).map((item) => {
      const taxMeta = {
        tax_rate: Number(item.tax_rate || 0),
        price_includes_tax: !!(item as any).price_includes_tax,
      };
      return {
        sales_out_item_id: (item as any).sales_out_item_id || null,
        goods_id: item.goods_id,
        batch_id: item.batch_id,
        unit_id: item.unit_id,
        quantity: item.quantity ?? item.return_quantity,
        price: submitUnitPrice(item.price, taxMeta),
        discount_rate: item.discount_rate ?? 0,
        tax_rate: item.tax_rate ?? 0,
        tax_profile_id: (item as any).tax_profile_id || null,
        remark: item.remark,
      };
    }),
  };
}

function normalizeSalesOrderDetail(data: SalesOrder): SalesOrder {
  return {
    ...data,
    items: (data.items || []).map((item) => normalizeSalesOrderItem(item as Record<string, any>)),
  } as SalesOrder;
}

function normalizeSalesOutDetail(data: SalesOut): SalesOut {
  return {
    ...data,
    items: (data.items || []).map((item) => normalizeSalesOutItem(item as Record<string, any>)),
  } as SalesOut;
}

function normalizeSalesReturnDetail(data: SalesReturn): SalesReturn {
  return {
    ...data,
    items: (data.items || []).map((item) => normalizeSalesReturnItem(item as Record<string, any>)),
  } as SalesReturn;
}

/**
 * 销售订单项
 */
export interface SalesOrderItem {
  id?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_spec?: string;
  unit_id?: string;
  unit_name?: string;
  quantity?: number;
  price?: number;
  sales_quantity: number;
  sales_price: number;
  discount_rate?: number;
  tax_rate?: number;
  tax_profile_id?: string;
  tax_profile_name?: string;
  price_includes_tax?: boolean;
  total_amount?: number;
  remark?: string;
}

/**
 * 销售订单
 */
export interface SalesOrder {
  id: string;
  number: string;
  client_id: string;
  client_name?: string;
  warehouse_id: string;
  warehouse_name?: string;
  handler?: string;
  dept_id?: string;
  dept_name?: string;
  project_id?: string;
  project_name?: string;
  contact?: string;
  phone?: string;
  order_date: string;
  delivery_date?: string;
  total_amount: number;
  received_amount: number;
  status: string;
  remark?: string;
  out_status?: 'none' | 'partial' | 'full' | string;
  out_status_label?: string;
  return_status?: 'none' | 'partial' | 'full' | string;
  return_status_label?: string;
  ordered_quantity?: number;
  shipped_quantity?: number;
  returned_quantity?: number;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  items?: SalesOrderItem[];
}

export interface SalesOrderCreateInput {
  number: string;
  client_id: string;
  warehouse_id: string;
  handler?: string;
  dept_id?: string;
  project_id?: string;
  project_name?: string;
  contact?: string;
  phone?: string;
  order_date: string;
  delivery_date?: string;
  remark?: string;
  items: SalesOrderItem[];
}

export interface SalesOrderUpdateInput extends Partial<SalesOrderCreateInput> {}

export interface SalesOrderListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  client_id?: string;
  warehouse_id?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
}

/**
 * 销售出库单项
 */
export interface SalesOutItem {
  id?: string;
  sales_order_item_id?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_spec?: string;
  unit_id?: string;
  unit_name?: string;
  batch_id?: string;
  batch_number?: string;
  quantity?: number;
  out_quantity: number;
  price: number;
  discount_rate?: number;
  tax_rate?: number;
  tax_profile_id?: string;
  tax_profile_name?: string;
  price_includes_tax?: boolean;
  total_amount?: number;
  remark?: string;
  source_quantity?: number;
  remaining_quantity?: number;
}

/**
 * 销售出库单
 */
export interface SalesOut {
  id: string;
  number: string;
  client_id: string;
  client_name?: string;
  warehouse_id: string;
  warehouse_name?: string;
  sales_order_id?: string;
  sales_order_number?: string;
  /** S66：最近一个未取消波次的编号（不在波次则为空） */
  wave_number?: null | string;
  dept_id?: string;
  dept_name?: string;
  project_id?: string;
  project_name?: string;
  out_date: string;
  total_amount: number;
  received_amount: number;
  status: string;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  items?: SalesOutItem[];
}

export interface SalesOutCreateInput {
  number: string;
  client_id: string;
  warehouse_id: string;
  sales_order_id?: string;
  dept_id?: string;
  project_id?: string;
  project_name?: string;
  out_date: string;
  remark?: string;
  items: SalesOutItem[];
}

export interface SalesOutUpdateInput extends Partial<SalesOutCreateInput> {}

export interface SalesOutListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  client_id?: string;
  warehouse_id?: string;
  sales_order_id?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
}

/**
 * 销售退货项
 */
export interface SalesReturnItem {
  id?: string;
  sales_out_item_id?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_spec?: string;
  unit_id?: string;
  unit_name?: string;
  batch_id?: string;
  batch_number?: string;
  quantity?: number;
  return_quantity: number;
  price: number;
  discount_rate?: number;
  tax_rate?: number;
  tax_profile_id?: string;
  tax_profile_name?: string;
  price_includes_tax?: boolean;
  total_amount?: number;
  remark?: string;
}

/**
 * 销售退货单
 */
export interface SalesReturn {
  id: string;
  number: string;
  client_id: string;
  client_name?: string;
  warehouse_id: string;
  warehouse_name?: string;
  sales_out_id?: string;
  sales_out_number?: string;
  dept_id?: string;
  dept_name?: string;
  project_id?: string;
  project_name?: string;
  return_date: string;
  total_amount: number;
  refund_amount: number;
  status: string;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  items?: SalesReturnItem[];
}

export interface SalesReturnCreateInput {
  number: string;
  client_id: string;
  warehouse_id: string;
  sales_out_id?: string;
  dept_id?: string;
  project_id?: string;
  project_name?: string;
  return_date: string;
  remark?: string;
  items: SalesReturnItem[];
}

export interface SalesReturnUpdateInput extends Partial<SalesReturnCreateInput> {}

export interface SalesReturnListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  client_id?: string;
  warehouse_id?: string;
  sales_out_id?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
}

// ============ 销售订单 API ============

/**
 * 获取销售订单编号
 */
export async function getSalesOrderNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/sales-order/number');
}

/**
 * 创建销售订单
 */
export async function createSalesOrderApi(data: SalesOrderCreateInput) {
  return requestClient.post<SalesOrder>('/api/core/sales-order', normalizeSalesOrderPayload(data));
}

/**
 * 获取销售订单列表
 */
export async function getSalesOrderListApi(params?: SalesOrderListParams) {
  return requestClient.get<PaginatedResponse<SalesOrder>>('/api/core/sales-order', {
    params,
  });
}

/**
 * 获取销售订单详情
 */
export async function getSalesOrderDetailApi(orderId: string) {
  const result = await requestClient.get<SalesOrder>(`/api/core/sales-order/${orderId}`);
  return normalizeSalesOrderDetail(result);
}

export interface SalesOrderFulfillmentItem {
  sales_order_item_id: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_specification?: string;
  unit_id?: string;
  unit_name?: string;
  ordered_quantity: number;
  shipped_quantity: number;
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

export interface SalesOrderFulfillment {
  sales_order_id: string;
  number: string;
  client_id?: string;
  warehouse_id?: string;
  status: string;
  fully_shipped: boolean;
  any_shipped: boolean;
  fully_returned?: boolean;
  any_returned?: boolean;
  out_status?: 'none' | 'partial' | 'full' | string;
  out_status_label?: string;
  return_status?: 'none' | 'partial' | 'full' | string;
  return_status_label?: string;
  ordered_quantity?: number;
  shipped_quantity?: number;
  returned_quantity?: number;
  items: SalesOrderFulfillmentItem[];
}

/**
 * 获取销售订单履约进度（已出/可出数量）
 */
export async function getSalesOrderFulfillmentApi(
  orderId: string,
  params?: { exclude_sales_out_id?: string },
) {
  return requestClient.get<SalesOrderFulfillment>(
    `/api/core/sales-order/${orderId}/fulfillment`,
    { params },
  );
}

/**
 * 更新销售订单
 */
export async function updateSalesOrderApi(orderId: string, data: SalesOrderUpdateInput) {
  return requestClient.put<SalesOrder>(`/api/core/sales-order/${orderId}`, normalizeSalesOrderPayload(data));
}

/**
 * 删除销售订单
 */
export async function deleteSalesOrderApi(orderId: string) {
  return requestClient.delete<SalesOrder>(`/api/core/sales-order/${orderId}`);
}

/**
 * 更新销售订单状态
 */
export async function updateSalesOrderStatusApi(
  orderId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/sales-order/${orderId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

// ============ 销售出库单 API ============

/**
 * 获取销售出库单编号
 */
export async function getSalesOutNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/sales-out/number');
}

/**
 * 创建销售出库单
 */
export async function createSalesOutApi(data: SalesOutCreateInput) {
  return requestClient.post<SalesOut>('/api/core/sales-out', normalizeSalesOutPayload(data));
}

/**
 * 获取销售出库单列表
 */
export async function getSalesOutListApi(params?: SalesOutListParams) {
  return requestClient.get<PaginatedResponse<SalesOut>>('/api/core/sales-out', {
    params,
  });
}

/**
 * 获取销售出库单详情
 */
export async function getSalesOutDetailApi(outId: string) {
  const result = await requestClient.get<SalesOut>(`/api/core/sales-out/${outId}`);
  return normalizeSalesOutDetail(result);
}

/**
 * 更新销售出库单
 */
export async function updateSalesOutApi(outId: string, data: SalesOutUpdateInput) {
  return requestClient.put<SalesOut>(`/api/core/sales-out/${outId}`, normalizeSalesOutPayload(data));
}

/**
 * 删除销售出库单
 */
export async function deleteSalesOutApi(outId: string) {
  return requestClient.delete<SalesOut>(`/api/core/sales-out/${outId}`);
}

/**
 * 更新销售出库单状态
 */
export async function updateSalesOutStatusApi(
  outId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/sales-out/${outId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

// ============ 销售退货单 API ============

/**
 * 获取销售退货单编号
 */
export async function getSalesReturnNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/sales-return/number');
}

/**
 * 创建销售退货单
 */
export async function createSalesReturnApi(data: SalesReturnCreateInput) {
  return requestClient.post<SalesReturn>('/api/core/sales-return', normalizeSalesReturnPayload(data));
}

/**
 * 获取销售退货单列表
 */
export async function getSalesReturnListApi(params?: SalesReturnListParams) {
  return requestClient.get<PaginatedResponse<SalesReturn>>('/api/core/sales-return', {
    params,
  });
}

/**
 * 获取销售退货单详情
 */
export async function getSalesReturnDetailApi(returnId: string) {
  const result = await requestClient.get<SalesReturn>(`/api/core/sales-return/${returnId}`);
  return normalizeSalesReturnDetail(result);
}

/**
 * 更新销售退货单
 */
export async function updateSalesReturnApi(returnId: string, data: SalesReturnUpdateInput) {
  return requestClient.put<SalesReturn>(`/api/core/sales-return/${returnId}`, normalizeSalesReturnPayload(data));
}

/**
 * 删除销售退货单
 */
export async function deleteSalesReturnApi(returnId: string) {
  return requestClient.delete<SalesReturn>(`/api/core/sales-return/${returnId}`);
}

/**
 * 更新销售退货单状态
 */
export async function updateSalesReturnStatusApi(
  returnId: string,
  payload: StatusUpdatePayload | string,
) {
  return requestClient.put(
    `/api/core/sales-return/${returnId}/status`,
    normalizeStatusUpdatePayload(payload),
  );
}

// ==================== S32 拆单 ====================

export interface SplitLineInput {
  item_id: string;
  quantity: number;
}

export async function splitSalesOrderApi(
  orderId: string,
  allocations: SplitLineInput[],
) {
  return requestClient.post<{
    child_id: string;
    child_number: string;
    lines: SplitLineInput[];
    parent_status: string;
  }>(`/api/core/sales-order/${orderId}/split`, { allocations });
}

export async function getSplitTreeApi(orderId: string) {
  return requestClient.get<{
    order: { id: string; number: string; status: string };
    children: { id: string; number: string; status: string; total_amount: string }[];
  }>(`/api/core/sales-order/${orderId}/split-tree`);
}

export async function getMergeCandidatesApi(orderId: string) {
  return requestClient.get<{
    order: { id: string; number: string; status: string };
    candidates: {
      id: string;
      number: string;
      status: string;
      total_amount: string;
      order_date: string;
    }[];
  }>(`/api/core/sales-order/${orderId}/merge-candidates`);
}

export async function mergeSalesOrdersApi(orderId: string, sourceIds: string[]) {
  return requestClient.post<{
    target_id: string;
    target_number: string;
    merged: { id: string; number: string }[];
    lines_added: number;
  }>(`/api/core/sales-order/${orderId}/merge`, { source_ids: sourceIds });
}

// ==================== S33 物流轨迹 ====================

export interface ShipmentRow {
  id: string;
  number: string;
  carrier: string;
  tracking_no: string;
  ship_date: null | string;
  receiver: null | string;
  receiver_phone: null | string;
  status: string;
  status_display: string;
  notified_at: null | string;
  notify_result: Record<string, any>;
  customer_confirmed_at: null | string;
  customer_confirmed_by: null | string;
  remark: null | string;
}

export interface ShipmentTraceRow {
  id: string;
  happened_at: null | string;
  node: string;
  detail: null | string;
  operator: null | string;
}

export async function createShipmentApi(data: {
  carrier: string;
  notify_recipients?: string[];
  receiver?: string;
  receiver_phone?: string;
  sales_out_id: string;
  ship_date: string;
  tracking_no: string;
}) {
  return requestClient.post('/api/core/shipment', data);
}

export async function listShipmentsApi(salesOutId: string): Promise<{
  items: ShipmentRow[];
}> {
  return requestClient.get('/api/core/shipment', {
    params: { sales_out_id: salesOutId },
  });
}

export async function getShipmentDetailApi(id: string): Promise<
  ShipmentRow & { traces: ShipmentTraceRow[] }
> {
  return requestClient.get(`/api/core/shipment/${id}`);
}

export async function syncShipmentCarrierApi(id: string) {
  return requestClient.post<{
    created: number;
    fetched: number;
    provider?: string;
    status: string;
  }>(`/api/core/shipment/${id}/sync-carrier`);
}

/** S81：当前承运商对接 provider（mock/http/kuaidi100） */
export async function getCarrierProviderApi() {
  return requestClient.get<{
    hint?: string;
    provider: string;
    ready: boolean;
  }>('/api/core/shipment/carrier-provider');
}

/** S81：批量同步未签收运单 */
export async function syncShipmentCarrierBatchApi(limit = 50) {
  return requestClient.post<{
    created_total: number;
    failed: number;
    synced: number;
  }>('/api/core/shipment/sync-carrier-batch', null, { params: { limit } });
}

export async function addShipmentTraceApi(
  id: string,
  data: { detail?: string; node: string },
) {
  return requestClient.post(`/api/core/shipment/${id}/trace`, data);
}

export async function confirmShipmentReceivedApi(id: string, confirmedBy: string) {
  return requestClient.post(`/api/core/shipment/${id}/customer-confirm`, {
    confirmed_by: confirmedBy,
  });
}

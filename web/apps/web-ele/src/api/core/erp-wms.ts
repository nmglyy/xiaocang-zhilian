// ==================== S34 WMS 库位 ====================

import { requestClient } from '#/api/request';

export interface StorageLocationRow {
  id: string;
  warehouse_id: string;
  code: string;
  name?: null | string;
  location_type?: null | string;
  is_active: boolean;
  remark?: null | string;
}

export interface LocationStockRow {
  id: string;
  warehouse_id: string;
  warehouse_name: string;
  goods_id: string;
  goods_number: string;
  goods_name: string;
  location_id: string;
  location_code: string;
  location_name?: null | string;
  quantity: string;
}

export async function listLocationsApi(params?: {
  is_active?: boolean;
  warehouse_id?: string;
}): Promise<{ items: StorageLocationRow[] } | StorageLocationRow[]> {
  return requestClient.get('/api/core/storage-location', { params });
}

export async function listAllLocationsApi(warehouseId?: string): Promise<
  StorageLocationRow[]
> {
  const res = await requestClient.get('/api/core/storage-location/all', {
    params: { warehouse_id: warehouseId },
  });
  return res.data?.items || res.items || res;
}

export async function createLocationApi(data: {
  code: string;
  is_active?: boolean;
  location_type?: string;
  name?: string;
  remark?: string;
  warehouse_id: string;
}) {
  return requestClient.post('/api/core/storage-location', data);
}

export async function updateLocationApi(
  id: string,
  data: {
    code: string;
    is_active?: boolean;
    location_type?: string;
    name?: string;
    remark?: string;
    warehouse_id: string;
  },
) {
  return requestClient.put(`/api/core/storage-location/${id}`, data);
}

export async function deleteLocationApi(id: string) {
  return requestClient.delete(`/api/core/storage-location/${id}`);
}

export async function listLocationStockApi(params?: {
  goods_id?: string;
  location_id?: string;
  warehouse_id?: string;
}): Promise<{ items: LocationStockRow[] }> {
  return requestClient.get('/api/core/location-stock', { params });
}

export interface ReconcileRow {
  warehouse_id: string;
  warehouse_name: string;
  goods_id: string;
  goods_number: string;
  goods_name: string;
  inventory_quantity: string;
  location_quantity: string;
  diff_quantity: string;
  negative_locations: string[];
  status: 'ok' | 'over' | 'unassigned';
}

export interface ReconcileSummary {
  total_rows: number;
  diff_rows: number;
  unassigned_total: string;
  over_total: string;
  negative_location_count: number;
}

export interface ReconcileResult {
  items: ReconcileRow[];
  summary: ReconcileSummary;
  total: number;
  page: number;
  page_size: number;
}

export interface ReconcileTraceFlow {
  id: string;
  flow_date: null | string;
  business_type: string;
  business_type_display: string;
  order_number: string;
  order_type_display: string;
  change_quantity: string;
  before_quantity: string;
  after_quantity: string;
  location_code: null | string;
  batch_number: null | string;
  is_reversed: boolean;
  remark: null | string;
  /** 本笔 before 与上一笔 after 不符：账在这里断了 */
  broken: boolean;
}

export interface ReconcileTrace {
  goods_id: string;
  goods_number: null | string;
  goods_name: null | string;
  warehouse_id: string;
  warehouse_name: null | string;
  book_quantity: string;
  location_quantity: string;
  diff_quantity: string;
  locations: {
    location_id: null | string;
    location_code: null | string;
    location_name: null | string;
    quantity: string;
  }[];
  summary: {
    flow_count: number;
    in_qty: string;
    out_qty: string;
    reversed_count: number;
    broken_count: number;
  };
  flows: ReconcileTraceFlow[];
}

export interface CheckDraftResult {
  order_id: string;
  order_number: string;
  status: string;
  item_count: number;
  profit_quantity: string;
  loss_quantity: string;
  skipped: {
    goods_id: string;
    goods_number: string;
    goods_name: string;
    sheet_number: string;
  }[];
}

/** S57：库位对账差异 → 盘点单草稿（只生成草稿，不动库存） */
export async function createCheckDraftFromReconcileApi(data: {
  check_date?: string;
  goods_ids: string[];
  remark?: string;
  /** S58：对账口径，决定用哪个明细合计预填实盘 */
  scope?: 'batch' | 'location';
  warehouse_id: string;
}): Promise<CheckDraftResult> {
  return requestClient.post('/api/core/stock-check/from-reconcile', data);
}

/** S56：对账差异查因（只读：库位分布 + 流水链） */
export async function traceLocationReconcileApi(params: {
  goods_id: string;
  warehouse_id: string;
  limit?: number;
}): Promise<ReconcileTrace> {
  return requestClient.get('/api/core/location-stock/reconcile/trace', {
    params,
  });
}

/** S36：库位存量 Σ 与仓级库存对账（只读） */
export async function reconcileLocationStockApi(params?: {
  keyword?: string;
  only_diff?: boolean;
  page?: number;
  page_size?: number;
  warehouse_id?: string;
}): Promise<ReconcileResult> {
  return requestClient.get('/api/core/location-stock/reconcile', { params });
}

export interface BatchReconcileRow {
  warehouse_id: string;
  warehouse_name: string;
  goods_id: string;
  goods_number: string;
  goods_name: string;
  inventory_quantity: string;
  batch_quantity: string;
  diff_quantity: string;
  status: 'extra' | 'gap' | 'ok';
}

export interface BatchReconcileResult {
  items: BatchReconcileRow[];
  total: number;
  page: number;
  page_size: number;
  summary: {
    total_rows: number;
    diff_rows: number;
    gap_total: string;
    extra_total: string;
  };
}

/** S38：批次余量 Σ 与仓级库存对账（只读，仅比对存在批次行的商品） */
export async function reconcileBatchStockApi(params?: {
  keyword?: string;
  only_diff?: boolean;
  page?: number;
  page_size?: number;
  warehouse_id?: string;
}): Promise<BatchReconcileResult> {
  return requestClient.get('/api/core/batch-stock/reconcile', { params });
}

export interface NegativeStockResult {
  inventory: {
    warehouse_id: string;
    warehouse_name: string;
    goods_id: string;
    goods_number: string;
    goods_name: string;
    quantity: string;
  }[];
  batches: {
    warehouse_id: string;
    warehouse_name: string;
    goods_id: string;
    goods_number: string;
    goods_name: string;
    batch_number: string;
    quantity: string;
  }[];
  summary: { inventory_count: number; batch_count: number };
}

/** S38：负库存巡检（主库存 / 批次） */
export async function listNegativeStockApi(params?: {
  limit?: number;
  warehouse_id?: string;
}): Promise<NegativeStockResult> {
  return requestClient.get('/api/core/inventory/negative', { params });
}

/** S39：库位对账导出 CSV */
export async function exportLocationReconcileApi(params?: {
  keyword?: string;
  only_diff?: boolean;
  warehouse_id?: string;
}): Promise<Blob> {
  return requestClient.get<Blob>('/api/core/location-stock/reconcile/export', {
    params,
    responseType: 'blob',
  });
}

/** S39：批次对账导出 CSV */
export async function exportBatchReconcileApi(params?: {
  keyword?: string;
  only_diff?: boolean;
  warehouse_id?: string;
}): Promise<Blob> {
  return requestClient.get<Blob>('/api/core/batch-stock/reconcile/export', {
    params,
    responseType: 'blob',
  });
}

/** S39：负库存导出 CSV */
export async function exportNegativeStockApi(params?: {
  warehouse_id?: string;
}): Promise<Blob> {
  return requestClient.get<Blob>('/api/core/inventory/negative/export', {
    params,
    responseType: 'blob',
  });
}

export interface ReconcileSnapshot {
  id: string;
  scope: 'batch' | 'location';
  scope_display: string;
  warehouse_id: null | string;
  warehouse_name: string;
  total_rows: number;
  diff_rows: number;
  positive_total: string;
  negative_total: string;
  negative_location_count: number;
  note?: null | string;
  captured_at: string;
  captured_by: string;
  diff_rows_delta?: null | number;
  positive_delta?: null | string;
  negative_delta?: null | string;
}

/** S40：采集一次对账快照 */
export async function captureReconcileSnapshotApi(data: {
  note?: string;
  scope: 'batch' | 'location';
  warehouse_id?: string;
}): Promise<ReconcileSnapshot> {
  return requestClient.post('/api/core/reconcile/snapshots', data);
}

/** S40：对账快照列表 */
export async function listReconcileSnapshotsApi(params?: {
  limit?: number;
  scope?: string;
  warehouse_id?: string;
}): Promise<{ items: ReconcileSnapshot[] }> {
  return requestClient.get('/api/core/reconcile/snapshots', { params });
}

/** S40：对账差异趋势（时间升序，含相对上一条的变化量） */
export async function getReconcileTrendApi(params?: {
  limit?: number;
  scope?: string;
  warehouse_id?: string;
}): Promise<{
  items: ReconcileSnapshot[];
  latest: null | ReconcileSnapshot;
  previous: null | ReconcileSnapshot;
  scope: string;
}> {
  return requestClient.get('/api/core/reconcile/snapshots/trend', { params });
}

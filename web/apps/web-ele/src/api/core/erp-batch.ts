/**
 * @description: ERP批次管理 API
 */
import { requestClient } from '#/api/request';

export interface Batch {
  id: string;
  number: string;
  supplier_batch_no?: string;
  warehouse_id: string;
  warehouse_name: string;
  goods_id: string;
  goods_name: string;
  goods_number: string;
  initial_quantity: number;
  total_quantity: number;
  remain_quantity: number;
  quantity_out: number;
  production_date: string;
  shelf_life_days: number;
  warning_days: number;
  expiration_date: string;
  has_stock: boolean;
  is_expired?: boolean;
  is_warning?: boolean;
  days_until_expiration?: number;
  sys_create_datetime: string;
  sys_update_datetime: string;
  remark?: string;
}

export interface BatchListParams {
  page: number;
  pageSize: number;
  number?: string;
  goods_id?: string;
  warehouse_id?: string;
  is_expired?: boolean;
  is_warning?: boolean;
}

export interface BatchCreateInput {
  number: string;
  supplier_batch_no?: string;
  warehouse_id: string;
  goods_id: string;
  initial_quantity: number;
  total_quantity: number;
  production_date: string;
  shelf_life_days: number;
  warning_days?: number;
  remark?: string;
}

export interface BatchUpdateInput extends BatchCreateInput {
  id: string;
}

/**
 * @description: 获取批次列表
 */
export function getBatchListApi(params: BatchListParams) {
  return requestClient.get<{ items: Batch[]; total: number }>({
    url: '/api/core/batch/list',
    params,
  });
}

/**
 * @description: 获取批次详情
 */
export function getBatchDetailApi(id: string) {
  return requestClient.get<Batch>({
    url: `/api/core/batch/${id}`,
  });
}

/**
 * @description: 创建批次
 */
export function createBatchApi(data: BatchCreateInput) {
  return requestClient.post<Batch>({
    url: '/api/core/batch/create',
    data,
  });
}

/**
 * @description: 更新批次
 */
export function updateBatchApi(id: string, data: BatchUpdateInput) {
  return requestClient.put<Batch>({
    url: `/api/core/batch/${id}`,
    data,
  });
}

/**
 * @description: 删除批次
 */
export function deleteBatchApi(id: string) {
  return requestClient.delete({
    url: `/api/core/batch/${id}`,
  });
}

/**
 * @description: 检查库存预警
 */
export interface WarningCheckResult {
  inventory_warnings: Array<{
    type: string;
    goods: any;
    current_value: number;
    threshold: number;
    message: string;
  }>;
  expiration_warnings: Array<{
    type: string;
    batch: Batch;
    goods_name: string;
    days_until_expire: number;
    remain_quantity: number;
    message: string;
  }>;
  stale_inventory_warnings: Array<{
    type: string;
    batch: Batch;
    goods_name: string;
    days_in_stock: number;
    remain_quantity: number;
    message: string;
  }>;
  total_warnings: number;
}

export function checkWarningsApi() {
  return requestClient.get<WarningCheckResult>({
    url: '/api/core/warnings/check',
  });
}
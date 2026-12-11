/**
 * 商品管理 API
 */
import { requestClient } from '#/api/request';

const BASE_URL = '/api/core';

// ============ 类型定义 ============

// 商品分类相关类型
export interface GoodsCategory {
  id: string;
  name: string;
  remark?: string;
  parent_id?: string | null;
  parent_name?: string | null;
  goods_count?: number;
  sort?: number;
  created_at: string;
}

export interface GoodsCategoryTreeNode {
  id: string;
  name: string;
  remark?: string;
  parent_id?: string | null;
  sort?: number;
  goods_count?: number;
  children?: GoodsCategoryTreeNode[];
}

export interface GoodsCategoryListItem {
  id: string;
  name: string;
  remark?: string;
  parent_id?: string | null;
  parent_name?: string | null;
  goods_count?: number;
  created_at: string;
}

export interface GoodsCategoryCreate {
  name: string;
  remark?: string;
  parent_id?: string | null;
}

export interface GoodsCategoryUpdate {
  name?: string;
  remark?: string;
  parent_id?: string | null;
}

export interface GoodsCategoryFilters {
  name?: string;
  parent_id?: string;
}

// 商品单位相关类型
export interface GoodsUnit {
  id: string;
  name: string;
  remark?: string;
  created_at: string;
}

export interface GoodsUnitListItem {
  id: string;
  name: string;
  remark?: string;
  created_at: string;
}

export interface GoodsUnitCreate {
  name: string;
  remark?: string;
}

export interface GoodsUnitUpdate {
  name?: string;
  remark?: string;
}

export interface GoodsUnitFilters {
  name?: string;
}

// 商品品牌相关类型
export interface GoodsBrand {
  id: string;
  name: string;
  remark?: string;
  created_at: string;
}

export interface GoodsBrandListItem {
  id: string;
  name: string;
  remark?: string;
  created_at: string;
}

export interface GoodsBrandCreate {
  name: string;
  remark?: string;
}

export interface GoodsBrandUpdate {
  name?: string;
  remark?: string;
}

export interface GoodsBrandFilters {
  name?: string;
}

// 商品相关类型
export type GoodsType = 'physical' | 'service' | 'package';
export type GoodsSupplyType = 'make' | 'buy' | 'subcontract' | 'phantom';

export interface Goods {
  id: string;
  number: string;
  name: string;
  barcode?: string;
  category_id?: string;
  category?: GoodsCategory;
  brand_id?: string;
  brand?: GoodsBrand;
  unit_id?: string;
  unit?: GoodsUnit;
  default_supplier_id?: string;
  default_supplier_name?: string;
  input_tax_id?: string;
  input_tax_name?: string;
  input_tax_rate?: number;
  input_price_includes_tax?: boolean;
  output_tax_id?: string;
  output_tax_name?: string;
  output_tax_rate?: number;
  output_price_includes_tax?: boolean;
  goods_type?: GoodsType;
  spec?: string;
  enable_batch_control: boolean;
  shelf_life_days: number;
  shelf_life_warning_days: number;
  enable_inventory_warning: boolean;
  inventory_upper: number;
  inventory_lower: number;
  lead_time_days?: number;
  safety_days?: number;
  purchase_price: number;
  retail_price: number;
  level_price1: number;
  level_price2: number;
  level_price3: number;
  can_sale?: boolean;
  can_purchase?: boolean;
  can_produce?: boolean;
  supply_type?: GoodsSupplyType;
  remark?: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

// 商品图片相关类型
export interface GoodsImage {
  id: string;
  goods_id: string;
  name: string;
  file: string;
  file_url: string;
  is_main: boolean;
  sys_create_datetime: string;
}

export interface GoodsImageListItem extends GoodsImage {}

export interface GoodsListItem {
  id: string;
  number: string;
  name: string;
  barcode?: string;
  category_id?: string;
  category_name?: string;
  category?: GoodsCategory;
  brand_id?: string;
  brand_name?: string;
  brand?: GoodsBrand;
  unit_id?: string;
  unit_name?: string;
  unit?: GoodsUnit;
  goods_type?: GoodsType;
  spec?: string;
  purchase_price: number;
  retail_price: number;
  is_active: boolean;
  enable_batch_control: boolean;
  enable_inventory_warning: boolean;
  can_sale?: boolean;
  can_purchase?: boolean;
  can_produce?: boolean;
  supply_type?: GoodsSupplyType;
  main_image_url?: string;
  main_image_id?: string;
  created_at: string;
  updated_at: string;
}

export interface GoodsDetail extends Goods {
  inventories?: Inventory[];
  images?: GoodsImage[];
}

export interface GoodsCreate {
  number: string;
  name: string;
  barcode?: string;
  category_id?: string;
  brand_id?: string;
  unit_id?: string;
  default_supplier_id?: string;
  input_tax_id?: string;
  output_tax_id?: string;
  goods_type?: GoodsType;
  spec?: string;
  enable_batch_control?: boolean;
  shelf_life_days?: number;
  shelf_life_warning_days?: number;
  enable_inventory_warning?: boolean;
  inventory_upper?: number;
  inventory_lower?: number;
  lead_time_days?: number;
  safety_days?: number;
  purchase_price?: number;
  retail_price?: number;
  level_price1?: number;
  level_price2?: number;
  level_price3?: number;
  can_sale?: boolean;
  can_purchase?: boolean;
  can_produce?: boolean;
  supply_type?: GoodsSupplyType;
  remark?: string;
  is_active?: boolean;
}

export interface GoodsUpdate {
  number?: string;
  name?: string;
  barcode?: string;
  category_id?: string;
  brand_id?: string;
  unit_id?: string;
  default_supplier_id?: string;
  input_tax_id?: string;
  output_tax_id?: string;
  goods_type?: GoodsType;
  spec?: string;
  enable_batch_control?: boolean;
  shelf_life_days?: number;
  shelf_life_warning_days?: number;
  enable_inventory_warning?: boolean;
  inventory_upper?: number;
  inventory_lower?: number;
  lead_time_days?: number;
  safety_days?: number;
  purchase_price?: number;
  retail_price?: number;
  level_price1?: number;
  level_price2?: number;
  level_price3?: number;
  can_sale?: boolean;
  can_purchase?: boolean;
  can_produce?: boolean;
  supply_type?: GoodsSupplyType;
  remark?: string;
  is_active?: boolean;
}

export interface GoodsFilters {
  number?: string;
  name?: string;
  barcode?: string;
  category_id?: string;
  brand_id?: string;
  unit_id?: string;
  goods_type?: GoodsType | '';
  is_active?: boolean;
  can_sale?: boolean;
  can_purchase?: boolean;
  can_produce?: boolean;
  supply_type?: GoodsSupplyType;
}

// 批次相关类型
export interface Batch {
  id: string;
  number: string;
  inventory_id: string;
  warehouse_id: string;
  warehouse_name?: string;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  supplier_batch_no?: string;
  initial_quantity: number;
  total_quantity: number;
  remain_quantity: number;
  production_date?: string;
  shelf_life_days?: number;
  warning_date?: string;
  expiration_date?: string;
  has_stock?: boolean;
  is_expired?: boolean;
  is_warning?: boolean;
  days_until_expiration?: number;
  remark?: string;
  created_at: string;
  updated_at: string;
}

export interface BatchListItem extends Batch {}

export interface BatchCreate {
  number: string;
  inventory_id?: string;
  warehouse_id?: string;
  goods_id?: string;
  initial_quantity?: number;
  total_quantity: number;
  remain_quantity?: number;
  production_date?: string;
  shelf_life_days?: number;
  warning_date?: string;
  expiration_date?: string;
  remark?: string;
}

export interface BatchUpdate {
  number?: string;
  inventory_id?: string;
  warehouse_id?: string;
  goods_id?: string;
  initial_quantity?: number;
  total_quantity?: number;
  remain_quantity?: number;
  production_date?: string;
  shelf_life_days?: number;
  warning_date?: string;
  expiration_date?: string;
}

export interface BatchFilters {
  number?: string;
  warehouse_id?: string;
  goods_id?: string;
  is_expired?: boolean;
  is_warning?: boolean;
}

// 库存相关类型
export interface Inventory {
  id: string;
  warehouse_id: string;
  warehouse_name?: string;
  warehouse: any;
  goods_id: string;
  goods_name?: string;
  goods_number?: string;
  goods_category_name?: string;
  goods: Goods;
  initial_quantity: number;
  total_quantity: number;
  unit_cost?: number;
  has_stock: boolean;
  batch_count?: number;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
  created_at?: string;
  updated_at?: string;
}

export interface InventoryListItem extends Inventory {}

export interface InventoryCreate {
  warehouse_id: string;
  goods_id: string;
  initial_quantity?: number;
  total_quantity: number;
}

export interface InventoryUpdate {
  warehouse_id?: string;
  goods_id?: string;
  initial_quantity?: number;
  total_quantity?: number;
}

export interface InventoryFilters {
  warehouse_id?: string;
  goods_id?: string;
  has_stock?: boolean;
}

export interface InventorySummary {
  warehouse_id: string;
  warehouse_name: string;
  total_goods: number;
  total_quantity: number;
  total_value: number;
}

export interface GoodsInventory {
  goods_id: string;
  goods_number: string;
  goods_name: string;
  total_quantity: number;
  warehouses: Array<{
    warehouse_id: string;
    warehouse_name: string;
    quantity: number;
  }>;
}

// ============ 商品分类 API ============

/**
 * 获取商品分类列表
 */
export async function getGoodsCategoryListApi(params?: {
  name?: string;
  page?: number;
  pageSize?: number;
}) {
  return requestClient.get<{
    items: GoodsCategoryListItem[];
    total: number;
  }>(`${BASE_URL}/goods-category`, { params });
}

/**
 * 获取所有商品分类
 */
export async function getAllGoodsCategoryApi() {
  return requestClient.get<GoodsCategory[]>(`${BASE_URL}/goods-category-options`);
}

/**
 * 获取商品分类树
 */
export async function getGoodsCategoryTreeApi() {
  return requestClient.get<GoodsCategoryTreeNode[]>(`${BASE_URL}/goods-category-tree`);
}

/**
 * 获取商品分类详情
 */
export async function getGoodsCategoryDetailApi(id: string) {
  return requestClient.get<GoodsCategory>(`${BASE_URL}/goods-category/${id}`);
}

/**
 * 创建商品分类
 */
export async function createGoodsCategoryApi(data: GoodsCategoryCreate) {
  return requestClient.post<GoodsCategory>(`${BASE_URL}/goods-category`, data);
}

/**
 * 更新商品分类
 */
export async function updateGoodsCategoryApi(id: string, data: GoodsCategoryUpdate) {
  return requestClient.put<GoodsCategory>(`${BASE_URL}/goods-category/${id}`, data);
}

/**
 * 删除商品分类
 */
export async function deleteGoodsCategoryApi(id: string) {
  return requestClient.delete(`${BASE_URL}/goods-category/${id}`);
}

// ============ 商品单位 API ============

/**
 * 获取商品单位列表
 */
export async function getGoodsUnitListApi(params?: {
  name?: string;
  page?: number;
  pageSize?: number;
}) {
  return requestClient.get<{
    items: GoodsUnitListItem[];
    total: number;
  }>(`${BASE_URL}/goods-unit`, { params });
}

/**
 * 获取所有商品单位
 */
export async function getAllGoodsUnitApi() {
  return requestClient.get<GoodsUnit[]>(`${BASE_URL}/goods-unit-options`);
}

/**
 * 获取商品单位详情
 */
export async function getGoodsUnitDetailApi(id: string) {
  return requestClient.get<GoodsUnit>(`${BASE_URL}/goods-unit/${id}`);
}

/**
 * 创建商品单位
 */
export async function createGoodsUnitApi(data: GoodsUnitCreate) {
  return requestClient.post<GoodsUnit>(`${BASE_URL}/goods-unit`, data);
}

/**
 * 更新商品单位
 */
export async function updateGoodsUnitApi(id: string, data: GoodsUnitUpdate) {
  return requestClient.put<GoodsUnit>(`${BASE_URL}/goods-unit/${id}`, data);
}

/**
 * 删除商品单位
 */
export async function deleteGoodsUnitApi(id: string) {
  return requestClient.delete(`${BASE_URL}/goods-unit/${id}`);
}

// ============ 商品品牌 API ============

export async function getGoodsBrandListApi(params?: {
  name?: string;
  page?: number;
  pageSize?: number;
}) {
  return requestClient.get<{
    items: GoodsBrandListItem[];
    total: number;
  }>(`${BASE_URL}/goods-brand`, { params });
}

export async function getAllGoodsBrandApi() {
  return requestClient.get<GoodsBrand[]>(`${BASE_URL}/goods-brand-options`);
}

export async function getGoodsBrandDetailApi(id: string) {
  return requestClient.get<GoodsBrand>(`${BASE_URL}/goods-brand/${id}`);
}

export async function createGoodsBrandApi(data: GoodsBrandCreate) {
  return requestClient.post<GoodsBrand>(`${BASE_URL}/goods-brand`, data);
}

export async function updateGoodsBrandApi(id: string, data: GoodsBrandUpdate) {
  return requestClient.put<GoodsBrand>(`${BASE_URL}/goods-brand/${id}`, data);
}

export async function deleteGoodsBrandApi(id: string) {
  return requestClient.delete(`${BASE_URL}/goods-brand/${id}`);
}

// ============ 商品 API ============

/**
 * 获取商品列表
 */
export async function getGoodsListApi(params?: {
  number?: string;
  name?: string;
  barcode?: string;
  category_id?: string;
  brand_id?: string;
  unit_id?: string;
  goods_type?: string;
  is_active?: boolean;
  can_sale?: boolean;
  can_purchase?: boolean;
  can_produce?: boolean;
  page?: number;
  pageSize?: number;
}) {
  return requestClient.get<{
    items: GoodsListItem[];
    total: number;
  }>(`${BASE_URL}/goods`, { params });
}

/**
 * 获取所有商品
 */
export async function getAllGoodsApi(params?: {
  goods_type?: string;
  can_sale?: boolean;
  can_purchase?: boolean;
  can_produce?: boolean;
}) {
  return requestClient.get<Goods[]>(`${BASE_URL}/goods-all`, { params });
}

/**
 * 获取商品详情
 */
export async function getGoodsDetailApi(id: string) {
  return requestClient.get<GoodsDetail>(`${BASE_URL}/goods/${id}`);
}

/**
 * 创建商品
 */
export async function createGoodsApi(data: GoodsCreate) {
  return requestClient.post<Goods>(`${BASE_URL}/goods`, data);
}

/**
 * 更新商品
 */
export async function updateGoodsApi(id: string, data: GoodsUpdate) {
  return requestClient.put<Goods>(`${BASE_URL}/goods/${id}`, data);
}

/**
 * 删除商品
 */
export async function deleteGoodsApi(id: string) {
  return requestClient.delete(`${BASE_URL}/goods/${id}`);
}

/**
 * 获取商品库存汇总
 */
export async function getGoodsInventorySummaryApi() {
  return requestClient.get<GoodsInventory[]>(`${BASE_URL}/goods/inventory-summary`);
}

// ============ 商品图片 API ============

/**
 * 获取商品图片列表
 */
export async function getGoodsImageListApi(params?: {
  goods_id?: string;
  name?: string;
  page?: number;
  pageSize?: number;
}) {
  return requestClient.get<{
    items: GoodsImageListItem[];
    total: number;
  }>(`${BASE_URL}/goods-image`, { params });
}

/**
 * 获取指定商品的所有图片
 */
export async function getGoodsImagesByGoodsApi(goodsId: string) {
  return requestClient.get<GoodsImage[]>(`${BASE_URL}/goods-image/by-goods/${goodsId}`);
}

/**
 * 上传商品图片
 */
export async function createGoodsImageApi(data: FormData) {
  return requestClient.post<GoodsImage>(`${BASE_URL}/goods-image`, data, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
}

/**
 * 删除商品图片
 */
export async function deleteGoodsImageApi(id: string) {
  return requestClient.delete(`${BASE_URL}/goods-image/${id}`);
}

/**
 * 设置商品主图
 */
export async function setGoodsMainImageApi(id: string) {
  return requestClient.post<GoodsImage>(`${BASE_URL}/goods-image/${id}/set-main`);
}

// ============ 批次 API ============

/**
 * 获取批次列表
 */
export async function getBatchListApi(params?: {
  number?: string;
  warehouse_id?: string;
  goods_id?: string;
  is_expired?: boolean;
  is_warning?: boolean;
  page?: number;
  pageSize?: number;
}) {
  return requestClient.get<{
    items: BatchListItem[];
    total: number;
  }>(`${BASE_URL}/batch`, { params });
}

/**
 * 获取批次详情
 */
export async function getBatchDetailApi(id: string) {
  return requestClient.get<Batch>(`${BASE_URL}/batch/${id}`);
}

/**
 * 创建批次
 */
export async function createBatchApi(data: BatchCreate) {
  return requestClient.post<Batch>(`${BASE_URL}/batch`, data);
}

/**
 * 更新批次
 */
export async function updateBatchApi(id: string, data: BatchUpdate) {
  return requestClient.put<Batch>(`${BASE_URL}/batch/${id}`, data);
}

/**
 * 删除批次
 */
export async function deleteBatchApi(id: string) {
  return requestClient.delete(`${BASE_URL}/batch/${id}`);
}

/**
 * 获取即将过期的批次
 */
export async function getExpiringBatchesApi(days: number = 30) {
  return requestClient.get<Batch[]>(`${BASE_URL}/batch/expiring`, {
    params: { days },
  });
}

/**
 * 获取已过期的批次
 */
export async function getExpiredBatchesApi() {
  return requestClient.get<Batch[]>(`${BASE_URL}/batch/expired`);
}

// ============ 库存 API ============

/**
 * 获取库存列表
 */
export async function getInventoryListApi(params?: {
  warehouse_id?: string;
  goods_id?: string;
  has_stock?: boolean;
  page?: number;
  pageSize?: number;
}) {
  return requestClient.get<{
    items: InventoryListItem[];
    total: number;
  }>(`${BASE_URL}/inventory`, { params });
}

/**
 * 获取库存详情
 */
export async function getInventoryDetailApi(id: string) {
  return requestClient.get<Inventory>(`${BASE_URL}/inventory/${id}`);
}

/**
 * 创建库存记录
 */
export async function createInventoryApi(data: InventoryCreate) {
  return requestClient.post<Inventory>(`${BASE_URL}/inventory`, data);
}

/**
 * 更新库存记录
 */
export async function updateInventoryApi(id: string, data: InventoryUpdate) {
  return requestClient.put<Inventory>(`${BASE_URL}/inventory/${id}`, data);
}

/**
 * 删除库存记录
 */
export async function deleteInventoryApi(id: string) {
  return requestClient.delete(`${BASE_URL}/inventory/${id}`);
}

/**
 * 获取仓库库存
 */
export async function getWarehouseInventoryApi(warehouseId: string) {
  return requestClient.get<Inventory[]>(`${BASE_URL}/inventory/warehouse/${warehouseId}`);
}

/**
 * 获取商品在各仓库的库存
 */
export async function getGoodsInventoryInWarehousesApi(goodsId: string) {
  return requestClient.get<Inventory[]>(`${BASE_URL}/inventory/goods/${goodsId}`);
}

/**
 * 获取库存汇总
 */
export async function getInventorySummaryApi() {
  return requestClient.get<InventorySummary[]>(`${BASE_URL}/inventory/summary`);
}

/**
 * 获取库存预警
 */
export async function getInventoryWarningApi() {
  return requestClient.get<Inventory[]>(`${BASE_URL}/inventory/warning`);
}

/**
 * 库存调整
 */
export async function adjustInventoryApi(data: {
  warehouse_id: string;
  goods_id: string;
  quantity: number;
  remark?: string;
  is_opening?: boolean;
  batch_id?: string;
  batch_number?: string;
  supplier_batch_no?: string;
  production_date?: string;
  expiration_date?: string;
}) {
  return requestClient.post(`${BASE_URL}/inventory/adjust`, data);
}

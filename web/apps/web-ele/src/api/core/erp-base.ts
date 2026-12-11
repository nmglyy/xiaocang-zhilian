import { requestClient } from '#/api/request';

/**
 * 浠撳簱鐩稿叧绫诲瀷瀹氫箟
 */
export interface Warehouse {
  id: string;
  number: string;
  name: string;
  manager_id?: string;
  manager_name?: string;
  phone?: string;
  address?: string;
  is_active: boolean;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
}

export interface WarehouseCreateInput {
  number: string;
  name: string;
  manager_id?: string;
  phone?: string;
  address?: string;
  is_active?: boolean;
  remark?: string;
}

export interface WarehouseUpdateInput extends Partial<WarehouseCreateInput> {}

export interface WarehouseListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  name?: string;
  is_active?: boolean;
}

/**
 * POS 闂ㄥ簵鐩稿叧绫诲瀷瀹氫箟
 */
export interface PosStore {
  id: string;
  code: string;
  name: string;
  logo?: string;
  phone?: string;
  address?: string;
  currency?: string;
  is_active: boolean;
  warehouse_id?: string;
  warehouse_name?: string;
  user_ids?: string[];
  user_names?: string[];
  cash_account_id?: string;
  cash_account_name?: string;
  wechat_account_id?: string;
  wechat_account_name?: string;
  alipay_account_id?: string;
  alipay_account_name?: string;
  recharge_enabled?: boolean;
  recharge_min_amount?: number;
  recharge_suggested_amounts?: number[];
  recharge_bonus_rules?: any[];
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
  warehouse_id?: string;
}

/**
 * 瀹㈡埛鐩稿叧绫诲瀷瀹氫箟
 */
export interface Client {
  id: string;
  number: string;
  name: string;
  level: string;
  level_display?: string;
  available_points?: number;
  coupon_count?: number;
  contact?: string;
  phone?: string;
  mobile?: string;
  email?: string;
  address?: string;
  initial_arrears_amount?: number;
  credit_limit?: number;
  initial_amount?: number;
  is_active: boolean;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
}

export interface ClientCreateInput {
  number: string;
  name: string;
  level?: string;
  contact?: string;
  mobile?: string;
  email?: string;
  address?: string;
  initial_arrears_amount?: number;
  credit_limit?: number;
  initial_amount?: number;
  is_active?: boolean;
  remark?: string;
}

export interface ClientUpdateInput extends Partial<ClientCreateInput> {}

export interface ClientListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  name?: string;
  is_active?: boolean;
}

/**
 * 渚涘簲鍟嗙浉鍏崇被鍨嬪畾涔?
 */
export interface Supplier {
  id: string;
  number: string;
  name: string;
  contact?: string;
  mobile?: string;
  email?: string;
  address?: string;
  bank_name?: string;
  bank_account?: string;
  initial_arrears_amount?: number;
  initial_amount?: number;
  credit_limit?: number;
  lead_time_days?: number;
  is_active: boolean;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
}

export interface SupplierCreateInput {
  number: string;
  name: string;
  contact?: string;
  mobile?: string;
  email?: string;
  address?: string;
  bank_name?: string;
  bank_account?: string;
  initial_arrears_amount?: number;
  initial_amount?: number;
  credit_limit?: number;
  lead_time_days?: number;
  is_active?: boolean;
  remark?: string;
}

export interface SupplierUpdateInput extends Partial<SupplierCreateInput> {}

export interface SupplierListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  name?: string;
  is_active?: boolean;
}

/**
 * 缁撶畻璐︽埛鐩稿叧绫诲瀷瀹氫箟
 */
export interface Account {
  id: string;
  number: string;
  name: string;
  type: string;
  holder?: string;
  card_number?: string;
  initial_balance_amount?: number;
  balance_amount?: number;
  is_active: boolean;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
}

export interface AccountCreateInput {
  number: string;
  name: string;
  type: string;
  holder?: string;
  card_number?: string;
  initial_balance_amount?: number;
  is_active?: boolean;
  remark?: string;
}

export interface AccountUpdateInput extends Partial<AccountCreateInput> {}

export interface AccountListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  name?: string;
  type?: string;
  is_active?: boolean;
}

/**
 * 鏀舵敮椤圭洰鐩稿叧绫诲瀷瀹氫箟
 */
export interface ChargeItem {
  id: string;
  name: string;
  type: string;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
}

export interface ChargeItemCreateInput {
  name: string;
  type: string;
  remark?: string;
}

export interface ChargeItemUpdateInput extends Partial<ChargeItemCreateInput> {}

export interface ChargeItemListParams {
  page?: number;
  pageSize?: number;
  name?: string;
  type?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}

// ============ 浠撳簱API ============

/**
 * 鍒涘缓浠撳簱
 */
export async function createWarehouseApi(data: WarehouseCreateInput) {
  return requestClient.post<Warehouse>('/api/core/warehouse', data);
}

/**
 * 鑾峰彇浠撳簱鍒楄〃锛堝垎椤碉級
 */
export async function getWarehouseListApi(params?: WarehouseListParams) {
  return requestClient.get<PaginatedResponse<Warehouse>>('/api/core/warehouse', {
    params,
  });
}

/**
 * 鑾峰彇鎵€鏈変粨搴擄紙涓嶅垎椤碉級
 */
export async function getAllWarehouseApi() {
  return requestClient.get<Warehouse[]>('/api/core/warehouseall');
}

/**
 * 鑾峰彇浠撳簱璇︽儏
 */
export async function getWarehouseDetailApi(warehouseId: string) {
  return requestClient.get<Warehouse>(`/api/core/warehouse/${warehouseId}`);
}

/**
 * 鏇存柊浠撳簱
 */
export async function updateWarehouseApi(
  warehouseId: string,
  data: WarehouseUpdateInput,
) {
  return requestClient.put<Warehouse>(
    `/api/core/warehouse/${warehouseId}`,
    data,
  );
}

/**
 * 鍒犻櫎浠撳簱
 */
export async function deleteWarehouseApi(warehouseId: string) {
  return requestClient.delete<Warehouse>(`/api/core/warehouse/${warehouseId}`);
}

/**
 * 鑾峰彇浠撳簱缂栧彿
 */
export async function getWarehouseNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/warehouse/number');
}

// ============ POS 闂ㄥ簵 API ============

/**
 * 鍒涘缓 POS 闂ㄥ簵
 */
export async function createPosStoreApi(data: PosStoreCreateInput) {
  return requestClient.post<PosStore>('/api/pos/pos-store', data);
}

/**
 * 鑾峰彇 POS 闂ㄥ簵鍒楄〃锛堝垎椤碉級
 */
export async function getPosStoreListApi(params?: PosStoreListParams) {
  return requestClient.get<PaginatedResponse<PosStore>>('/api/pos/pos-store', {
    params,
  });
}

/**
 * 鑾峰彇 POS 闂ㄥ簵璇︽儏
 */
export async function getPosStoreDetailApi(storeId: string) {
  return requestClient.get<PosStore>(`/api/pos/pos-store/${storeId}`);
}

/**
 * 鏇存柊 POS 闂ㄥ簵
 */
export async function updatePosStoreApi(
  storeId: string,
  data: PosStoreUpdateInput,
) {
  return requestClient.put<PosStore>(`/api/pos/pos-store/${storeId}`, data);
}

/**
 * 鍒犻櫎 POS 闂ㄥ簵
 */
export async function deletePosStoreApi(storeId: string) {
  return requestClient.delete<PosStore>(`/api/pos/pos-store/${storeId}`);
}

// ============ 瀹㈡埛API ============

/**
 * 鍒涘缓瀹㈡埛
 */
export async function createClientApi(data: ClientCreateInput) {
  return requestClient.post<Client>('/api/core/client', data);
}

/**
 * 鑾峰彇瀹㈡埛鍒楄〃锛堝垎椤碉級
 */
export async function getClientListApi(params?: ClientListParams) {
  return requestClient.get<PaginatedResponse<Client>>('/api/core/client', {
    params,
  });
}

/**
 * 鑾峰彇鎵€鏈夊鎴凤紙涓嶅垎椤碉級
 */
export async function getAllClientApi() {
  return requestClient.get<Client[]>('/api/core/client-options');
}

/**
 * 鑾峰彇瀹㈡埛璇︽儏
 */
export async function getClientDetailApi(clientId: string) {
  return requestClient.get<Client>(`/api/core/client/${clientId}`);
}

/**
 * 鏇存柊瀹㈡埛
 */
export async function updateClientApi(clientId: string, data: ClientUpdateInput) {
  return requestClient.put<Client>(`/api/core/client/${clientId}`, data);
}

/**
 * 鍒犻櫎瀹㈡埛
 */
export async function deleteClientApi(clientId: string) {
  return requestClient.delete<Client>(`/api/core/client/${clientId}`);
}

/**
 * 鑾峰彇瀹㈡埛缂栧彿
 */
export async function getClientNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/client/number');
}

// ============ 渚涘簲鍟咥PI ============

/**
 * 鍒涘缓渚涘簲鍟?
 */
export async function createSupplierApi(data: SupplierCreateInput) {
  return requestClient.post<Supplier>('/api/core/supplier', data);
}

/**
 * 鑾峰彇渚涘簲鍟嗗垪琛紙鍒嗛〉锛?
 */
export async function getSupplierListApi(params?: SupplierListParams) {
  return requestClient.get<PaginatedResponse<Supplier>>(
    '/api/core/supplier',
    { params },
  );
}

/**
 * 鑾峰彇鎵€鏈変緵搴斿晢锛堜笉鍒嗛〉锛?
 */
export async function getAllSupplierApi() {
  return requestClient.get<Supplier[]>('/api/core/supplier-options');
}

/**
 * 鑾峰彇渚涘簲鍟嗚鎯?
 */
export async function getSupplierDetailApi(supplierId: string) {
  return requestClient.get<Supplier>(`/api/core/supplier/${supplierId}`);
}

/**
 * 鏇存柊渚涘簲鍟?
 */
export async function updateSupplierApi(
  supplierId: string,
  data: SupplierUpdateInput,
) {
  return requestClient.put<Supplier>(
    `/api/core/supplier/${supplierId}`,
    data,
  );
}

/**
 * 鍒犻櫎渚涘簲鍟?
 */
export async function deleteSupplierApi(supplierId: string) {
  return requestClient.delete<Supplier>(`/api/core/supplier/${supplierId}`);
}

/**
 * 鑾峰彇渚涘簲鍟嗙紪鍙?
 */
export async function getSupplierNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/supplier/number');
}

// ============ 缁撶畻璐︽埛API ============

/**
 * 鍒涘缓缁撶畻璐︽埛
 */
export async function createAccountApi(data: AccountCreateInput) {
  return requestClient.post<Account>('/api/core/account', data);
}

/**
 * 鑾峰彇缁撶畻璐︽埛鍒楄〃锛堝垎椤碉級
 */
export async function getAccountListApi(params?: AccountListParams) {
  return requestClient.get<PaginatedResponse<Account>>('/api/core/account', {
    params,
  });
}

/**
 * 鑾峰彇鎵€鏈夌粨绠楄处鎴凤紙涓嶅垎椤碉級
 */
export async function getAllAccountApi() {
  return requestClient.get<Account[]>('/api/core/account-options');
}

/**
 * 鑾峰彇缁撶畻璐︽埛璇︽儏
 */
export async function getAccountDetailApi(accountId: string) {
  return requestClient.get<Account>(`/api/core/account/${accountId}`);
}

/**
 * 鏇存柊缁撶畻璐︽埛
 */
export async function updateAccountApi(accountId: string, data: AccountUpdateInput) {
  return requestClient.put<Account>(`/api/core/account/${accountId}`, data);
}

/**
 * 鍒犻櫎缁撶畻璐︽埛
 */
export async function deleteAccountApi(accountId: string) {
  return requestClient.delete<Account>(`/api/core/account/${accountId}`);
}

/**
 * 鑾峰彇缁撶畻璐︽埛缂栧彿
 */
export async function getAccountNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/account/number');
}

// ============ 鏀舵敮椤圭洰API ============

/**
 * 鍒涘缓鏀舵敮椤圭洰
 */
export async function createChargeItemApi(data: ChargeItemCreateInput) {
  return requestClient.post<ChargeItem>('/api/core/charge-item', data);
}

/**
 * 获取收支项目列表（分页）
 */
export async function getChargeItemListApi(params?: ChargeItemListParams) {
  return requestClient.get<PaginatedResponse<ChargeItem>>(
    '/api/core/charge-item',
    { params },
  );
}

/**
 * 获取所有收支项目（不分页）
 */
export async function getAllChargeItemApi() {
  return requestClient.get<ChargeItem[]>('/api/core/charge-item-options');
}

/**
 * 获取收支项目详情
 */
export async function getChargeItemDetailApi(chargeItemId: string) {
  return requestClient.get<ChargeItem>(`/api/core/charge-item/${chargeItemId}`);
}

/**
 * 更新收支项目
 */
export async function updateChargeItemApi(
  chargeItemId: string,
  data: ChargeItemUpdateInput,
) {
  return requestClient.put<ChargeItem>(
    `/api/core/charge-item/${chargeItemId}`,
    data,
  );
}

/**
 * 删除收支项目
 */
export async function deleteChargeItemApi(chargeItemId: string) {
  return requestClient.delete<ChargeItem>(`/api/core/charge-item/${chargeItemId}`);
}

export interface TaxRate {
  id: string;
  name: string;
  rate: number;
  price_includes_tax: boolean;
  is_active: boolean;
  remark?: string;
}

export interface TaxRateCreateInput {
  name: string;
  rate: number;
  price_includes_tax?: boolean;
  is_active?: boolean;
  remark?: string;
}

export interface TaxRateListParams {
  page?: number;
  pageSize?: number;
  name?: string;
  is_active?: boolean;
}

export async function getTaxRateListApi(params?: TaxRateListParams) {
  return requestClient.get<PaginatedResponse<TaxRate>>('/api/core/tax-rate', { params });
}

export async function getTaxRateOptionsApi() {
  return requestClient.get<TaxRate[]>('/api/core/tax-rate-options');
}

export async function createTaxRateApi(data: TaxRateCreateInput) {
  return requestClient.post<TaxRate>('/api/core/tax-rate', data);
}

export async function updateTaxRateApi(id: string, data: Partial<TaxRateCreateInput>) {
  return requestClient.put<TaxRate>(`/api/core/tax-rate/${id}`, data);
}

export async function deleteTaxRateApi(id: string) {
  return requestClient.delete<TaxRate>(`/api/core/tax-rate/${id}`);
}

/**
 * 搴撳瓨鐩稿叧绫诲瀷瀹氫箟
 */
export interface Inventory {
  id: string;
  warehouse_id: string;
  warehouse_name?: string;
  goods_id: string;
  goods_name?: string;
  goods_specification?: string;
  total_quantity: number;
  initial_quantity: number;
  has_stock: boolean;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
}

export interface InventoryListParams {
  page?: number;
  pageSize?: number;
  warehouse_id?: string;
  goods_id?: string;
  has_stock?: boolean;
}

/**
 * 鎵规鐩稿叧绫诲瀷瀹氫箟
 */
export interface Batch {
  id: string;
  number: string;
  goods_id: string;
  goods_name?: string;
  goods_specification?: string;
  warehouse_id: string;
  warehouse_name?: string;
  production_date?: string;
  expiry_date?: string;
  initial_quantity: number;
  remain_quantity: number;
  has_stock: boolean;
  status: string;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
}

export interface BatchListParams {
  page?: number;
  pageSize?: number;
  number?: string;
  goods_id?: string;
  warehouse_id?: string;
  has_stock?: boolean;
  status?: string;
}

// ============ 搴撳瓨API ============

/**
 * 鑾峰彇搴撳瓨鍒楄〃锛堝垎椤碉級
 */
export async function getInventoryListApi(params?: InventoryListParams) {
  return requestClient.get<PaginatedResponse<Inventory>>('/api/core/inventory', {
    params,
  });
}

/**
 * 鑾峰彇搴撳瓨璇︽儏
 */
export async function getInventoryDetailApi(inventoryId: string) {
  return requestClient.get<Inventory>(`/api/core/inventory/${inventoryId}`);
}

// ============ 鎵规API ============

/**
 * 鑾峰彇鎵规鍒楄〃锛堝垎椤碉級
 */
export async function getBatchListApi(params?: BatchListParams) {
  return requestClient.get<PaginatedResponse<Batch>>('/api/core/batch', {
    params,
  });
}

/**
 * 鑾峰彇鎵规璇︽儏
 */
export async function getBatchDetailApi(batchId: string) {
  return requestClient.get<Batch>(`/api/core/batch/${batchId}`);
}

/**
 * 鑾峰彇鎵€鏈夋壒娆★紙涓嶅垎椤碉級
 */
export async function getAllBatchApi() {
  return requestClient.get<Batch[]>('/api/core/batch/get/all');
}

/**
 * 鍟嗗搧鐩稿叧绫诲瀷瀹氫箟
 */
export interface GoodsItem {
  id: string;
  number: string;
  name: string;
  spec?: string;
  specification?: string;
  unit_id?: string;
  unit_name?: string;
  category_id?: string;
  category_name?: string;
  enable_batch_control?: boolean;
  purchase_price?: number;
  retail_price?: number;
  input_tax_id?: string;
  input_tax_rate?: number;
  input_price_includes_tax?: boolean;
  output_tax_id?: string;
  output_tax_rate?: number;
  output_price_includes_tax?: boolean;
  sale_price?: number;
  stock_quantity?: number;
  min_stock?: number;
  max_stock?: number;
  can_sale?: boolean;
  can_purchase?: boolean;
  can_produce?: boolean;
  is_active: boolean;
  remark?: string;
  sys_create_datetime?: string;
  sys_update_datetime?: string;
}

// ============ 鍟嗗搧API ============

/**
 * 鑾峰彇鍟嗗搧鍒楄〃锛堝垎椤碉級
 */
export async function getGoodsListApi(params?: {
  page?: number;
  pageSize?: number;
  number?: string;
  name?: string;
  category_id?: string;
  is_active?: boolean;
  can_sale?: boolean;
  can_purchase?: boolean;
  can_produce?: boolean;
}) {
  return requestClient.get<PaginatedResponse<GoodsItem>>('/api/core/goods', {
    params,
  });
}

/**
 * 鑾峰彇鎵€鏈夊晢鍝侊紙涓嶅垎椤碉級
 */
export async function getAllGoodsApi(params?: {
  can_sale?: boolean;
  can_purchase?: boolean;
  can_produce?: boolean;
}) {
  return requestClient.get<GoodsItem[]>('/api/core/goods-all', { params });
}

/**
 * 鑾峰彇鍟嗗搧璇︽儏
 */
export async function getGoodsDetailApi(goodsId: string) {
  return requestClient.get<GoodsItem>(`/api/core/goods/${goodsId}`);
}

/**
 * 鑾峰彇渚涘簲鍟嗛€夐」锛堢敤浜庝笅鎷夐€夋嫨锛?
 */
export async function getSupplierOptionsApi() {
  const list = await requestClient.get<Supplier[]>('/api/core/supplier-options');
  return (list || []).map((s) => ({ id: s.id, name: s.name }));
}

/**
 * 鑾峰彇浠撳簱閫夐」锛堢敤浜庝笅鎷夐€夋嫨锛?
 */
export async function getWarehouseOptionsApi() {
  const list = await requestClient.get<Warehouse[]>('/api/core/warehouseall');
  return (list || []).map((w) => ({ id: w.id, name: w.name }));
}

/**
 * 鑾峰彇缁撶畻璐︽埛閫夐」锛堢敤浜庝笅鎷夐€夋嫨锛?
 */
export async function getAccountOptionsApi() {
  const list = await requestClient.get<Account[]>('/api/core/account-options');
  return (list || []).map((a) => ({ id: a.id, name: a.name }));
}





import { requestClient } from '#/api/request';

/**
 * 销售报表统计
 */
export interface SalesReportStatistics {
  sales_count: number;
  sales_quantity: number;
  sales_amount: number;
}

/**
 * 销售报表明细
 */
export interface SalesReportDetail {
  id: string;
  order_number: string;
  order_date: string;
  goods_number: string;
  goods_name: string;
  goods_spec?: string;
  category_name?: string;
  unit_name?: string;
  quantity: number;
  price: number;
  amount: number;
  client_name?: string;
  warehouse_name?: string;
  creator_name?: string;
  create_time: string;
}

/**
 * 销售商品汇总
 */
export interface SalesReportGoodsSummary {
  goods_number: string;
  goods_name: string;
  goods_spec?: string;
  category_name?: string;
  unit_name?: string;
  total_quantity: number;
  total_amount: number;
  min_price: number;
  avg_price: number;
  max_price: number;
}

/**
 * 采购报表统计
 */
export interface PurchaseReportStatistics {
  purchase_count: number;
  purchase_quantity: number;
  purchase_amount: number;
}

/**
 * 采购报表明细
 */
export interface PurchaseReportDetail {
  id: string;
  order_number: string;
  order_date: string;
  goods_number: string;
  goods_name: string;
  goods_spec?: string;
  category_name?: string;
  unit_name?: string;
  quantity: number;
  price: number;
  amount: number;
  supplier_name?: string;
  warehouse_name?: string;
  creator_name?: string;
  create_time: string;
}

/**
 * 采购商品汇总
 */
export interface PurchaseReportGoodsSummary {
  goods_number: string;
  goods_name: string;
  goods_spec?: string;
  category_name?: string;
  unit_name?: string;
  total_quantity: number;
  total_amount: number;
  min_price: number;
  avg_price: number;
  max_price: number;
}

/**
 * 库存报表
 */
export interface StockReport {
  id: string;
  warehouse_name: string;
  goods_number: string;
  goods_name: string;
  goods_spec?: string;
  category_name?: string;
  unit_name?: string;
  quantity: number;
  has_stock: boolean;
}

/**
 * 财务统计
 */
export interface FinanceStatistics {
  sales_amount: number;
  purchase_amount: number;
  received_amount: number;
  paid_amount: number;
}

/**
 * 收款记录
 */
export interface ReceiptRecord {
  id: string;
  number: string;
  client_name?: string;
  handler_name?: string;
  receipt_date: string;
  amount: number;
  remark?: string;
}

/**
 * 付款记录
 */
export interface PaymentRecord {
  id: string;
  number: string;
  supplier_name?: string;
  handler_name?: string;
  payment_date: string;
  amount: number;
  remark?: string;
}

/**
 * 批次报表
 */
export interface BatchReport {
  id: string;
  number: string;
  goods_number: string;
  goods_name: string;
  warehouse_name: string;
  initial_quantity: number;
  remain_quantity: number;
  has_stock: boolean;
  production_date?: string;
  expiry_date?: string;
  status: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
}

// ============ 销售报表 API ============

/**
 * 获取销售报表统计
 */
export async function getSalesReportStatisticsApi(params?: {
  start_date?: string;
  end_date?: string;
  category_id?: string;
}) {
  return requestClient.get<SalesReportStatistics>('/api/core/report/sales/statistics', { params });
}

/**
 * 获取销售报表明细
 */
export async function getSalesReportDetailsApi(params?: {
  page?: number;
  pageSize?: number;
  start_date?: string;
  end_date?: string;
  category_id?: string;
}) {
  return requestClient.get<PaginatedResponse<SalesReportDetail>>('/api/core/report/sales/details', { params });
}

/**
 * 获取销售商品汇总
 */
export async function getSalesReportByGoodsApi(params?: {
  page?: number;
  pageSize?: number;
  start_date?: string;
  end_date?: string;
  category_id?: string;
}) {
  return requestClient.get<PaginatedResponse<SalesReportGoodsSummary>>('/api/core/report/sales/by-goods', { params });
}

// ============ 采购报表 API ============

/**
 * 获取采购报表统计
 */
export async function getPurchaseReportStatisticsApi(params?: {
  start_date?: string;
  end_date?: string;
  category_id?: string;
}) {
  return requestClient.get<PurchaseReportStatistics>('/api/core/report/purchase/statistics', { params });
}

/**
 * 获取采购报表明细
 */
export async function getPurchaseReportDetailsApi(params?: {
  page?: number;
  pageSize?: number;
  start_date?: string;
  end_date?: string;
  category_id?: string;
}) {
  return requestClient.get<PaginatedResponse<PurchaseReportDetail>>('/api/core/report/purchase/details', { params });
}

/**
 * 获取采购商品汇总
 */
export async function getPurchaseReportByGoodsApi(params?: {
  page?: number;
  pageSize?: number;
  start_date?: string;
  end_date?: string;
  category_id?: string;
}) {
  return requestClient.get<PaginatedResponse<PurchaseReportGoodsSummary>>('/api/core/report/purchase/by-goods', { params });
}

// ============ 库存报表 API ============

/**
 * 获取库存报表
 */
export async function getStockReportApi(params?: {
  page?: number;
  pageSize?: number;
  warehouse_id?: string;
  goods_id?: string;
  has_stock?: boolean;
}) {
  return requestClient.get<PaginatedResponse<StockReport>>('/api/core/report/stock', { params });
}

// ============ 财务统计 API ============

/**
 * 获取财务统计
 */
export async function getFinanceStatisticsApi(params?: {
  start_date?: string;
  end_date?: string;
}) {
  return requestClient.get<FinanceStatistics>('/api/core/report/finance/statistics', { params });
}

/**
 * 获取销售收款记录
 */
export async function getReceiptRecordsApi(params?: {
  page?: number;
  pageSize?: number;
  start_date?: string;
  end_date?: string;
  client_id?: string;
}) {
  return requestClient.get<PaginatedResponse<ReceiptRecord>>('/api/core/report/finance/receipts', { params });
}

/**
 * 获取采购付款记录
 */
export async function getPaymentRecordsApi(params?: {
  page?: number;
  pageSize?: number;
  start_date?: string;
  end_date?: string;
  supplier_id?: string;
}) {
  return requestClient.get<PaginatedResponse<PaymentRecord>>('/api/core/report/finance/payments', { params });
}

// ============ 批次报表 API ============

/**
 * 获取批次报表
 */
export async function getBatchReportApi(params?: {
  page?: number;
  pageSize?: number;
  warehouse_id?: string;
  goods_id?: string;
  has_stock?: boolean;
  status?: string;
}) {
  return requestClient.get<PaginatedResponse<BatchReport>>('/api/core/report/batch', { params });
}

// ============ 毛利报表 API ============

export interface GrossMarginStatistics {
  sales_count: number;
  sales_quantity: number;
  sales_amount: number;
  cost_amount: number;
  gross_profit: number;
  gross_margin_rate: number;
}

export interface GrossMarginDetail {
  id: string;
  order_number: string;
  out_date: string;
  goods_number?: string;
  goods_name?: string;
  client_name?: string;
  warehouse_name?: string;
  quantity: number;
  sell_price: number;
  cost_price: number;
  sales_amount: number;
  cost_amount: number;
  gross_profit: number;
  gross_margin_rate: number;
}

export interface GrossMarginGoodsSummary {
  goods_id: string;
  goods_number?: string;
  goods_name?: string;
  quantity: number;
  sales_amount: number;
  cost_amount: number;
  gross_profit: number;
  gross_margin_rate: number;
}

export async function getGrossMarginStatisticsApi(params?: {
  start_date?: string;
  end_date?: string;
  category_id?: string;
  client_id?: string;
  warehouse_id?: string;
}) {
  return requestClient.get<GrossMarginStatistics>(
    '/api/core/report/gross-margin/statistics',
    { params },
  );
}

export async function getGrossMarginDetailsApi(params?: {
  page?: number;
  pageSize?: number;
  start_date?: string;
  end_date?: string;
  category_id?: string;
  client_id?: string;
  warehouse_id?: string;
}) {
  return requestClient.get<PaginatedResponse<GrossMarginDetail>>(
    '/api/core/report/gross-margin/details',
    { params },
  );
}

export async function getGrossMarginByGoodsApi(params?: {
  page?: number;
  pageSize?: number;
  start_date?: string;
  end_date?: string;
  category_id?: string;
  client_id?: string;
  warehouse_id?: string;
}) {
  return requestClient.get<PaginatedResponse<GrossMarginGoodsSummary>>(
    '/api/core/report/gross-margin/by-goods',
    { params },
  );
}

/** 账龄往来单位汇总 */
export interface AgingPartner {
  partner_id: string;
  partner_number?: string;
  partner_name?: string;
  opening_amount: number;
  within_30: number;
  within_60: number;
  within_90: number;
  over_90: number;
  total_amount: number;
  advance_amount?: number;
  net_amount?: number;
}

/** 账龄合计 */
export interface AgingSummary {
  partner_count: number;
  opening_amount: number;
  within_30: number;
  within_60: number;
  within_90: number;
  over_90: number;
  total_amount: number;
  advance_amount?: number;
  net_amount?: number;
}

export type AgingQueryParams = {
  as_of_date?: string;
  partner_id?: string;
  only_with_balance?: boolean;
};

/** S53：账龄导出 CSV（与列表同口径，带当前截止日期/往来单位/仅有余额） */
export async function exportAgingApi(
  direction: 'payable' | 'receivable',
  params?: AgingQueryParams,
): Promise<Blob> {
  return requestClient.get<Blob>(`/api/core/report/aging/${direction}/export`, {
    params,
    responseType: 'blob',
  });
}

export async function getReceivableAgingApi(params?: AgingQueryParams) {
  return requestClient.get<AgingPartner[]>('/api/core/report/aging/receivable', {
    params,
  });
}

export async function getReceivableAgingSummaryApi(params?: AgingQueryParams) {
  return requestClient.get<AgingSummary>(
    '/api/core/report/aging/receivable/summary',
    { params },
  );
}

export async function getPayableAgingApi(params?: AgingQueryParams) {
  return requestClient.get<AgingPartner[]>('/api/core/report/aging/payable', {
    params,
  });
}

export async function getPayableAgingSummaryApi(params?: AgingQueryParams) {
  return requestClient.get<AgingSummary>(
    '/api/core/report/aging/payable/summary',
    { params },
  );
}

export interface OverdueAlertPreview {
  title: string;
  content: string;
  recipient_count: number;
  summary: {
    threshold_days: number;
    receivable: {
      partner_count: number;
      document_count: number;
      amount: string;
      max_age: number;
    };
    payable: {
      partner_count: number;
      document_count: number;
      amount: string;
      max_age: number;
    };
  };
}

/** S43：逾期预警推送预览（只返回文案，不实际发送） */
export async function getOverdueAlertPreviewApi(
  days = 30,
): Promise<OverdueAlertPreview> {
  return requestClient.get('/api/core/report/aging/overdue-preview', {
    params: { days },
  });
}

/** 账龄单据明细 */
export interface AgingDocument {
  doc_type: 'opening' | 'sales_out' | 'purchase_in' | string;
  doc_id?: string;
  doc_number?: string;
  doc_date?: string;
  partner_id: string;
  partner_name?: string;
  total_amount: number;
  settled_amount: number;
  balance_amount: number;
  age_days: number;
  bucket: string;
  bucket_label: string;
  status?: string;
}

export type AgingDetailQueryParams = {
  as_of_date?: string;
  partner_id: string;
  bucket?: string;
};

export async function getReceivableAgingDetailsApi(
  params: AgingDetailQueryParams,
) {
  return requestClient.get<AgingDocument[]>(
    '/api/core/report/aging/receivable/details',
    { params },
  );
}

export async function getPayableAgingDetailsApi(params: AgingDetailQueryParams) {
  return requestClient.get<AgingDocument[]>(
    '/api/core/report/aging/payable/details',
    { params },
  );
}

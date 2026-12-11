import { requestClient } from '#/api/request';

export interface DashboardOverview {
  today_sales_amount: number;
  today_purchase_amount: number;
  today_receipt_amount: number;
  today_payment_amount: number;
  inventory_amount: number;
  inventory_quantity: number;
  receivable_amount: number;
  payable_amount: number;
  todo_count: number;
  sales_order_count: number;
  purchase_order_count: number;
}

export interface DashboardWarningCard {
  key: string;
  title: string;
  count: number;
  description: string;
}

export interface DashboardWarningItem {
  key: string;
  title: string;
  business_number?: string;
  business_name: string;
  secondary_text?: string;
  value: string;
}

export interface DashboardWarnings {
  cards: DashboardWarningCard[];
  items: DashboardWarningItem[];
}

export interface DashboardWarningDetail {
  key: string;
  title: string;
  business_number?: string;
  business_name: string;
  warehouse_name?: string;
  secondary_text?: string;
  value: string;
  threshold?: string;
  status_text?: string;
}

export interface DashboardTodoItem {
  ticket_id: string;
  title: string;
  workflow_name: string;
  state_name: string;
  business_type?: string;
  business_id?: string;
  business_number?: string;
  business_status?: string;
  applicant?: string;
  created_at?: string;
}

export interface DashboardTodos {
  items: DashboardTodoItem[];
}

export interface DashboardTrendPoint {
  date: string;
  sales_amount: number;
  purchase_amount: number;
  receipt_amount: number;
  payment_amount: number;
}

export interface DashboardTrends {
  days: number;
  points: DashboardTrendPoint[];
}

export interface DashboardRankingItem {
  label: string;
  amount: number;
  quantity: number;
}

export interface DashboardRankings {
  top_goods: DashboardRankingItem[];
  top_clients: DashboardRankingItem[];
  top_suppliers: DashboardRankingItem[];
}

export function getDashboardOverviewApi() {
  return requestClient.get<DashboardOverview>('/api/core/erp/dashboard/overview');
}

export function getDashboardWarningsApi() {
  return requestClient.get<DashboardWarnings>('/api/core/erp/dashboard/warnings');
}

export function getDashboardWarningDetailsApi(params?: {
  key?: string;
  page?: number;
  pageSize?: number;
}) {
  return requestClient.get<{ items: DashboardWarningDetail[]; total: number }>('/api/core/erp/dashboard/warning-details', {
    params,
  });
}

export function getDashboardTodosApi(params?: { limit?: number }) {
  return requestClient.get<DashboardTodos>('/api/core/erp/dashboard/todos', { params });
}

export function getDashboardTrendsApi(params?: { days?: number }) {
  return requestClient.get<DashboardTrends>('/api/core/erp/dashboard/trends', { params });
}

export function getDashboardRankingsApi(params?: { limit?: number }) {
  return requestClient.get<DashboardRankings>('/api/core/erp/dashboard/rankings', { params });
}

import { requestClient } from '#/api/request';

const BASE = '/api/core/inventory-health';

export interface InventoryHealthMetrics {
  sell_through_rate: number;
  moving_sku: number;
  total_sku: number;
  turnover_days: null | number;
  avg_dos: null | number;
  stale_amount: number;
  stale_amount_ratio: number;
  stock_amount: number;
  sold_cost: number;
}

export interface AgeBucket {
  key: string;
  label: string;
  sku_count: number;
  amount: number;
  amount_ratio: number;
}

export interface InventoryHealthOverview {
  days: number;
  stale_days: number;
  start_date: string;
  end_date: string;
  warehouse_id?: null | string;
  category_id?: null | string;
  metrics: InventoryHealthMetrics;
  age_distribution: AgeBucket[];
}

export interface DrilldownItem {
  id?: null | string;
  name: string;
  sku_count: number;
  moving_sku: number;
  sell_through_rate: number;
  stock_amount: number;
  sold_amount: number;
  stale_amount: number;
  stale_amount_ratio: number;
  // sku level fields
  goods_id?: string;
  goods_number?: string;
  goods_name?: string;
  goods_spec?: string;
  category_name?: string;
  unit_name?: string;
  stock_qty?: number;
  sold_qty?: number;
  is_moving?: boolean;
  dos?: null | number;
  turnover_days?: null | number;
  age_days?: null | number;
  last_flow_date?: null | string;
  is_stale?: boolean;
}

export interface InventoryHealthDrilldown {
  level: 'category' | 'sku' | 'warehouse';
  items: DrilldownItem[];
  note?: string;
}

export interface SkuHealthRow {
  goods_id: string;
  goods_number: string;
  goods_name: string;
  goods_spec?: string;
  category_name?: string;
  unit_name?: string;
  stock_qty: number;
  stock_amount: number;
  sold_qty: number;
  sold_amount: number;
  is_moving: boolean;
  dos: null | number;
  turnover_days: null | number;
  age_days: null | number;
  last_flow_date: null | string;
  is_stale: boolean;
}

export interface InventoryHealthTopLists {
  days: number;
  limit: number;
  high_moving: SkuHealthRow[];
  low_moving: SkuHealthRow[];
  low_moving_high_stock: SkuHealthRow[];
}

export interface InventoryHealthQuery {
  days?: number;
  warehouse_id?: string;
  category_id?: string;
  stale_days?: number;
  level?: 'category' | 'sku' | 'warehouse';
  limit?: number;
}

export async function getInventoryHealthOverviewApi(params?: InventoryHealthQuery) {
  return requestClient.get<InventoryHealthOverview>(`${BASE}/overview`, { params });
}

export async function getInventoryHealthDrilldownApi(params?: InventoryHealthQuery) {
  return requestClient.get<InventoryHealthDrilldown>(`${BASE}/drilldown`, { params });
}

export async function getInventoryHealthTopListsApi(params?: InventoryHealthQuery) {
  return requestClient.get<InventoryHealthTopLists>(`${BASE}/top-lists`, { params });
}

export interface InventoryHealthAlertRules {
  days: number;
  stale_days: number;
  dos_low_yellow: number;
  dos_low_red: number;
  dos_high_yellow: number;
  dos_high_red: number;
  age_yellow: number;
  age_red: number;
  stale_amount_yellow: number;
  stale_amount_red: number;
  target_dos: number;
  due_days_red: number;
  due_days_yellow: number;
  default_lead_time_days?: number;
  default_safety_days?: number;
}

export interface InventoryHealthAlertJump {
  path: string;
  query: Record<string, string>;
  label: string;
}

export interface InventoryHealthAlertItem {
  id: string;
  level: 'red' | 'yellow';
  action: string;
  action_label: string;
  reason_tags: string[];
  status: string;
  goods_id: string;
  goods_number: string;
  goods_name: string;
  category_name?: string;
  warehouse_id?: null | string;
  warehouse_name?: string;
  owner_id?: null | string;
  owner_name?: string;
  due_date?: null | string;
  suggest_qty: number;
  stock_qty?: number;
  stock_amount?: number;
  dos?: null | number;
  age_days?: null | number;
  period_days: number;
  remark?: string;
  last_detected_at?: string;
  jump: InventoryHealthAlertJump;
}

export interface InventoryHealthAlertList {
  cards: {
    red: number;
    yellow: number;
    replenish: number;
    clear: number;
    open: number;
    doing: number;
  };
  total: number;
  page: number;
  page_size: number;
  items: InventoryHealthAlertItem[];
}

export async function getInventoryHealthAlertRulesApi() {
  return requestClient.get<InventoryHealthAlertRules>(`${BASE}/alert-rules`);
}

export async function updateInventoryHealthAlertRulesApi(
  data: Partial<InventoryHealthAlertRules>,
) {
  return requestClient.put<InventoryHealthAlertRules>(`${BASE}/alert-rules`, data);
}

export async function getInventoryHealthAlertsApi(params?: {
  status?: string;
  level?: string;
  action?: string;
  warehouse_id?: string;
  page?: number;
  page_size?: number;
}) {
  return requestClient.get<InventoryHealthAlertList>(`${BASE}/alerts`, { params });
}

export async function refreshInventoryHealthAlertsApi(data?: {
  days?: number;
  warehouse_id?: string;
  category_id?: string;
}) {
  return requestClient.post<{
    created: number;
    updated: number;
    resolved: number;
    active: number;
    days: number;
  }>(`${BASE}/alerts/refresh`, data || {});
}

export async function updateInventoryHealthAlertApi(
  id: string,
  data: {
    status?: string;
    owner_id?: string;
    remark?: string;
    due_date?: string;
  },
) {
  return requestClient.put<InventoryHealthAlertItem>(`${BASE}/alerts/${id}`, data);
}

export interface ReplenishmentItem {
  goods_id: string;
  goods_number?: string;
  goods_name?: string;
  category_name?: string;
  warehouse_id?: null | string;
  warehouse_name?: string;
  stock_qty: number;
  sold_qty: number;
  daily_qty: number;
  dos: null | number;
  available_dos?: null | number;
  target_dos: number;
  lead_time_days?: number;
  safety_days?: number;
  cover_days?: number;
  rop?: number;
  suggest_qty: number;
  in_transit_qty: number;
  net_gap: number;
  near_expiry_qty: number;
  pause_replenish: boolean;
  need_purchase: boolean;
  reason_tags: string[];
  jump: InventoryHealthAlertJump;
}

export interface ReplenishmentList {
  days: number;
  target_dos: number;
  default_lead_time_days?: number;
  default_safety_days?: number;
  pause_near_expiry_days: number;
  total: number;
  need_purchase_count: number;
  paused_count: number;
  covered_by_transit_count: number;
  items: ReplenishmentItem[];
}

export interface ExpiryBand {
  key: string;
  label: string;
  batch_count: number;
  qty: number;
  sku_count: number;
}

export interface ExpiryRiskItem {
  batch_id: string;
  batch_number?: string;
  goods_id: string;
  goods_number?: string;
  goods_name?: string;
  category_name?: string;
  warehouse_id?: null | string;
  warehouse_name?: string;
  remain_quantity: number;
  expiration_date?: null | string;
  remain_days: number;
  band: string;
  pause_replenish: boolean;
}

export interface ExpiryRiskOverview {
  as_of: string;
  bands: ExpiryBand[];
  critical_items: ExpiryRiskItem[];
  risk_items: ExpiryRiskItem[];
  pause_replenish_hint?: string;
}

export async function getReplenishmentListApi(params?: InventoryHealthQuery & {
  pause_near_expiry_days?: number;
}) {
  return requestClient.get<ReplenishmentList>(`${BASE}/replenishment`, { params });
}

export async function getExpiryRiskOverviewApi(params?: {
  warehouse_id?: string;
  category_id?: string;
  limit?: number;
}) {
  return requestClient.get<ExpiryRiskOverview>(`${BASE}/expiry-risk`, { params });
}

export interface ReplenishToPurchaseItem {
  goods_id: string;
  warehouse_id: string;
  qty: number;
  supplier_id?: string;
}

export interface ReplenishToPurchaseResult {
  created: Array<{
    id: string;
    number: string;
    supplier_id: string;
    warehouse_id: string;
    items_count: number;
    total_amount: number;
    appended?: boolean;
  }>;
  skipped: Array<{
    goods_id: string;
    warehouse_id?: null | string;
    qty: number;
    goods_number?: null | string;
    goods_name?: null | string;
    reason: string;
  }>;
}

export async function replenishmentToPurchaseApi(data: {
  items: ReplenishToPurchaseItem[];
  default_supplier_id?: string;
}) {
  return requestClient.post<ReplenishToPurchaseResult>(
    `${BASE}/replenishment/to-purchase`,
    data,
  );
}

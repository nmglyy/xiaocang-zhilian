// ==================== S44 待办中心 ====================

import { requestClient } from '#/api/request';

export interface TodoItem {
  key: string;
  title: string;
  /** 待办条数（财务为逾期客商数，对账为差异行数） */
  count: number;
  /** 财务项才有金额 */
  amount?: string;
  detail: string;
  severity: 'danger' | 'info' | 'warning';
  /** 前端路由，点击跳转处理 */
  link: string;
}

export interface TodoGroup {
  key: string;
  title: string;
  subtitle: string;
  total: number;
  /** true 表示该组已按当前用户过滤（目前只有 ECN 有责任人字段） */
  personalized: boolean;
  items: TodoItem[];
}

export interface TodoCenter {
  generated_at: string;
  threshold: {
    stale_days: number;
    overdue_days: number;
  };
  scope: 'all' | 'mine';
  total_count: number;
  groups: TodoGroup[];
  /** 因菜单授权被隐藏的分组 */
  hidden_groups: string[];
  /** 分组全被裁掉：要和「真的没有待办」区分 */
  no_permission: boolean;
}

export async function getTodoCenterApi(params?: {
  overdue_days?: number;
  scope?: 'all' | 'mine';
  stale_days?: number;
}): Promise<TodoCenter> {
  return requestClient.get('/api/core/todo-center', { params });
}

export interface TodoDetailRow {
  id: null | string;
  cells: string[];
}

export interface TodoDetail {
  key: string;
  title: string;
  total: number;
  truncated: boolean;
  columns: string[];
  rows: TodoDetailRow[];
  /** 目前只有 ECN 类目返回 ['complete']，表示可在抽屉内直接标记完成 */
  actions: string[];
}

export async function getTodoDetailApi(params: {
  key: string;
  limit?: number;
  overdue_days?: number;
  scope?: 'all' | 'mine';
  stale_days?: number;
}): Promise<TodoDetail> {
  return requestClient.get('/api/core/todo-center/detail', { params });
}

/** S52：明细导出 CSV（与抽屉同口径，limit 放大到 500） */
export async function exportTodoDetailApi(params: {
  key: string;
  limit?: number;
  overdue_days?: number;
  scope?: 'all' | 'mine';
  stale_days?: number;
}): Promise<Blob> {
  return requestClient.get<Blob>('/api/core/todo-center/detail/export', {
    params,
    responseType: 'blob',
  });
}

export interface TodoTrendPoint {
  date: string;
  total: number;
  groups: Record<string, number>;
  items: Record<string, number>;
}

export interface TodoTrend {
  days: number;
  points: TodoTrendPoint[];
  summary: {
    latest: null | TodoTrendPoint;
    earliest: null | TodoTrendPoint;
    point_count: number;
    delta_day: null | number;
    delta_week: null | number;
    /** down = 积压减少（好事）；up = 积压扩大；unknown = 点数不足 */
    direction: 'down' | 'flat' | 'unknown' | 'up';
  };
}

/** 待办趋势（只读，返回已采集的快照点，缺数据不补零） */
export async function getTodoTrendApi(days = 14): Promise<TodoTrend> {
  return requestClient.get('/api/core/todo-center/trend', { params: { days } });
}

export interface TodoSnapshotResult {
  snapshot_date: string;
  total_count: number;
  group_totals: Record<string, number>;
  created: boolean;
  generated_at: string;
}

/** 手动采集一次今日快照（同一天重复采集会覆盖） */
export async function captureTodoSnapshotApi(): Promise<TodoSnapshotResult> {
  return requestClient.post('/api/core/todo-center/snapshot');
}

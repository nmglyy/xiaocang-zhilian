import { requestClient } from '#/api/request';

export interface LoadDay {
  date: string;
  available_hours: number;
  planned_hours: number;
  load_rate: number;
  overloaded: boolean;
}

export interface LoadCenter {
  work_center_id: string;
  work_center_number: string;
  work_center_name: string;
  daily_capacity: number;
  shift_count: number;
  efficiency: number;
  days: LoadDay[];
}

export interface LoadView {
  start_date: string;
  end_date: string;
  centers: LoadCenter[];
}

export interface ScheduleRun {
  id: string;
  number: string;
  mode: string;
  mode_display?: string;
  status: string;
  status_display?: string;
  start_date?: string;
  work_order_count: number;
  op_count: number;
  delayed_count: number;
  earliest_feasible_date?: string | null;
  message?: string;
  detail?: any;
}

export async function getScheduleLoadApi(params?: {
  start_date?: string;
  end_date?: string;
  work_center_id?: string;
}) {
  return requestClient.get<LoadView>('/api/core/schedule/load', { params });
}

export async function getScheduleRunsApi() {
  return requestClient.get<ScheduleRun[]>('/api/core/schedule/runs');
}

export async function runScheduleApi(data: {
  mode: 'forward' | 'backward' | 'insert';
  start_date?: string;
  due_date?: string;
  work_order_ids?: string[];
  insert_work_order_id?: string;
  insert_priority?: number;
  horizon_days?: number;
}) {
  return requestClient.post<ScheduleRun>('/api/core/schedule/run', data);
}

export async function getWorkOrderScheduleApi(woId: string) {
  return requestClient.get(`/api/core/schedule/work-order/${woId}`);
}

export async function setWorkOrderPriorityApi(woId: string, schedule_priority: number) {
  return requestClient.put(`/api/core/schedule/work-order/${woId}/priority`, {
    schedule_priority,
  });
}

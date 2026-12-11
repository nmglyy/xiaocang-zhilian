import { requestClient } from '#/api/request';

function normalizeList<T>(data: any): T[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

export interface Workshop {
  id: string;
  number: string;
  name: string;
  is_active: boolean;
  remark?: string | null;
}

export interface WorkCenter {
  id: string;
  number: string;
  name: string;
  workshop_id?: string | null;
  workshop_name?: string | null;
  daily_capacity: number;
  shift_count: number;
  efficiency: number;
  is_outsource: boolean;
  is_active: boolean;
  remark?: string | null;
}

export interface RoutingOp {
  id?: string;
  seq: number;
  name: string;
  work_center_id?: string | null;
  work_center_number?: string;
  work_center_name?: string;
  std_hours: number;
  is_outsource?: boolean;
  remark?: string | null;
}

export interface Routing {
  id: string;
  number: string;
  product_id: string;
  product_number?: string;
  product_name?: string;
  version: string;
  is_active: boolean;
  remark?: string | null;
  ops_count?: number;
  ops?: RoutingOp[];
}

export interface WorkCalendarDay {
  id?: string;
  day_date: string;
  day_type: string;
  day_type_display?: string;
  shift_count?: number;
  remark?: string | null;
}

export interface WorkCalendar {
  id: string;
  number: string;
  name: string;
  is_default: boolean;
  is_active: boolean;
  remark?: string | null;
  days_count?: number;
  days?: WorkCalendarDay[];
}

export async function getWorkshopAllApi() {
  return requestClient.get<Workshop[]>('/api/core/workshop/all');
}

export async function createWorkshopApi(data: Partial<Workshop>) {
  return requestClient.post<Workshop>('/api/core/workshop', data);
}

export async function getWorkCenterListApi(params?: Record<string, any>) {
  const data = await requestClient.get<any>('/api/core/work-center', { params });
  return normalizeList<WorkCenter>(data);
}

export async function getWorkCenterAllApi() {
  return requestClient.get<WorkCenter[]>('/api/core/work-center/all');
}

export async function createWorkCenterApi(data: Record<string, any>) {
  return requestClient.post<WorkCenter>('/api/core/work-center', data);
}

export async function updateWorkCenterApi(id: string, data: Record<string, any>) {
  return requestClient.put<WorkCenter>(`/api/core/work-center/${id}`, data);
}

export async function deleteWorkCenterApi(id: string) {
  return requestClient.delete(`/api/core/work-center/${id}`);
}

export async function getRoutingListApi(params?: Record<string, any>) {
  const data = await requestClient.get<any>('/api/core/routing', { params });
  return normalizeList<Routing>(data);
}

export async function getRoutingDetailApi(id: string) {
  return requestClient.get<Routing>(`/api/core/routing/${id}`);
}

export async function getNextRoutingNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/routing/number/next');
}

export async function getActiveRoutingsByProductApi(productId: string) {
  return requestClient.get<Routing[]>(`/api/core/routing/product/${productId}/active`);
}

export async function createRoutingApi(data: Record<string, any>) {
  return requestClient.post<Routing>('/api/core/routing', data);
}

export async function updateRoutingApi(id: string, data: Record<string, any>) {
  return requestClient.put<Routing>(`/api/core/routing/${id}`, data);
}

export async function deleteRoutingApi(id: string) {
  return requestClient.delete(`/api/core/routing/${id}`);
}

export async function getWorkCalendarListApi(params?: Record<string, any>) {
  const data = await requestClient.get<any>('/api/core/work-calendar', { params });
  return normalizeList<WorkCalendar>(data);
}

export async function getWorkCalendarDetailApi(id: string) {
  return requestClient.get<WorkCalendar>(`/api/core/work-calendar/${id}`);
}

export async function getNextWorkCalendarNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/work-calendar/number/next');
}

export async function createWorkCalendarApi(data: Record<string, any>) {
  return requestClient.post<WorkCalendar>('/api/core/work-calendar', data);
}

export async function updateWorkCalendarApi(id: string, data: Record<string, any>) {
  return requestClient.put<WorkCalendar>(`/api/core/work-calendar/${id}`, data);
}

export async function deleteWorkCalendarApi(id: string) {
  return requestClient.delete(`/api/core/work-calendar/${id}`);
}

export async function checkWorkingDayApi(day: string, calendarId?: string) {
  return requestClient.post<{
    day: string;
    is_working_day: boolean;
    calendar_id?: string;
    calendar_name?: string;
  }>('/api/core/work-calendar/check-working-day', {
    day,
    calendar_id: calendarId,
  });
}

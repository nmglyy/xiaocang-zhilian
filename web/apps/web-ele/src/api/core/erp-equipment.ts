import { requestClient } from '#/api/request';

export interface Equipment {
  id: string;
  number: string;
  name: string;
  work_center_id?: string | null;
  work_center_name?: string | null;
  line_name?: string | null;
  status: string;
  status_display?: string;
  rated_speed: number;
  is_active: boolean;
  remark?: string | null;
}

export interface OeeRow {
  equipment_id: string;
  equipment_number: string;
  equipment_name: string;
  work_center_name?: string | null;
  good_qty: number;
  scrap_qty: number;
  run_minutes: number;
  down_minutes: number;
  planned_minutes: number;
  rated_speed: number;
  availability: number | null;
  performance: number | null;
  quality: number | null;
  oee: number | null;
  incomplete: boolean;
  incomplete_reasons: string[];
}

export async function getEquipmentListApi(params?: {
  work_center_id?: string;
  status?: string;
}) {
  return requestClient.get<Equipment[]>('/api/core/equipment', { params });
}

export async function createEquipmentApi(data: {
  number?: string;
  name: string;
  work_center_id?: string;
  line_name?: string;
  status?: string;
  rated_speed?: number;
  remark?: string;
}) {
  return requestClient.post<Equipment>('/api/core/equipment', data);
}

export async function updateEquipmentApi(
  id: string,
  data: Partial<{
    name: string;
    work_center_id: string;
    line_name: string;
    rated_speed: number;
    is_active: boolean;
    remark: string;
  }>,
) {
  return requestClient.put<Equipment>(`/api/core/equipment/${id}`, data);
}

export async function setEquipmentStatusApi(id: string, status: string, remark?: string) {
  return requestClient.post<Equipment>(`/api/core/equipment/${id}/status`, {
    status,
    remark,
  });
}

export async function createEquipmentEventApi(
  id: string,
  data: {
    event_type?: string;
    status?: string;
    good_qty?: number;
    scrap_qty?: number;
    run_minutes?: number;
    down_minutes?: number;
    planned_minutes?: number;
    remark?: string;
  },
) {
  return requestClient.post(`/api/core/equipment/${id}/events`, data);
}

export async function getEquipmentOeeListApi(params?: {
  start_date?: string;
  end_date?: string;
  work_center_id?: string;
}) {
  return requestClient.get<OeeRow[]>('/api/core/equipment-oee', { params });
}

export interface OeeRecord {
  id: string;
  equipment_id: string;
  equipment_number?: string | null;
  equipment_name?: string | null;
  record_date: string;
  availability: number | null;
  performance: number | null;
  quality: number | null;
  oee: number | null;
  incomplete: boolean;
  incomplete_label?: string | null;
  remark?: string | null;
}

export async function getOeeRecordListApi(params?: {
  equipment_id?: string;
  start_date?: string;
  end_date?: string;
}) {
  return requestClient.get<OeeRecord[]>('/api/core/oee-record', { params });
}

export async function upsertOeeRecordApi(data: {
  equipment_id: string;
  record_date: string;
  availability?: number | null;
  performance?: number | null;
  quality?: number | null;
  remark?: string;
}) {
  return requestClient.post<OeeRecord>('/api/core/oee-record', data);
}

export async function deleteOeeRecordApi(id: string) {
  return requestClient.delete(`/api/core/oee-record/${id}`);
}

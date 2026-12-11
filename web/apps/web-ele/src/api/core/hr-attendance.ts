import { requestClient } from '#/api/request';

export interface HrAttendanceDay {
  id?: string;
  employee_id: string;
  employee_code?: string | null;
  employee_name?: string | null;
  work_date: string;
  available_hours: number;
  remark?: string | null;
}

export async function getHrAttendanceListApi(params?: {
  page?: number;
  pageSize?: number;
  employee_id?: string;
  date_from?: string;
  date_to?: string;
}) {
  return requestClient.get<{ items: HrAttendanceDay[]; total: number }>(
    '/api/core/hr/attendance-days',
    { params },
  );
}

export async function upsertHrAttendanceApi(data: {
  employee_id: string;
  work_date: string;
  available_hours: number;
  remark?: string | null;
}) {
  return requestClient.post<HrAttendanceDay>('/api/core/hr/attendance-days', data);
}

export async function deleteHrAttendanceApi(id: string) {
  return requestClient.delete(`/api/core/hr/attendance-days/${id}`);
}

export async function downloadHrAttendanceTemplateApi() {
  return requestClient.get<Blob>('/api/core/hr/attendance-days/import-template', {
    responseType: 'blob',
  });
}

export interface HrAttendanceImportResult {
  total: number;
  created: number;
  updated: number;
  failed: number;
  errors: Array<{ row: number; error: string; code?: string }>;
}

export async function importHrAttendanceExcelApi(file: File) {
  const formData = new FormData();
  formData.append('file', file);
  return requestClient.post<HrAttendanceImportResult>(
    '/api/core/hr/attendance-days/import',
    formData,
    { headers: { 'Content-Type': 'multipart/form-data' } },
  );
}

export interface HrAttendanceOaSyncResult {
  provider: string;
  date_from: string;
  date_to: string;
  bound_users: number;
  raw_records: number;
  created: number;
  updated: number;
  skipped: number;
  unmatched: number;
  default_hours: string;
}

export async function syncHrAttendanceOaApi(data: {
  provider: 'wecom' | 'dingtalk';
  date_from: string;
  date_to: string;
}) {
  return requestClient.post<HrAttendanceOaSyncResult>(
    '/api/core/hr/attendance-days/sync-oa',
    data,
  );
}

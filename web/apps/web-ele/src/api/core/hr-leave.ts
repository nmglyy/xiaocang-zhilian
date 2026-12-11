import { requestClient } from '#/api/request';

export interface HrLeaveRecord {
  id?: string;
  employee_id: string;
  employee_code?: string | null;
  employee_name?: string | null;
  leave_date: string;
  hours: number;
  leave_type: string;
  source: string;
  external_id?: string;
  status: string;
  remark?: string | null;
}

export interface HrLeaveOaSyncResult {
  provider: string;
  date_from: string;
  date_to: string;
  fetched: number;
  created: number;
  skipped: number;
  unmatched: number;
}

export async function getHrLeaveListApi(params?: {
  page?: number;
  pageSize?: number;
  employee_id?: string;
  status?: string;
  source?: string;
  date_from?: string;
  date_to?: string;
  keyword?: string;
}) {
  return requestClient.get<{ items: HrLeaveRecord[]; total: number }>(
    '/api/core/hr/leave-records',
    { params },
  );
}

export async function createHrLeaveApi(data: {
  employee_id: string;
  leave_date: string;
  hours?: number;
  leave_type?: string;
  remark?: string;
}) {
  return requestClient.post<HrLeaveRecord>('/api/core/hr/leave-records', data);
}

export async function voidHrLeaveApi(id: string) {
  return requestClient.post<HrLeaveRecord>(`/api/core/hr/leave-records/${id}/void`);
}

export async function syncHrLeaveFromOaApi(data: {
  provider: 'wecom' | 'dingtalk';
  date_from: string;
  date_to: string;
}) {
  return requestClient.post<HrLeaveOaSyncResult>(
    '/api/core/hr/leave-records/sync-oa',
    data,
  );
}

import { requestClient } from '#/api/request';

export interface HrEmployee {
  id?: string;
  code: string;
  name: string;
  dept_id?: string | null;
  dept_name?: string | null;
  post_id?: string | null;
  post_name?: string | null;
  user_id?: string | null;
  user_name?: string | null;
  status: string;
  hire_date?: string | null;
  leave_date?: string | null;
  grade_code?: string;
  grade_name?: string;
  hourly_rate?: number;
  can_timesheet?: boolean;
  mobile?: string;
  remark?: string | null;
}

export interface HrEmployeeOption {
  id: string;
  code: string;
  name: string;
  dept_id?: string | null;
  dept_name?: string | null;
  post_id?: string | null;
  post_name?: string | null;
  grade_code?: string;
  grade_name?: string;
  hourly_rate: number;
  user_id?: string | null;
}

export async function getHrEmployeeListApi(params?: {
  page?: number;
  pageSize?: number;
  keyword?: string;
  status?: string;
  dept_id?: string;
  can_timesheet?: boolean;
}) {
  return requestClient.get<{ items: HrEmployee[]; total: number }>(
    '/api/core/hr/employees',
    { params },
  );
}

export async function getHrEmployeeOptionsApi(keyword?: string) {
  return requestClient.get<HrEmployeeOption[]>('/api/core/hr/employees/options', {
    params: keyword ? { keyword } : undefined,
  });
}

export async function createHrEmployeeApi(data: Partial<HrEmployee>) {
  return requestClient.post<HrEmployee>('/api/core/hr/employees', data);
}

export async function updateHrEmployeeApi(id: string, data: Partial<HrEmployee>) {
  return requestClient.put<HrEmployee>(`/api/core/hr/employees/${id}`, data);
}

export async function deleteHrEmployeeApi(id: string) {
  return requestClient.delete(`/api/core/hr/employees/${id}`);
}

export interface HrEmployeeOaSyncResult {
  provider: string;
  dry_run: boolean;
  scanned: number;
  created: number;
  updated: number;
  skipped: number;
  samples?: Array<Record<string, string>>;
}

export async function syncHrEmployeesFromOaApi(data: {
  provider?: 'wecom' | 'dingtalk' | 'both';
  update_existing?: boolean;
  dry_run?: boolean;
}) {
  return requestClient.post<HrEmployeeOaSyncResult>(
    '/api/core/hr/employees/sync-oa',
    data,
  );
}

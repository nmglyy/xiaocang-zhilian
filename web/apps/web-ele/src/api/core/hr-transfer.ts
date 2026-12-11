import { requestClient } from '#/api/request';

export interface HrEmployeeTransfer {
  id?: string;
  number: string;
  employee_id: string;
  employee_code?: string | null;
  employee_name?: string | null;
  effective_date: string;
  dept_from_id?: string | null;
  dept_from_name?: string | null;
  dept_to_id?: string | null;
  dept_to_name?: string | null;
  post_from_id?: string | null;
  post_from_name?: string | null;
  post_to_id?: string | null;
  post_to_name?: string | null;
  hourly_rate_from: number | string;
  hourly_rate_to: number | string;
  grade_code_from: string;
  grade_code_to: string;
  grade_name_from: string;
  grade_name_to: string;
  status: string;
  applied_at?: string | null;
  remark?: string | null;
}

export async function getHrTransferListApi(params?: {
  page?: number;
  pageSize?: number;
  employee_id?: string;
  status?: string;
}) {
  return requestClient.get<{ items: HrEmployeeTransfer[]; total: number }>(
    '/api/core/hr/transfers',
    { params },
  );
}

export async function getEmployeeTransferListApi(employeeId: string) {
  return requestClient.get<HrEmployeeTransfer[]>(
    `/api/core/hr/employees/${employeeId}/transfers`,
  );
}

export async function createHrTransferApi(data: {
  employee_id: string;
  effective_date: string;
  dept_to_id?: string | null;
  post_to_id?: string | null;
  hourly_rate_to?: number | null;
  grade_code_to?: string | null;
  grade_name_to?: string | null;
  remark?: string;
  apply_now?: boolean;
}) {
  return requestClient.post<HrEmployeeTransfer>('/api/core/hr/transfers', data);
}

export async function applyHrTransferApi(id: string) {
  return requestClient.post<HrEmployeeTransfer>(`/api/core/hr/transfers/${id}/apply`);
}

export async function voidHrTransferApi(id: string) {
  return requestClient.post(`/api/core/hr/transfers/${id}/void`);
}

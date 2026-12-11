import { requestClient } from '#/api/request';

export interface HrPerformanceResult {
  id?: string;
  number: string;
  employee_id: string;
  employee_code?: string | null;
  employee_name?: string | null;
  period_year: number;
  period_type: string;
  period_index: number;
  grade: string;
  score?: number | null;
  status: string;
  remark?: string | null;
}

export async function getHrPerformanceListApi(params?: {
  page?: number;
  pageSize?: number;
  employee_id?: string;
  period_year?: number;
  period_type?: string;
}) {
  return requestClient.get<{ items: HrPerformanceResult[]; total: number }>(
    '/api/core/hr/performance-results',
    { params },
  );
}

export async function getEmployeePerformanceListApi(
  employeeId: string,
  periodYear?: number,
) {
  return requestClient.get<HrPerformanceResult[]>(
    `/api/core/hr/employees/${employeeId}/performance-results`,
    { params: periodYear ? { period_year: periodYear } : undefined },
  );
}

export async function createHrPerformanceApi(data: {
  employee_id: string;
  period_year: number;
  period_type?: string;
  period_index?: number;
  grade: string;
  score?: number | null;
  remark?: string;
}) {
  return requestClient.post<HrPerformanceResult>(
    '/api/core/hr/performance-results',
    data,
  );
}

export async function voidHrPerformanceApi(id: string) {
  return requestClient.post(`/api/core/hr/performance-results/${id}/void`);
}

import { requestClient } from '#/api/request';

export interface HrProbationConfirm {
  id?: string;
  number: string;
  employee_id: string;
  employee_code?: string | null;
  employee_name?: string | null;
  effective_date: string;
  result: string;
  status_from?: string;
  status_to?: string;
  grade_code_to?: string;
  grade_name_to?: string;
  hourly_rate_to?: number | null;
  extend_months?: number;
  status: string;
  remark?: string | null;
}

export async function getHrProbationListApi(params?: {
  page?: number;
  pageSize?: number;
  employee_id?: string;
  result?: string;
  status?: string;
}) {
  return requestClient.get<{ items: HrProbationConfirm[]; total: number }>(
    '/api/core/hr/probation-confirms',
    { params },
  );
}

export async function createHrProbationApi(data: {
  employee_id: string;
  effective_date: string;
  result?: string;
  grade_code_to?: string;
  grade_name_to?: string;
  hourly_rate_to?: number | null;
  extend_months?: number;
  remark?: string;
}) {
  return requestClient.post<HrProbationConfirm>('/api/core/hr/probation-confirms', data);
}

export async function voidHrProbationApi(id: string) {
  return requestClient.post(`/api/core/hr/probation-confirms/${id}/void`);
}

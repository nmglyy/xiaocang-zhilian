import { requestClient } from '#/api/request';

export interface HrCadreAppointment {
  id?: string;
  number: string;
  employee_id: string;
  employee_code?: string | null;
  employee_name?: string | null;
  action: string;
  title_from: string;
  title_to: string;
  dept_from_name: string;
  dept_to_name: string;
  effective_date: string;
  decision_org: string;
  doc_ref: string;
  status: string;
  remark?: string | null;
}

export async function getHrCadreListApi(params?: {
  page?: number;
  pageSize?: number;
  employee_id?: string;
  action?: string;
}) {
  return requestClient.get<{ items: HrCadreAppointment[]; total: number }>(
    '/api/core/hr/cadre-appointments',
    { params },
  );
}

export async function getEmployeeCadreListApi(employeeId: string) {
  return requestClient.get<HrCadreAppointment[]>(
    `/api/core/hr/employees/${employeeId}/cadre-appointments`,
  );
}

export async function createHrCadreApi(data: {
  employee_id: string;
  action: string;
  effective_date: string;
  title_from?: string;
  title_to?: string;
  dept_from_name?: string;
  dept_to_name?: string;
  decision_org?: string;
  doc_ref?: string;
  remark?: string;
  sync_employee_title?: boolean;
}) {
  return requestClient.post<HrCadreAppointment>('/api/core/hr/cadre-appointments', data);
}

export async function voidHrCadreApi(id: string) {
  return requestClient.post(`/api/core/hr/cadre-appointments/${id}/void`);
}

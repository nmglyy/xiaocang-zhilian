import { requestClient } from '#/api/request';

export interface HrPayrollLine {
  id?: string;
  employee_id: string;
  employee_code?: string | null;
  employee_name?: string | null;
  amount: number;
  social_personal?: number;
  social_company?: number;
  housing_personal?: number;
  housing_company?: number;
  dept_id?: string | null;
  remark?: string | null;
}

export interface HrPayrollAccrual {
  id?: string;
  number: string;
  year: number;
  month: number;
  status: string;
  total_amount: number;
  total_social_company?: number;
  total_housing_company?: number;
  total_social_personal?: number;
  total_housing_personal?: number;
  employer_burden?: number;
  personal_withholding?: number;
  net_payable?: number;
  voucher_id?: string | null;
  remark?: string | null;
  lines: HrPayrollLine[];
}

export async function getHrPayrollListApi(params?: {
  page?: number;
  pageSize?: number;
  year?: number;
  month?: number;
}) {
  return requestClient.get<{ items: HrPayrollAccrual[]; total: number }>(
    '/api/core/hr/payroll-accruals',
    { params },
  );
}

export async function createHrPayrollApi(data: {
  year: number;
  month: number;
  remark?: string;
  lines: Array<{
    employee_id: string;
    amount: number;
    social_personal?: number;
    social_company?: number;
    housing_personal?: number;
    housing_company?: number;
    dept_id?: string | null;
    remark?: string | null;
  }>;
}) {
  return requestClient.post<HrPayrollAccrual>('/api/core/hr/payroll-accruals', data);
}

export async function postHrPayrollApi(id: string) {
  return requestClient.post<HrPayrollAccrual>(
    `/api/core/hr/payroll-accruals/${id}/post`,
  );
}

export async function voidHrPayrollApi(id: string) {
  return requestClient.post(`/api/core/hr/payroll-accruals/${id}/void`);
}

export async function getLaborPayrollDiffApi(year: number, month: number) {
  return requestClient.get<{
    rows: Array<Record<string, string>>;
    total_timesheet_labor: string;
    total_payroll: string;
  }>('/api/core/hr/labor-payroll-diff', { params: { year, month } });
}

export async function exportLaborPayrollDiffApi(year: number, month: number) {
  return requestClient.get<{ file_url?: string }>(
    '/api/core/hr/labor-payroll-diff/export',
    { params: { year, month } },
  );
}

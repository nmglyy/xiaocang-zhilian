import { requestClient } from '#/api/request';

export interface HrSocialScheme {
  id?: string;
  code: string;
  name: string;
  social_personal_rate: number | string;
  social_company_rate: number | string;
  housing_personal_rate: number | string;
  housing_company_rate: number | string;
  is_active: boolean;
  remark?: string | null;
}

export interface HrEmployeeSocialProfile {
  id?: string;
  employee_id: string;
  employee_code?: string | null;
  employee_name?: string | null;
  scheme_id: string;
  scheme_code?: string | null;
  scheme_name?: string | null;
  social_base: number | string;
  housing_base: number | string;
  remark?: string | null;
}

export async function getHrSocialSchemeListApi(params?: {
  page?: number;
  pageSize?: number;
  active_only?: boolean;
}) {
  return requestClient.get<{ items: HrSocialScheme[]; total: number }>(
    '/api/core/hr/social-schemes',
    { params },
  );
}

export async function createHrSocialSchemeApi(data: {
  code?: string;
  name: string;
  social_personal_rate?: number;
  social_company_rate?: number;
  housing_personal_rate?: number;
  housing_company_rate?: number;
  is_active?: boolean;
  remark?: string;
}) {
  return requestClient.post<HrSocialScheme>('/api/core/hr/social-schemes', data);
}

export async function updateHrSocialSchemeApi(
  id: string,
  data: {
    code?: string;
    name: string;
    social_personal_rate?: number;
    social_company_rate?: number;
    housing_personal_rate?: number;
    housing_company_rate?: number;
    is_active?: boolean;
    remark?: string;
  },
) {
  return requestClient.put<HrSocialScheme>(`/api/core/hr/social-schemes/${id}`, data);
}

export async function deleteHrSocialSchemeApi(id: string) {
  return requestClient.delete(`/api/core/hr/social-schemes/${id}`);
}

export async function getHrSocialProfileListApi(params?: {
  page?: number;
  pageSize?: number;
  employee_id?: string;
}) {
  return requestClient.get<{ items: HrEmployeeSocialProfile[]; total: number }>(
    '/api/core/hr/employee-social-profiles',
    { params },
  );
}

export async function saveHrSocialProfileApi(data: {
  employee_id: string;
  scheme_id: string;
  social_base?: number;
  housing_base?: number;
  remark?: string;
}) {
  return requestClient.post<HrEmployeeSocialProfile>(
    '/api/core/hr/employee-social-profiles',
    data,
  );
}

export async function deleteHrSocialProfileApi(id: string) {
  return requestClient.delete(`/api/core/hr/employee-social-profiles/${id}`);
}

export async function applySocialToPayrollApi(accrualId: string, overwrite = false) {
  return requestClient.post(`/api/core/hr/payroll-accruals/${accrualId}/apply-social`, {
    overwrite,
  });
}

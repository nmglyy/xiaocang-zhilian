import { requestClient } from '#/api/request';

export interface HrSocialRemittance {
  id?: string;
  number: string;
  accrual_id: string;
  accrual_number?: string | null;
  account_id: string;
  account_name?: string | null;
  remit_date: string;
  amount: number;
  status: string;
  voucher_id?: string | null;
  remark?: string | null;
  remaining_after?: number | null;
}

export async function getHrSocialRemittanceListApi(params?: {
  page?: number;
  pageSize?: number;
  accrual_id?: string;
}) {
  return requestClient.get<{ items: HrSocialRemittance[]; total: number }>(
    '/api/core/hr/social-remittances',
    { params },
  );
}

export async function getHrAccrualRemittanceApi(accrualId: string) {
  return requestClient.get<{
    accrual_id: string;
    number: string;
    status: string;
    total_social_company: number;
    total_housing_company: number;
    total_social_personal: number;
    total_housing_personal: number;
    remittance_base: number;
    remaining: number;
  }>(`/api/core/hr/payroll-accruals/${accrualId}/remittance`);
}

export async function createHrSocialRemittanceApi(data: {
  accrual_id: string;
  account_id: string;
  amount: number;
  remit_date?: string;
  remark?: string;
  auto_post?: boolean;
}) {
  return requestClient.post<HrSocialRemittance>(
    '/api/core/hr/social-remittances',
    data,
  );
}

export async function postHrSocialRemittanceApi(id: string) {
  return requestClient.post<HrSocialRemittance>(
    `/api/core/hr/social-remittances/${id}/post`,
  );
}

export async function voidHrSocialRemittanceApi(id: string) {
  return requestClient.post(`/api/core/hr/social-remittances/${id}/void`);
}

import { requestClient } from '#/api/request';

export interface HrPayrollPayment {
  id?: string;
  number: string;
  accrual_id: string;
  accrual_number?: string | null;
  account_id: string;
  account_name?: string | null;
  pay_date: string;
  amount: number;
  status: string;
  voucher_id?: string | null;
  remark?: string | null;
  remaining_after?: number | null;
}

export async function getHrPayrollPaymentListApi(params?: {
  page?: number;
  pageSize?: number;
  accrual_id?: string;
}) {
  return requestClient.get<{ items: HrPayrollPayment[]; total: number }>(
    '/api/core/hr/payroll-payments',
    { params },
  );
}

export async function getHrAccrualPayableApi(accrualId: string) {
  return requestClient.get<{
    accrual_id: string;
    number: string;
    status: string;
    total_amount: number;
    personal_withholding?: number;
    net_payable?: number;
    remaining: number;
  }>(`/api/core/hr/payroll-accruals/${accrualId}/payable`);
}

export async function createHrPayrollPaymentApi(data: {
  accrual_id: string;
  account_id: string;
  amount: number;
  pay_date?: string;
  remark?: string;
  auto_post?: boolean;
}) {
  return requestClient.post<HrPayrollPayment>('/api/core/hr/payroll-payments', data);
}

export async function postHrPayrollPaymentApi(id: string) {
  return requestClient.post<HrPayrollPayment>(`/api/core/hr/payroll-payments/${id}/post`);
}

export async function voidHrPayrollPaymentApi(id: string) {
  return requestClient.post(`/api/core/hr/payroll-payments/${id}/void`);
}

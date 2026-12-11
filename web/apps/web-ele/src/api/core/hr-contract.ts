import { requestClient } from '#/api/request';

export interface HrLaborContract {
  id?: string;
  number: string;
  employee_id: string;
  employee_code?: string | null;
  employee_name?: string | null;
  contract_type: string;
  start_date: string;
  end_date?: string | null;
  sign_date?: string | null;
  party_a?: string;
  position_name?: string;
  probation_months?: number;
  status: string;
  terminated_at?: string | null;
  terminate_reason?: string;
  remark?: string | null;
}

export async function getHrContractListApi(params?: {
  page?: number;
  pageSize?: number;
  employee_id?: string;
  status?: string;
  contract_type?: string;
}) {
  return requestClient.get<{ items: HrLaborContract[]; total: number }>(
    '/api/core/hr/labor-contracts',
    { params },
  );
}

export async function getHrExpiringContractsApi(within_days = 30) {
  return requestClient.get<HrLaborContract[]>('/api/core/hr/labor-contracts/expiring', {
    params: { within_days },
  });
}

export async function createHrContractApi(data: Partial<HrLaborContract> & {
  employee_id: string;
  start_date: string;
  activate?: boolean;
}) {
  return requestClient.post<HrLaborContract>('/api/core/hr/labor-contracts', data);
}

export async function activateHrContractApi(id: string) {
  return requestClient.post<HrLaborContract>(`/api/core/hr/labor-contracts/${id}/activate`);
}

export async function terminateHrContractApi(
  id: string,
  data?: { terminated_at?: string; reason?: string },
) {
  return requestClient.post<HrLaborContract>(
    `/api/core/hr/labor-contracts/${id}/terminate`,
    data || {},
  );
}

export async function voidHrContractApi(id: string) {
  return requestClient.post(`/api/core/hr/labor-contracts/${id}/void`);
}

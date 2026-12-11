import { requestClient } from '#/api/request';

export interface HrHeadcountQuota {
  id?: string;
  dept_id: string;
  dept_name?: string | null;
  post_id?: string | null;
  post_name?: string | null;
  quota: number;
  occupied?: number;
  available?: number;
  over?: number;
  remark?: string | null;
}

export interface HrWageYearCap {
  id?: string;
  year: number;
  amount: number;
  posted_total?: number;
  remark?: string | null;
}

export async function getHrHeadcountListApi(dept_id?: string) {
  return requestClient.get<HrHeadcountQuota[]>('/api/core/hr/headcount-quotas', {
    params: dept_id ? { dept_id } : undefined,
  });
}

export async function upsertHrHeadcountApi(data: {
  dept_id: string;
  post_id?: string | null;
  quota: number;
  remark?: string | null;
}) {
  return requestClient.post<HrHeadcountQuota>('/api/core/hr/headcount-quotas', data);
}

export async function deleteHrHeadcountApi(id: string) {
  return requestClient.delete(`/api/core/hr/headcount-quotas/${id}`);
}

export async function getHrWageCapListApi(params?: { page?: number; pageSize?: number }) {
  return requestClient.get<{ items: HrWageYearCap[]; total: number }>(
    '/api/core/hr/wage-caps',
    { params },
  );
}

export async function upsertHrWageCapApi(data: {
  year: number;
  amount: number;
  remark?: string | null;
}) {
  return requestClient.post<HrWageYearCap>('/api/core/hr/wage-caps', data);
}

export async function deleteHrWageCapApi(id: string) {
  return requestClient.delete(`/api/core/hr/wage-caps/${id}`);
}

export async function getHrControlStrategyApi() {
  return requestClient.get<{ headcount_over_mode: string; wage_cap_mode: string }>(
    '/api/core/hr/control-strategy',
  );
}

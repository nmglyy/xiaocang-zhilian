import { requestClient } from '#/api/request';

export interface HrJobRequisition {
  id?: string;
  number: string;
  title: string;
  headcount: number;
  dept_id?: string | null;
  dept_name?: string | null;
  post_id?: string | null;
  post_name?: string | null;
  status: string;
  hired_count?: number;
  active_count?: number;
  remark?: string | null;
}

export interface HrCandidate {
  id?: string;
  number: string;
  name: string;
  mobile: string;
  requisition_id?: string | null;
  requisition_title?: string | null;
  status: string;
  employee_id?: string | null;
  employee_code?: string | null;
  hire_date?: string | null;
  remark?: string | null;
}

export async function getHrJobRequisitionListApi(params?: {
  page?: number;
  pageSize?: number;
  status?: string;
}) {
  return requestClient.get<{ items: HrJobRequisition[]; total: number }>(
    '/api/core/hr/job-requisitions',
    { params },
  );
}

export async function createHrJobRequisitionApi(data: {
  title: string;
  headcount?: number;
  dept_id?: string | null;
  post_id?: string | null;
  remark?: string;
}) {
  return requestClient.post<HrJobRequisition>('/api/core/hr/job-requisitions', data);
}

export async function closeHrJobRequisitionApi(id: string) {
  return requestClient.post<HrJobRequisition>(`/api/core/hr/job-requisitions/${id}/close`);
}

export async function voidHrJobRequisitionApi(id: string) {
  return requestClient.post(`/api/core/hr/job-requisitions/${id}/void`);
}

export async function getHrCandidateListApi(params?: {
  page?: number;
  pageSize?: number;
  requisition_id?: string;
  status?: string;
}) {
  return requestClient.get<{ items: HrCandidate[]; total: number }>(
    '/api/core/hr/candidates',
    { params },
  );
}

export async function createHrCandidateApi(data: {
  name: string;
  mobile?: string;
  requisition_id?: string | null;
  status?: string;
  remark?: string;
}) {
  return requestClient.post<HrCandidate>('/api/core/hr/candidates', data);
}

export async function updateHrCandidateStatusApi(id: string, status: string) {
  return requestClient.post<HrCandidate>(`/api/core/hr/candidates/${id}/status`, { status });
}

export async function hireHrCandidateApi(
  id: string,
  data?: {
    code?: string;
    dept_id?: string | null;
    post_id?: string | null;
    hire_date?: string;
    hourly_rate?: number;
    status?: string;
  },
) {
  return requestClient.post<HrCandidate>(`/api/core/hr/candidates/${id}/hire`, data || {});
}

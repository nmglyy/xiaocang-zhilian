import { requestClient } from '#/api/request';

export interface SubjectMap {
  id: string;
  target: string;
  remote_code: string;
  local_subject_id?: string | null;
  local_subject_code?: string | null;
  local_subject_name?: string | null;
}

export interface FinanceSyncLog {
  id: string;
  target: string;
  action: string;
  status: string;
  external_code: string;
  remote_id: string;
  error_message: string;
  retry_count: number;
  voucher_id?: string | null;
  voucher_number?: string | null;
  voucher_source_type?: string | null;
  voucher_source_number?: string | null;
  sys_create_datetime?: string;
}

export async function getSubjectMapsApi(params?: Record<string, any>) {
  return requestClient.get('/api/core/ledger/finance-sync/subject-maps', {
    params,
  });
}

export async function upsertSubjectMapApi(data: {
  local_subject_id: string;
  target: string;
  remote_code: string;
}) {
  return requestClient.post('/api/core/ledger/finance-sync/subject-maps', data);
}

export async function batchUpsertSubjectMapsApi(data: {
  target: string;
  items: Array<{
    local_subject_id: string;
    target: string;
    remote_code: string;
  }>;
}) {
  return requestClient.post(
    '/api/core/ledger/finance-sync/subject-maps/batch',
    data,
  );
}

export async function deleteSubjectMapApi(mapId: string) {
  return requestClient.delete(
    `/api/core/ledger/finance-sync/subject-maps/${mapId}`,
  );
}

export async function getFinanceSyncLogsApi(params?: Record<string, any>) {
  return requestClient.get('/api/core/ledger/finance-sync/logs', { params });
}

export async function retryFinanceSyncLogApi(logId: string) {
  return requestClient.post(
    `/api/core/ledger/finance-sync/logs/${logId}/retry`,
  );
}

export async function testFinanceSyncConnectionApi() {
  return requestClient.post('/api/core/ledger/finance-sync/test-connection');
}

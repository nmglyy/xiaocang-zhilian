import { requestClient } from '#/api/request';

export type OpeningScope = 'inventory' | 'partner' | 'account' | 'all';

export interface OpeningStatusItem {
  scope: string;
  scope_display: string;
  is_locked: boolean;
  locked_at?: string | null;
  locked_by?: string | null;
  remark?: string | null;
}

export interface OpeningImportResult {
  success_count: number;
  error_count: number;
  success?: Array<Record<string, any>>;
  errors?: Array<{ row: number; message: string }>;
}

export async function getOpeningStatusApi() {
  return requestClient.get<OpeningStatusItem[]>('/api/core/erp/opening/status');
}

export async function setOpeningLockApi(data: {
  scope: OpeningScope;
  locked: boolean;
  remark?: string;
}) {
  return requestClient.post('/api/core/erp/opening/lock', data);
}

export async function downloadOpeningTemplateApi(kind: 'inventory' | 'partner' | 'account') {
  return requestClient.get<Blob>(`/api/core/erp/opening/template/${kind}`, {
    responseType: 'blob',
  });
}

export async function importOpeningInventoryApi(file: File) {
  const formData = new FormData();
  formData.append('file', file);
  return requestClient.post<OpeningImportResult>(
    '/api/core/erp/opening/import/inventory',
    formData,
    { headers: { 'Content-Type': 'multipart/form-data' } },
  );
}

export async function importOpeningPartnerApi(file: File) {
  const formData = new FormData();
  formData.append('file', file);
  return requestClient.post<OpeningImportResult>(
    '/api/core/erp/opening/import/partner',
    formData,
    { headers: { 'Content-Type': 'multipart/form-data' } },
  );
}

export async function importOpeningAccountApi(file: File) {
  const formData = new FormData();
  formData.append('file', file);
  return requestClient.post<OpeningImportResult>(
    '/api/core/erp/opening/import/account',
    formData,
    { headers: { 'Content-Type': 'multipart/form-data' } },
  );
}

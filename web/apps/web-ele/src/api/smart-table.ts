import { requestClient } from '#/api/request';

// auto-stub for missing module: api/smart-table
export async function getSmartTableApi(params?: any) {
  return requestClient.get('/api/stub/api/smart-table', { params });
}

export default {};

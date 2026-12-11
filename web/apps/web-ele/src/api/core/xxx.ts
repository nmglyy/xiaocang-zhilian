import { requestClient } from '#/api/request';

// auto-stub for missing module: api/core/xxx
export async function getXxxApi(params?: any) {
  return requestClient.get('/api/stub/api/core/xxx', { params });
}

export default {};

import { requestClient } from '#/api/request';

// auto-stub for missing module: api/system/post
export async function getPostApi(params?: any) {
  return requestClient.get('/api/stub/api/system/post', { params });
}

export default {};

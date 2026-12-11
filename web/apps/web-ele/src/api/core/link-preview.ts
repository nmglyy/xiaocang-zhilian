import { requestClient } from '#/api/request';

// auto-stub for missing module: api/core/link-preview
export async function getLinkPreviewApi(params?: any) {
  return requestClient.get('/api/stub/api/core/link-preview', { params });
}

export default {};

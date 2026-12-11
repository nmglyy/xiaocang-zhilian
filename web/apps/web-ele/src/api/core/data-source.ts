import { requestClient } from '#/api/request';

export interface DataSourceSimple {
  id?: string;
  code?: string;
  name?: string;
  dataSourceCode?: string;
  [key: string]: any;
}

export async function getAllDataSourceApi() {
  return requestClient.get<DataSourceSimple[]>('/api/core/data-source-options');
}

export async function getDataSourceByCodeApi(code: string) {
  return requestClient.get<DataSourceSimple>(`/api/core/data-source/code/${code}`);
}

export async function executeDataSourceApi(code: string, data?: Record<string, any>) {
  return requestClient.post(`/api/core/data-source/execute/${code}`, data || {});
}

import { requestClient } from '#/api/request';

const BASE = '/api/core/wecom-sync';

export interface SyncTypeStats {
  total_count: number;
  success_count: number;
  fail_count: number;
  not_synced: number;
  sync_time: null | string;
  post_bound?: number;
}

export interface SyncUserResult {
  total: number;
  success: number;
  fail: number;
  post_bound?: number;
}

export interface CallbackStatus {
  registered: boolean;
  events?: string[];
  callback_url?: string;
}

export interface WecomDeptTreeNode {
  dept_id: string | number;
  name: string;
  children?: WecomDeptTreeNode[];
}

export interface WecomSyncConfig {
  corp_id?: string;
  corp_secret?: string;
  sync_dept_id?: string;
  sync_root_dept_id?: string;
  enable_dept_event?: string;
  enable_user_event?: string;
  callback_url?: string;
  callback_token?: string;
  callback_aes_key?: string;
}

export async function getSyncConfigApi() {
  return requestClient.get<WecomSyncConfig>(`${BASE}/config`);
}

export async function updateSyncConfigApi(data: WecomSyncConfig) {
  return requestClient.put<WecomSyncConfig>(`${BASE}/config`, data);
}

export async function testConnectionApi(data: {
  corp_id?: string;
  corp_secret?: string;
}) {
  return requestClient.post(`${BASE}/test-connection`, data);
}

export async function getDeptTreeApi(params?: {
  corp_id?: string;
  corp_secret?: string;
}) {
  return requestClient.get<WecomDeptTreeNode[]>(`${BASE}/dept-tree`, {
    params,
  });
}

export async function getSyncStatsApi() {
  return requestClient.get<{ dept: SyncTypeStats; user: SyncTypeStats }>(
    `${BASE}/stats`,
  );
}

export async function syncDeptApi() {
  return requestClient.post(`${BASE}/sync-dept`);
}

export async function syncUserApi() {
  return requestClient.post<SyncUserResult>(`${BASE}/sync-user`);
}

export async function getCallbackStatusApi() {
  return requestClient.get<CallbackStatus>(`${BASE}/callback/status`);
}

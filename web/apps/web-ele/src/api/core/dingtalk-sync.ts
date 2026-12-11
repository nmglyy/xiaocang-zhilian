import { requestClient } from '#/api/request';

const BASE = '/api/core/dingtalk-sync';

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

export interface DingtalkDeptTreeNode {
  dept_id: string | number;
  name: string;
  children?: DingtalkDeptTreeNode[];
}

export interface DingtalkSyncConfig {
  corp_id?: string;
  app_key?: string;
  app_secret?: string;
  sync_dept_id?: string;
  sync_root_dept_id?: string;
  enable_dept_event?: string;
  enable_user_event?: string;
  callback_url?: string;
  callback_token?: string;
  callback_aes_key?: string;
}

export async function getSyncConfigApi() {
  return requestClient.get<DingtalkSyncConfig>(`${BASE}/config`);
}

export async function updateSyncConfigApi(data: DingtalkSyncConfig) {
  return requestClient.put<DingtalkSyncConfig>(`${BASE}/config`, data);
}

export async function testConnectionApi(data: {
  app_key?: string;
  app_secret?: string;
}) {
  return requestClient.post(`${BASE}/test-connection`, data);
}

export async function getDeptTreeApi(params?: {
  app_key?: string;
  app_secret?: string;
}) {
  return requestClient.get<DingtalkDeptTreeNode[]>(`${BASE}/dept-tree`, {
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

export async function registerCallbackApi() {
  return requestClient.post<CallbackStatus>(`${BASE}/callback/register`);
}

export async function deleteCallbackApi() {
  return requestClient.delete<CallbackStatus>(`${BASE}/callback`);
}

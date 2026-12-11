import { requestClient } from '#/api/request';

const BASE = '/api/core/feishu-sync';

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

export interface FeishuDeptTreeNode {
  dept_id: string | number;
  name: string;
  children?: FeishuDeptTreeNode[];
}

export interface FeishuSyncConfig {
  app_id?: string;
  app_secret?: string;
  sync_dept_id?: string;
  sync_root_dept_id?: string;
  enable_dept_event?: string;
  enable_user_event?: string;
  callback_url?: string;
  encrypt_key?: string;
  verification_token?: string;
}

export async function getSyncConfigApi() {
  return requestClient.get<FeishuSyncConfig>(`${BASE}/config`);
}

export async function updateSyncConfigApi(data: FeishuSyncConfig) {
  return requestClient.put<FeishuSyncConfig>(`${BASE}/config`, data);
}

export async function testConnectionApi(data: {
  app_id?: string;
  app_secret?: string;
}) {
  return requestClient.post(`${BASE}/test-connection`, data);
}

export async function getDeptTreeApi(params?: {
  app_id?: string;
  app_secret?: string;
}) {
  return requestClient.get<FeishuDeptTreeNode[]>(`${BASE}/dept-tree`, {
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

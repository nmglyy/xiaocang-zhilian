// S106：WorkBuddy 应用授权 —— 前端 API
import { requestClient } from '#/api/request';

export interface ConnectedAppInfo {
  code: string;
  name: string;
  description?: string;
  icon?: string;
  scopes: string[];
  granted: boolean;
  granted_scopes?: null | string[];
  grant_id?: null | string;
  last_auth_at?: null | string;
}

export interface AppGrantInfo {
  id: string;
  app_code: string;
  app_name: string;
  icon?: string;
  scopes: string[];
  status: string;
  last_auth_at?: null | string;
  revoked_at?: null | string;
}

export interface AuthorizeResult {
  grant_id: string;
  app_code: string;
  app_name: string;
  scopes: string[];
  access_token: string;
  expires_at: number;
}

/** 可接入的应用列表（含当前用户授权状态） */
export function getConnectedAppsApi() {
  return requestClient.get<ConnectedAppInfo[]>('/api/appauth/apps');
}

/** 授权应用（返回应用访问 token） */
export function authorizeAppApi(code: string, scopes: string[]) {
  return requestClient.post<AuthorizeResult>(
    `/api/appauth/apps/${code}/authorize`,
    { scopes },
  );
}

/** 我的应用授权列表 */
export function getMyGrantsApi() {
  return requestClient.get<AppGrantInfo[]>('/api/appauth/grants');
}

/** 撤销应用授权 */
export function revokeGrantApi(grantId: string, reason?: string) {
  return requestClient.delete(`/api/appauth/grants/${grantId}`, {
    params: reason ? { reason } : undefined,
  });
}

/** S108 重新获取令牌：轮换语义，旧令牌立即失效 */
export function renewGrantApi(grantId: string) {
  return requestClient.post<AuthorizeResult>(
    `/api/appauth/grants/${grantId}/renew`,
  );
}

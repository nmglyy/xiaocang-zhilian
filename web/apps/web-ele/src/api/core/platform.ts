import { useAppConfig } from '@vben/hooks';
import { RequestClient } from '@vben/request';

const { apiURL } = useAppConfig(import.meta.env, import.meta.env.PROD);

const PLATFORM_TOKEN_KEY = 'platform_access_token';

export function getPlatformToken(): string | null {
  return localStorage.getItem(PLATFORM_TOKEN_KEY);
}

export function setPlatformToken(token: string | null) {
  if (token) {
    localStorage.setItem(PLATFORM_TOKEN_KEY, token);
  } else {
    localStorage.removeItem(PLATFORM_TOKEN_KEY);
  }
}

export function clearPlatformSession() {
  localStorage.removeItem(PLATFORM_TOKEN_KEY);
  localStorage.removeItem('platform_user');
}

export function setPlatformUser(user: PlatformUserInfo | null) {
  if (user) {
    localStorage.setItem('platform_user', JSON.stringify(user));
  } else {
    localStorage.removeItem('platform_user');
  }
}

export function getPlatformUser(): PlatformUserInfo | null {
  const raw = localStorage.getItem('platform_user');
  if (!raw) return null;
  try {
    return JSON.parse(raw) as PlatformUserInfo;
  } catch {
    return null;
  }
}

const platformClient = new RequestClient({
  baseURL: apiURL,
});

platformClient.addRequestInterceptor({
  fulfilled: (config) => {
    const url = config.url || '';
    if (!url.includes('/api/platform/auth/login')) {
      const token = getPlatformToken();
      if (token) {
        config.headers = config.headers || {};
        config.headers.Authorization = `Bearer ${token}`;
      }
    }
    return config;
  },
});

/** 兼容：裸业务体 / { code, data } 两种后端返回 */
platformClient.addResponseInterceptor({
  fulfilled: (response) => {
    const payload = response?.data;
    if (payload && typeof payload === 'object' && !Array.isArray(payload)) {
      // 登录等接口直接返回业务字段
      if ('accessToken' in payload || 'schema_name' in payload || 'username' in payload) {
        return payload;
      }
      const code = (payload as any).code;
      if (code !== undefined && code !== null && code !== 0 && code !== '0') {
        const err: any = new Error(
          (payload as any).msg || (payload as any).detail || '请求失败',
        );
        err.msg = (payload as any).msg || (payload as any).detail;
        err.code = code;
        return Promise.reject(err);
      }
      if ('data' in payload && (code === 0 || code === '0' || code === undefined)) {
        return (payload as any).data ?? payload;
      }
    }
    return payload;
  },
});
export interface PlatformLoginResult {
  id: string;
  accessToken: string;
  refreshToken: string;
  expireTime: number;
  username: string;
  realName: string;
  kind: string;
}

export interface PlatformUserInfo {
  id: string;
  username: string;
  realName: string;
  email?: string;
  isSuperuser?: boolean;
  kind?: string;
}

export interface PlatformClient {
  id: string;
  name: string;
  slug: string;
  schema_name: string;
  status: string;
  contact_name?: string;
  contact_email?: string;
  contact_mobile?: string;
  remark?: string;
  created_at?: string;
}

export interface TenantOverview {
  id: string;
  name: string;
  slug: string;
  schema_name: string;
  status: string;
  primary_domain?: string;
  portal_url?: string;
  user_count: number;
  account_count: number;
  lead_count: number;
  opportunity_count: number;
  group_chat_count: number;
  error?: string;
  created_at?: string;
}

export interface PlatformPlan {
  id: string;
  code: string;
  name: string;
  description?: string;
  max_users: number;
  max_storage_mb: number;
  is_active: boolean;
}

export interface ClientCreatePayload {
  name: string;
  slug: string;
  plan_code?: string;
  contact_name?: string;
  contact_email?: string;
  contact_mobile?: string;
  remark?: string;
  admin_username?: string;
  admin_password?: string;
  admin_email?: string;
}

export interface ProvisionPayload {
  admin_username?: string;
  admin_password?: string;
  admin_name?: string;
  admin_email?: string;
  force?: boolean;
  async_mode?: boolean;
}

export interface ProvisionAccepted {
  id: string;
  slug: string;
  schema_name: string;
  status: string;
  async_mode: boolean;
  task_id?: string;
  message?: string;
}

export async function platformLoginApi(data: {
  username: string;
  password: string;
}) {
  return platformClient.post<PlatformLoginResult>(
    '/api/platform/auth/login',
    data,
  );
}

export async function platformMeApi() {
  return platformClient.get<PlatformUserInfo>('/api/platform/auth/me');
}

export async function listPlatformTenantsApi() {
  return platformClient.get<PlatformClient[]>('/api/platform/tenants');
}

export async function listTenantOverviewApi() {
  return platformClient.get<TenantOverview[]>('/api/platform/tenants/overview');
}

export async function createPlatformTenantApi(data: ClientCreatePayload) {
  return platformClient.post<PlatformClient>('/api/platform/tenants', data);
}

export async function provisionPlatformTenantApi(
  clientId: string,
  data: ProvisionPayload = {},
) {
  return platformClient.post<PlatformClient | ProvisionAccepted>(
    `/api/platform/tenants/${clientId}/provision`,
    { async_mode: true, ...data },
  );
}

export async function setPlatformTenantStatusApi(
  clientId: string,
  status: 'active' | 'suspended',
  remark = '',
) {
  return platformClient.post<PlatformClient>(
    `/api/platform/tenants/${clientId}/status`,
    { status, remark },
  );
}

export async function listPlatformPlansApi() {
  return platformClient.get<PlatformPlan[]>('/api/platform/plans');
}

export interface DemoLead {
  id: string;
  name: string;
  company: string;
  phone: string;
  mode: string;
  note?: string;
  source?: string;
  status?: string;
  created_at?: string;
}

export async function listDemoLeadsApi() {
  return platformClient.get<DemoLead[]>('/api/platform/demo-leads');
}

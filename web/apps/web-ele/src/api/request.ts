/**
 * 该文件可自行根据业务逻辑进行调整
 */
import type { RequestClientOptions } from '@vben/request';

import { useAppConfig } from '@vben/hooks';
import { preferences } from '@vben/preferences';
import {
  authenticateResponseInterceptor,
  defaultResponseInterceptor,
  errorMessageResponseInterceptor,
  RequestClient,
} from '@vben/request';
import { useAccessStore } from '@vben/stores';

import { ElMessage } from 'element-plus';

import { useAuthStore } from '#/store';
import { getAccountBookId } from '#/utils/account-book';

import { refreshTokenApi } from './core';

const { apiURL } = useAppConfig(import.meta.env, import.meta.env.PROD);

/** 高风险写接口：自动带 Idempotency-Key；短窗内同 method+url+body 复用同一 key，防连点 */
const IDEMPOTENT_PATH_RE =
  /\/crm\/(segment\/[^/]+\/issue-coupon|tag-rule\/run|wecom\/(mass-task\/[^/]+\/submit|moment-task\/[^/]+\/submit|contact-way\/[^/]+\/sync|transfer|corp-tag\/(compensate|pull|push))|notify\/test)|\/workflow\/tickets\/[^/]+\/notify-remind/i;

type InFlightEntry = { key: string; expires: number };
const idempotentInFlight = new Map<string, InFlightEntry>();

function newIdempotencyKey() {
  try {
    return crypto.randomUUID();
  } catch {
    return `idem-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  }
}

function stableBodyKey(data: unknown): string {
  if (data == null) return '';
  if (typeof data === 'string') return data;
  try {
    return JSON.stringify(data);
  } catch {
    return String(data);
  }
}

function resolveIdempotencyKey(method: string, url: string, data: unknown): string {
  const fingerprint = `${method.toUpperCase()}|${url}|${stableBodyKey(data)}`;
  const now = Date.now();
  const hit = idempotentInFlight.get(fingerprint);
  if (hit && hit.expires > now) {
    return hit.key;
  }
  const key = newIdempotencyKey();
  idempotentInFlight.set(fingerprint, { key, expires: now + 8000 });
  // 轻量清理
  if (idempotentInFlight.size > 200) {
    for (const [k, v] of idempotentInFlight) {
      if (v.expires <= now) idempotentInFlight.delete(k);
    }
  }
  return key;
}

const BUSINESS_ERROR_MESSAGE_MAP: Record<number, string> = {
  40100: '用户名或密码错误',
  200001: '单据状态无效，请刷新后重试',
  200002: '当前状态不允许执行该操作',
  200003: '当前状态不允许删除',
  200004: '当前状态不允许修改',
  200005: '来源单据不存在或已被删除',
  200006: '库存不足，无法完成当前操作',
  200007: '批次库存不足，无法完成当前操作',
  200008: '没有找到库存足够的批次，请重新选择批次或调整数量',
  200009: '回滚失败，存在后续业务已占用库存或流水',
  200010: '冲突的账户选择，请重新确认',
  200011: '调入仓库和调出仓库不能相同',
  200012: '核销金额超出待核销余额',
  200013: '超出订单可履约数量',
  200014: '超出客户信用额度',
  200015: '超出供应商信用额度',
  200016: '期初已锁定，无法修改',
  200017: '凭证借贷不平衡',
  200018: '当前凭证状态不允许此操作',
  200019: '会计期间已结账，禁止记账或作废',
  200020: '当前工单状态不允许此操作',
  200021: '完工数量超出剩余可完工数量',
  210001: '当前业务单据类型暂不支持审批',
  210002: '工作流配置不完整，请先配置流程',
  210003: '当前单据已经存在待审批流程',
  210004: '未找到对应的审批记录',
  210005: '当前用户没有审批权限或该审批已处理',
  210006: '请先指定转交对象',
};

const NO_AUTH_HEADER_PATHS = [
  '/api/core/login',
  '/api/core/refresh_token',
  '/api/platform/auth/login',
  '/api/portal/auth/login',
];

/** 这些接口的 401 不走刷新/重登流程（登出仍需带 Token） */
const SKIP_REAUTH_PATHS = [
  '/api/core/login',
  '/api/core/refresh_token',
  '/api/core/logout',
  '/api/platform/auth/login',
  '/api/portal/auth/login',
];

function matchExactApiPath(url: string | undefined, paths: string[]) {
  if (!url) {
    return false;
  }
  // 精确匹配，避免 /api/core/login 误伤 /api/core/login-log
  const pathOnly = url.split('?')[0] || '';
  return paths.some((path) => pathOnly === path || pathOnly.endsWith(path));
}

function shouldSkipAuthHeader(url?: string) {
  return matchExactApiPath(url, NO_AUTH_HEADER_PATHS);
}

function shouldBypassAuthHandling(url?: string) {
  return matchExactApiPath(url, SKIP_REAUTH_PATHS);
}

function shouldSilenceLogoutError(url?: string) {
  return matchExactApiPath(url, ['/api/core/logout']);
}

function shouldSilenceBusinessTicketNotFound(url?: string, status?: number, businessCode?: number) {
  if (!url) {
    return false;
  }
  return (
    status === 404 &&
    businessCode === 210004 &&
    url.includes('/api/core/workflow/business-tickets/')
  );
}

function normalizeErrorMessage(input: unknown): string {
  if (Array.isArray(input)) {
    return input
      .map((item) => normalizeErrorMessage(item))
      .filter(Boolean)
      .join('；');
  }
  if (input && typeof input === 'object') {
    const record = input as Record<string, unknown>;
    return (
      normalizeErrorMessage(record.msg) ||
      normalizeErrorMessage(record.message) ||
      normalizeErrorMessage(record.detail) ||
      JSON.stringify(record)
    );
  }
  if (input === null || input === undefined) {
    return '';
  }
  return String(input);
}

function createRequestClient(baseURL: string, options?: RequestClientOptions) {
  const client = new RequestClient({
    ...options,
    baseURL,
    paramsSerializer: (params) => {
      const searchParams = new URLSearchParams();
      for (const key in params) {
        const value = params[key];
        if (value === undefined || value === null) {
          continue;
        }
        if (Array.isArray(value)) {
          value.forEach((v) => searchParams.append(key, v));
        } else {
          searchParams.append(key, value);
        }
      }
      return searchParams.toString();
    },
  });

  /**
   * 重新认证逻辑
   */
  async function doReAuthenticate() {
    console.warn('Access token or refresh token is invalid or expired. ');
    const accessStore = useAccessStore();
    const authStore = useAuthStore();
    accessStore.setAccessToken(null);
    if (
      preferences.app.loginExpiredMode === 'modal' &&
      accessStore.isAccessChecked
    ) {
      accessStore.setLoginExpired(true);
    } else {
      await authStore.logout();
    }
  }

  /**
   * 刷新token逻辑
   */
  async function doRefreshToken() {
    const accessStore = useAccessStore();

    // 检查 refreshToken 是否存在
    if (!accessStore.refreshToken) {
      console.error('Refresh token is missing');
      await doReAuthenticate();
      throw new Error('Refresh token is missing');
    }

    // 传递 refreshToken 给 API
    const resp = await refreshTokenApi(accessStore.refreshToken);

    // 处理响应中的新 token
    // 后端支持两种格式：直接返回 token 字符串 或 { token, accessToken } 对象
    const newToken = resp.data?.accessToken || '';

    // 更新 access token
    accessStore.setAccessToken(newToken);

    // 如果响应中有新的 refresh token，也保存
    if (typeof resp.data === 'object' && resp.data?.refreshToken) {
      accessStore.setRefreshToken(resp.data.refreshToken);
    }

    return newToken;
  }

  function formatToken(token: null | string) {
    return token ? `Bearer ${token}` : null;
  }

  // 请求头处理
  client.addRequestInterceptor({
    fulfilled: async (config) => {
      const accessStore = useAccessStore();

      if (!shouldSkipAuthHeader(config.url)) {
        const url = String(config.url || '');
        const portalToken =
          typeof localStorage !== 'undefined'
            ? localStorage.getItem('portal_access_token')
            : null;
        const token =
          url.includes('/api/portal') && portalToken
            ? portalToken
            : accessStore.accessToken;
        config.headers.Authorization = formatToken(token);
      }
      config.headers['Accept-Language'] = preferences.app.locale;

      // 财务账套上下文
      const bookId = getAccountBookId();
      if (bookId && String(config.url || '').includes('/ledger/')) {
        config.headers['X-Account-Book-Id'] = bookId;
      }

      // 幂等：高风险写接口自动补 Idempotency-Key（已有则不覆盖）
      const method = String(config.method || 'get').toUpperCase();
      const url = String(config.url || '');
      const headers = config.headers || {};
      const existing =
        headers['Idempotency-Key'] ||
        headers['idempotency-key'] ||
        headers['X-Idempotency-Key'];
      if (
        !existing &&
        ['POST', 'PUT', 'PATCH'].includes(method) &&
        IDEMPOTENT_PATH_RE.test(url)
      ) {
        config.headers = config.headers || {};
        config.headers['Idempotency-Key'] = resolveIdempotencyKey(
          method,
          url,
          config.data,
        );
      }
      return config;
    },
  });

  // 处理返回的响应数据格式
  client.addResponseInterceptor(
    defaultResponseInterceptor({
      codeField: 'code',
      dataField: 'data',
      successCode: 0,
    }),
  );

  // token过期的处理
  client.addResponseInterceptor({
    ...authenticateResponseInterceptor({
      client,
      doReAuthenticate,
      doRefreshToken,
      enableRefreshToken: preferences.app.enableRefreshToken,
      formatToken,
    }),
    rejected: async (error) => {
      const requestUrl = error?.config?.url;
      if (shouldBypassAuthHandling(requestUrl)) {
        throw error;
      }
      return authenticateResponseInterceptor({
        client,
        doReAuthenticate,
        doRefreshToken,
        enableRefreshToken: preferences.app.enableRefreshToken,
        formatToken,
      }).rejected?.(error);
    },
  });

  // 通用的错误处理,如果没有进入上面的错误处理逻辑，就会进入这里
  client.addResponseInterceptor(
    errorMessageResponseInterceptor((msg: string, error) => {
      // 这里可以根据业务进行定制,你可以拿到 error 内的信息进行定制化处理，根据不同的 code 做不同的提示，而不是直接使用 message.error 提示 msg
      const responseData = error?.response?.data ?? {};
      const status = error?.response?.status;
      const businessCode = Number(responseData?.code || 0);

      // 优先级顺序：后端自定义消息 > 传入的消息 > 状态码默认消息
      let errorMessage = normalizeErrorMessage(
        responseData?.message ||
        responseData?.error ||
        responseData?.detail ||
        responseData?.msg ||
        msg,
      );

      if (businessCode && BUSINESS_ERROR_MESSAGE_MAP[businessCode]) {
        errorMessage =
          normalizeErrorMessage(responseData?.msg) ||
          BUSINESS_ERROR_MESSAGE_MAP[businessCode];
      }

      // 特殊处理429限流
      if (status === 429) {
        errorMessage =
          errorMessage || '请求过于频繁，请稍后再试（5分钟内不能重试）';
      }

      // 幂等冲突：相同请求处理中
      if (status === 409) {
        errorMessage =
          errorMessage || '相同请求处理中，请稍后重试（请勿更换 Idempotency-Key）';
      }

      // 特殊处理403禁止访问
      if (status === 403) {
        errorMessage = errorMessage || '您没有权限访问此资源';
      }

      // 特殊处理401未授权
      if (status === 401) {
        errorMessage = errorMessage || '认证失败，请重新登录';
      }

      // 打印完整错误信息便于调试
      console.error('[API Error]', {
        status,
        code: businessCode || undefined,
        message: errorMessage,
        data: responseData,
      });

      if (shouldSilenceBusinessTicketNotFound(error?.config?.url, status, businessCode)) {
        return;
      }

      if (shouldSilenceLogoutError(error?.config?.url)) {
        return;
      }

      // 显示错误消息
      if (errorMessage) {
        ElMessage.error(errorMessage || msg);
      }
    }),
  );

  return client;
}

export const requestClient = createRequestClient(apiURL, {
  responseReturn: 'body',
});

export const baseRequestClient = new RequestClient({ baseURL: apiURL });

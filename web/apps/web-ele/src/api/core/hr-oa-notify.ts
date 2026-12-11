import { requestClient } from '#/api/request';

export async function getHrOaNotifyStatusApi() {
  return requestClient.get<{ enabled: boolean }>('/api/core/hr/oa-notify/status');
}

export async function pushHrContractExpiringApi(within_days?: number) {
  return requestClient.post<{
    enabled: boolean;
    within_days: number;
    contracts: number;
    notified: number;
  }>('/api/core/hr/oa-notify/contract-expiring', {
    within_days: within_days ?? undefined,
  });
}

export async function testHrOaNotifyApi(data?: {
  title?: string;
  summary?: string;
  path?: string;
  recipient_user_ids?: string[];
}) {
  return requestClient.post('/api/core/hr/oa-notify/test', data || {});
}

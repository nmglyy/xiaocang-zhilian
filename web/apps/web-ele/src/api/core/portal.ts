import { requestClient } from '#/api/request';

const PORTAL = '/api/portal';

export interface PortalLoginResult {
  id: string;
  accessToken: string;
  refreshToken: string;
  expireTime: number;
  username: string;
  realName?: string;
  supplier_id: string;
  supplier_name: string;
}

export interface PortalMe {
  id: string;
  username: string;
  name?: string;
  supplier_id: string;
  supplier_name: string;
  coop_status: string;
  grade?: string;
}

export async function portalLoginApi(data: {
  username?: string;
  mobile?: string;
  password: string;
}) {
  return requestClient.post<PortalLoginResult>(`${PORTAL}/auth/login`, data);
}

export async function portalMeApi() {
  return requestClient.get<PortalMe>(`${PORTAL}/me`);
}

export async function portalRfqListApi() {
  return requestClient.get<any[]>(`${PORTAL}/rfq`);
}

export async function portalRfqDetailApi(id: string) {
  return requestClient.get<any>(`${PORTAL}/rfq/${id}`);
}

export async function portalRfqQuoteApi(
  rfqId: string,
  data: {
    line_id: string;
    price: number | string;
    tax_rate?: number | string;
    lead_time_days?: number;
    remark?: string;
  },
) {
  return requestClient.post(`${PORTAL}/rfq/${rfqId}/quote`, data);
}

export async function portalPoListApi() {
  return requestClient.get<any[]>(`${PORTAL}/po`);
}

export async function portalPoDetailApi(id: string) {
  return requestClient.get<any>(`${PORTAL}/po/${id}`);
}

export async function portalPoAckApi(
  poId: string,
  data: { action: 'confirmed' | 'rejected'; remark?: string },
) {
  return requestClient.post(`${PORTAL}/po/${poId}/ack`, data);
}

export async function portalAsnListApi() {
  return requestClient.get<any[]>(`${PORTAL}/asn`);
}

export async function portalAsnCreateApi(data: {
  purchase_order_id: string;
  expected_date?: string;
  remark?: string;
  lines: { purchase_order_item_id: string; quantity: number | string; remark?: string }[];
}) {
  return requestClient.post(`${PORTAL}/asn`, data);
}

export async function portalAsnSubmitApi(asnId: string) {
  return requestClient.post(`${PORTAL}/asn/${asnId}/submit`);
}

export async function portalPayableListApi() {
  return requestClient.get<any[]>(`${PORTAL}/payable`);
}

export async function portalInvoiceListApi() {
  return requestClient.get<any[]>(`${PORTAL}/invoice`);
}

export async function portalInvoiceCreateApi(data: {
  invoice_no: string;
  invoice_date: string;
  amount: number | string;
  tax_amount?: number | string;
  total_amount?: number | string;
  tax_rate?: number | string;
  invoice_code?: string;
  purchase_in_id?: string;
  remark?: string;
}) {
  return requestClient.post(`${PORTAL}/invoice`, data);
}

/** 内部管理 */
export async function listPortalAccountsApi(supplierId?: string) {
  return requestClient.get<any[]>('/api/core/srm/portal-account', {
    params: supplierId ? { supplier_id: supplierId } : undefined,
  });
}

export async function createPortalAccountApi(data: {
  supplier_id: string;
  username: string;
  password: string;
  name?: string;
  mobile?: string;
  email?: string;
}) {
  return requestClient.post('/api/core/srm/portal-account', data);
}

export async function setPortalAccountActiveApi(
  bindingId: string,
  isActive: boolean,
) {
  return requestClient.post(`/api/core/srm/portal-account/${bindingId}/active`, {
    is_active: isActive,
  });
}

export async function resetPortalPasswordApi(
  bindingId: string,
  password: string,
) {
  return requestClient.post(
    `/api/core/srm/portal-account/${bindingId}/reset-password`,
    { password },
  );
}

export async function listSrmAsnApi(status?: string) {
  return requestClient.get<any[]>('/api/core/srm/asn', {
    params: status ? { status } : undefined,
  });
}

export async function acceptSrmAsnApi(asnId: string) {
  return requestClient.post(`/api/core/srm/asn/${asnId}/accept`);
}

export async function rejectSrmAsnApi(asnId: string, reason?: string) {
  return requestClient.post(`/api/core/srm/asn/${asnId}/reject`, { reason });
}

export interface StatusUpdatePayload {
  status: string;
  remark?: string;
  operator?: string;
  reason?: string;
}

export function normalizeStatusUpdatePayload(
  payload: StatusUpdatePayload | string,
): StatusUpdatePayload {
  return typeof payload === 'string' ? { status: payload } : payload;
}

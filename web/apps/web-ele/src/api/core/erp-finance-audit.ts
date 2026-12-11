import { requestClient } from '#/api/request';

/**
 * 财务操作审计日志（FIN-P1-07）
 * 只读接口，覆盖反结账、反记账、作废、红字冲销、强制保存期初、核销/反核销、折旧计提等。
 */
export interface FinanceAuditLog {
  id: string;
  biz_type: string;
  biz_type_display?: null | string;
  biz_id: string;
  biz_number: string;
  action: string;
  action_display?: null | string;
  book_id?: null | string;
  book_name?: null | string;
  period_year?: null | number;
  period_month?: null | number;
  snapshot_before?: null | Record<string, unknown>;
  snapshot_after?: null | Record<string, unknown>;
  operator_name: string;
  ip_address: string;
  remark?: null | string;
  sys_create_datetime: string;
}

export interface FinanceAuditLogPage {
  items: FinanceAuditLog[];
  total: number;
}

export async function getFinanceAuditLogsApi(params?: {
  action?: string;
  biz_id?: string;
  biz_type?: string;
  end_date?: string;
  operator_name?: string;
  page?: number;
  pageSize?: number;
  period_month?: number;
  period_year?: number;
  start_date?: string;
}) {
  return requestClient.get<FinanceAuditLogPage>(
    '/api/core/finance/audit-logs',
    { params },
  );
}

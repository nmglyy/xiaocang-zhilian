import { requestClient } from '#/api/request';

export interface AccountBook {
  id: string;
  name: string;
  company_name?: string;
  tax_no?: string;
  standard: string;
  standard_display?: string;
  taxpayer_type?: string;
  taxpayer_type_display?: string;
  industry?: string;
  start_year: number;
  start_month: number;
  base_currency?: string;
  status: string;
  status_display?: string;
  is_default: boolean;
  require_approve: boolean;
  accountant?: string;
  closed_through_year?: number | null;
  closed_through_month?: number | null;
  remark?: string | null;
}

export interface AccountSubject {
  id: string;
  book_id?: string;
  code: string;
  name: string;
  subject_type: string;
  subject_type_display?: string;
  balance_direction: string;
  balance_direction_display?: string;
  parent_id?: string | null;
  level?: number;
  is_leaf: boolean;
  is_system: boolean;
  is_enabled: boolean;
  aux_customer?: boolean;
  aux_supplier?: boolean;
  aux_dept?: boolean;
  aux_employee?: boolean;
  aux_project?: boolean;
  aux_inventory?: boolean;
  is_cash_journal?: boolean;
  is_bank_journal?: boolean;
  enable_qty?: boolean;
  enable_fx?: boolean;
  remark?: string | null;
}

export interface VoucherEntry {
  id?: string;
  subject_id: string;
  subject_code?: string;
  subject_name?: string;
  summary?: string | null;
  debit_amount: number;
  credit_amount: number;
  line_no?: number;
  aux_customer_id?: string | null;
  aux_customer_name?: string | null;
  aux_supplier_id?: string | null;
  aux_supplier_name?: string | null;
  aux_dept_id?: string | null;
  aux_dept_name?: string | null;
  aux_employee_id?: string | null;
  aux_employee_name?: string | null;
  aux_project_id?: string | null;
  aux_project_name?: string | null;
  aux_inventory_id?: string | null;
  aux_inventory_name?: string | null;
}

export interface Voucher {
  id: string;
  book_id?: string;
  number: string;
  voucher_word?: string;
  voucher_date: string;
  summary?: string | null;
  status: string;
  status_display?: string;
  source_type: string;
  source_type_display?: string;
  source_id?: string | null;
  source_number?: string | null;
  total_debit: number;
  total_credit: number;
  remark?: string | null;
  attachment_count?: number;
  entries_count?: number;
  entries?: VoucherEntry[];
}

export interface VoucherAttachment {
  id: string;
  file_id: string;
  name: string;
  file_ext?: string | null;
  mime_type?: string | null;
  sort?: number;
}

export interface TrialBalanceRow {
  subject_id: string;
  subject_code: string;
  subject_name: string;
  subject_type: string;
  debit_amount: number;
  credit_amount: number;
  balance: number;
}

export interface TrialBalanceResult {
  as_of_date: string;
  rows: TrialBalanceRow[];
  total_debit: number;
  total_credit: number;
  balanced: boolean;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page?: number;
  page_size?: number;
}

export interface AccountingPeriod {
  id: string;
  book_id?: string;
  year: number;
  month: number;
  period_key?: string;
  status: 'open' | 'closed' | string;
  status_display?: string;
  pl_closed?: boolean;
  closed_at?: string | null;
  closed_by?: string | null;
  remark?: string | null;
  voucher_count?: number;
  month_debit?: number;
  month_credit?: number;
}

export interface JournalEntry {
  id: string;
  journal_type: string;
  entry_date: string;
  direction: string;
  amount: number;
  counterparty?: string;
  summary?: string;
  subject_id?: string | null;
  bank_account_name?: string;
  voucher_id?: string | null;
  remark?: string | null;
}

export interface FinanceDashboard {
  book_id: string;
  book_name: string;
  pending_approve: number;
  pending_post: number;
  month_voucher_count: number;
  month_debit: number;
  current_period: string;
  period_status: string;
  pl_closed: boolean;
}

// —— 账套 ——
export async function getAccountBooksApi(params?: Record<string, any>) {
  return requestClient.get<AccountBook[]>('/api/core/ledger/books', { params });
}

export async function getCurrentAccountBookApi() {
  return requestClient.get<AccountBook>('/api/core/ledger/books/current');
}

export async function createAccountBookApi(data: Partial<AccountBook> & { make_default?: boolean }) {
  return requestClient.post<AccountBook>('/api/core/ledger/books', data);
}

export async function updateAccountBookApi(id: string, data: Partial<AccountBook>) {
  return requestClient.put<AccountBook>(`/api/core/ledger/books/${id}`, data);
}

export async function setDefaultAccountBookApi(id: string) {
  return requestClient.post<AccountBook>(`/api/core/ledger/books/${id}/set-default`);
}

// —— 科目 ——
export async function seedLedgerSubjectsApi() {
  return requestClient.post('/api/core/ledger/subjects/seed');
}

export async function getLedgerSubjectsApi(params?: Record<string, any>) {
  return requestClient.get<PaginatedResponse<AccountSubject> | AccountSubject[]>(
    '/api/core/ledger/subjects',
    { params },
  );
}

export async function getAllLedgerSubjectsApi(onlyLeaf = true) {
  return requestClient.get<AccountSubject[]>('/api/core/ledger/subjects/all', {
    params: { only_leaf: onlyLeaf },
  });
}

export async function createLedgerSubjectApi(data: Partial<AccountSubject>) {
  return requestClient.post<AccountSubject>('/api/core/ledger/subjects', data);
}

export async function updateLedgerSubjectApi(id: string, data: Partial<AccountSubject>) {
  return requestClient.put<AccountSubject>(`/api/core/ledger/subjects/${id}`, data);
}

export async function deleteLedgerSubjectApi(id: string) {
  return requestClient.delete(`/api/core/ledger/subjects/${id}`);
}

// —— 凭证 ——
export async function getLedgerVouchersApi(params?: Record<string, any>) {
  return requestClient.get<PaginatedResponse<Voucher> | Voucher[]>(
    '/api/core/ledger/vouchers',
    { params },
  );
}

export async function getNextVoucherNumberApi() {
  return requestClient.get<{ number: string }>('/api/core/ledger/vouchers/number/next');
}

export async function getLedgerVoucherDetailApi(id: string) {
  return requestClient.get<Voucher>(`/api/core/ledger/vouchers/${id}`);
}

export async function createLedgerVoucherApi(data: {
  number?: string;
  voucher_word?: string;
  voucher_date: string;
  summary?: string;
  remark?: string;
  auto_post?: boolean;
  entries: Array<{
    subject_id: string;
    summary?: string;
    debit_amount: number;
    credit_amount: number;
  }>;
}) {
  return requestClient.post<Voucher>('/api/core/ledger/vouchers', data);
}

export async function approveLedgerVoucherApi(id: string) {
  return requestClient.post<Voucher>(`/api/core/ledger/vouchers/${id}/approve`);
}

export async function unapproveLedgerVoucherApi(id: string) {
  return requestClient.post<Voucher>(`/api/core/ledger/vouchers/${id}/unapprove`);
}

export async function postLedgerVoucherApi(id: string) {
  return requestClient.post<Voucher>(`/api/core/ledger/vouchers/${id}/post`);
}

export async function voidLedgerVoucherApi(id: string) {
  return requestClient.post(`/api/core/ledger/vouchers/${id}/void`);
}

export async function redReverseLedgerVoucherApi(id: string) {
  return requestClient.post<Voucher>(`/api/core/ledger/vouchers/${id}/red-reverse`);
}

export async function unpostLedgerVoucherApi(id: string) {
  return requestClient.post<Voucher>(`/api/core/ledger/vouchers/${id}/unpost`);
}

export async function updateLedgerVoucherApi(
  id: string,
  data: {
    number?: string;
    voucher_word?: string;
    voucher_date?: string;
    summary?: string;
    remark?: string;
    entries: Array<{
      subject_id: string;
      summary?: string;
      debit_amount: number;
      credit_amount: number;
    }>;
  },
) {
  return requestClient.put<Voucher>(`/api/core/ledger/vouchers/${id}`, data);
}

export async function exportLedgerVouchersApi(year?: number, month?: number) {
  return requestClient.get<{ file_url: string }>('/api/core/ledger/export/vouchers', {
    params: { year, month },
  });
}

export async function getTrialBalanceApi(asOfDate?: string) {
  return requestClient.get<TrialBalanceResult>('/api/core/ledger/trial-balance', {
    params: asOfDate ? { as_of_date: asOfDate } : undefined,
  });
}

// —— 期间 ——
export async function getAccountingPeriodsApi(year?: number) {
  return requestClient.get<AccountingPeriod[]>('/api/core/ledger/periods', {
    params: year ? { year } : undefined,
  });
}

export async function checkPeriodCloseApi(year: number, month: number) {
  return requestClient.get<{
    year: number;
    month: number;
    blocking: boolean;
    checks: Array<{ code: string; level: string; message: string; count?: number }>;
  }>('/api/core/ledger/periods/check', { params: { year, month } });
}

export async function plClosePeriodApi(data: { year: number; month: number; remark?: string }) {
  return requestClient.post('/api/core/ledger/periods/pl-close', data);
}

export async function closeAccountingPeriodApi(data: {
  year: number;
  month: number;
  remark?: string;
}) {
  return requestClient.post<AccountingPeriod>('/api/core/ledger/periods/close', data);
}

export async function reopenAccountingPeriodApi(data: {
  year: number;
  month: number;
  remark?: string;
}) {
  return requestClient.post<AccountingPeriod>('/api/core/ledger/periods/reopen', data);
}

// —— 报表 ——
export async function getGeneralLedgerApi(params?: {
  year?: number;
  month?: number;
  subject_id?: string;
}) {
  return requestClient.get<{ rows: any[] }>('/api/core/ledger/reports/general-ledger', {
    params,
  });
}

export async function getSubsidiaryLedgerApi(params: {
  subject_id: string;
  start_date?: string;
  end_date?: string;
}) {
  return requestClient.get('/api/core/ledger/reports/subsidiary-ledger', { params });
}

export async function getBalanceSheetApi(asOf?: string) {
  return requestClient.get('/api/core/ledger/reports/balance-sheet', {
    params: asOf ? { as_of: asOf } : undefined,
  });
}

export async function getIncomeStatementApi(year?: number, month?: number) {
  return requestClient.get('/api/core/ledger/reports/income-statement', {
    params: { year, month },
  });
}

export async function getCashFlowApi(year?: number, month?: number) {
  return requestClient.get('/api/core/ledger/reports/cash-flow', {
    params: { year, month },
  });
}

export async function getSubjectBalanceApi(year?: number, month?: number) {
  return requestClient.get<{ rows: any[] }>('/api/core/ledger/reports/subject-balance', {
    params: { year, month },
  });
}

export async function getAuxLedgerApi(params: {
  aux_type?: string;
  year?: number;
  month?: number;
}) {
  return requestClient.get<{ rows: any[] }>('/api/core/ledger/reports/aux-ledger', {
    params,
  });
}

export async function getDimensionProfitApi(params: {
  dim?: 'project' | 'dept';
  year?: number;
  month?: number;
}) {
  return requestClient.get<{
    dim: string;
    dim_label: string;
    year: number;
    month: number;
    rows: any[];
    total: Record<string, number | string>;
    hint?: string;
  }>('/api/core/ledger/reports/dimension-profit', { params });
}

export async function exportSubjectBalanceApi(year?: number, month?: number) {
  return requestClient.get<{ file_url: string }>('/api/core/ledger/export/subject-balance', {
    params: { year, month },
  });
}

export async function getOpeningBalancesApi(year?: number, month?: number) {
  return requestClient.get<{
    rows: Array<{
      subject_id: string;
      subject_code: string;
      subject_name: string;
      opening_debit: number;
      opening_credit: number;
      balance_direction?: string;
    }>;
    total_debit: number;
    total_credit: number;
    balanced: boolean;
  }>('/api/core/ledger/opening-balances', { params: { year, month } });
}

export async function saveOpeningBalancesApi(data: {
  year?: number;
  month?: number;
  rows: Array<{ subject_id: string; opening_debit: number; opening_credit: number }>;
}) {
  return requestClient.post('/api/core/ledger/opening-balances', data);
}

// —— 日记账 ——
export async function getJournalsApi(params?: Record<string, any>) {
  return requestClient.get<PaginatedResponse<JournalEntry> | JournalEntry[]>(
    '/api/core/ledger/journals',
    { params },
  );
}

export async function createJournalApi(data: {
  journal_type: string;
  entry_date: string;
  direction: string;
  amount: number;
  counterparty?: string;
  summary?: string;
  subject_id?: string;
  bank_account_name?: string;
  auto_voucher?: boolean;
}) {
  return requestClient.post<JournalEntry>('/api/core/ledger/journals', data);
}

// —— 固资 / 税务 / 看板 ——
export async function getFixedAssetsApi(params?: Record<string, any>) {
  return requestClient.get('/api/core/ledger/fixed-assets', { params });
}

export async function createFixedAssetApi(data: Record<string, any>) {
  return requestClient.post('/api/core/ledger/fixed-assets', data);
}

export async function depreciateFixedAssetsApi(year?: number, month?: number) {
  return requestClient.post('/api/core/ledger/fixed-assets/depreciate', {}, {
    params: { year, month },
  });
}

export async function getTaxEstimatesApi(params?: Record<string, any>) {
  return requestClient.get('/api/core/ledger/tax-estimates', { params });
}

export async function createTaxEstimateApi(data: Record<string, any>) {
  return requestClient.post('/api/core/ledger/tax-estimates', data);
}

export async function getFinanceDashboardApi() {
  return requestClient.get<FinanceDashboard>('/api/core/ledger/dashboard');
}

export async function getBossDashboardApi() {
  return requestClient.get<Record<string, any>>('/api/core/ledger/boss-dashboard');
}

export async function exportBossDashboardApi() {
  return requestClient.get<{ file_url: string }>('/api/core/ledger/boss-dashboard/export');
}

export async function getFinanceFeaturesApi() {
  return requestClient.get<Record<string, any>>('/api/core/ledger/features');
}

export async function getVoucherTemplatesApi() {
  return requestClient.get<any[]>('/api/core/ledger/voucher-templates');
}

export async function createVoucherTemplateApi(data: Record<string, any>) {
  return requestClient.post('/api/core/ledger/voucher-templates', data);
}

export async function createVoucherFromTaxInvoiceApi(invoiceId: string) {
  return requestClient.post(`/api/core/ledger/tax-invoices/${invoiceId}/create-voucher`);
}

export async function getTaxWorksheetApi(year: number, month: number) {
  return requestClient.get<Record<string, any>>('/api/core/ledger/tax-worksheet', {
    params: { year, month },
  });
}

export async function getBankStatementsApi(params?: { year?: number; month?: number }) {
  return requestClient.get<any[]>('/api/core/ledger/bank-statements', { params });
}

export async function createBankStatementApi(data: Record<string, any>) {
  return requestClient.post('/api/core/ledger/bank-statements', data);
}

export async function matchBankStatementApi(lineId: string, journalId: string) {
  return requestClient.post(`/api/core/ledger/bank-statements/${lineId}/match`, null, {
    params: { journal_id: journalId },
  });
}

export async function unmatchBankStatementApi(lineId: string) {
  return requestClient.post(`/api/core/ledger/bank-statements/${lineId}/unmatch`);
}

export async function getBadDebtPreviewApi(params: {
  year: number;
  month: number;
  opening_rate?: number;
  within_30_rate?: number;
  within_60_rate?: number;
  within_90_rate?: number;
  over_90_rate?: number;
}) {
  return requestClient.get<Record<string, any>>('/api/core/ledger/bad-debt/preview', {
    params,
  });
}

export async function createBadDebtProvisionApi(params: {
  year: number;
  month: number;
  opening_rate?: number;
  within_30_rate?: number;
  within_60_rate?: number;
  within_90_rate?: number;
  over_90_rate?: number;
  remark?: string;
}) {
  return requestClient.post<Record<string, any>>(
    '/api/core/ledger/bad-debt/provision',
    null,
    { params },
  );
}

export async function voidBadDebtProvisionApi(params: {
  year: number;
  month: number;
  remark?: string;
}) {
  return requestClient.post<Record<string, any>>(
    '/api/core/ledger/bad-debt/void',
    null,
    { params },
  );
}

export async function getBadDebtRecordsApi() {
  return requestClient.get<Record<string, any>[]>(
    '/api/core/ledger/bad-debt/records',
  );
}

export async function autoMatchBankStatementsApi(params: {
  year: number;
  month: number;
  bank_account_name?: string;
  date_tolerance_days?: number;
}) {
  return requestClient.post<Record<string, any>>(
    '/api/core/ledger/bank-statements/auto-match',
    null,
    { params },
  );
}

export async function getBankReconciliationApi(
  year: number,
  month: number,
  params?: { bank_account_name?: string; opening_statement_balance?: number },
) {
  return requestClient.get<Record<string, any>>('/api/core/ledger/bank-reconciliation', {
    params: { year, month, ...params },
  });
}

export async function createFixedAssetChangeApi(data: Record<string, any>) {
  return requestClient.post('/api/core/ledger/fixed-assets/changes', data);
}

export async function getFixedAssetChangesApi() {
  return requestClient.get<any[]>('/api/core/ledger/fixed-assets/changes');
}

export async function copyLedgerVoucherApi(id: string, voucherDate?: string) {
  return requestClient.post<Voucher>(`/api/core/ledger/vouchers/${id}/copy`, null, {
    params: voucherDate ? { voucher_date: voucherDate } : undefined,
  });
}

export async function renumberLedgerVouchersApi(
  year: number,
  month: number,
  voucherWord = '记',
) {
  return requestClient.post<Record<string, any>>('/api/core/ledger/vouchers/renumber', null, {
    params: { year, month, voucher_word: voucherWord },
  });
}

export async function getLedgerVoucherPrintApi(id: string) {
  return requestClient.get<Record<string, any>>(`/api/core/ledger/vouchers/${id}/print`);
}

export async function getFinanceImportTemplateApi(kind: string) {
  return requestClient.get(`/api/core/ledger/import/template/${kind}`, {
    responseType: 'blob',
  });
}

export async function importLedgerSubjectsApi(file: File) {
  const form = new FormData();
  form.append('file', file);
  return requestClient.post<Record<string, any>>('/api/core/ledger/import/subjects', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
}

export async function importLedgerVouchersApi(file: File) {
  const form = new FormData();
  form.append('file', file);
  return requestClient.post<Record<string, any>>('/api/core/ledger/import/vouchers', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
}

export async function importBankStatementsApi(file: File) {
  const form = new FormData();
  form.append('file', file);
  return requestClient.post<Record<string, any>>(
    '/api/core/ledger/import/bank-statements',
    form,
    { headers: { 'Content-Type': 'multipart/form-data' } },
  );
}

export async function getAccountingProjectsApi() {
  return requestClient.get<any[]>('/api/core/ledger/projects');
}

export async function getExpenseAllocationsApi(year?: number, month?: number) {
  return requestClient.get<any[]>('/api/core/ledger/expense-allocations', {
    params: { year, month },
  });
}

export async function getUnallocatedExpenseApi(params: {
  subject_id: string;
  dim?: string;
  year?: number;
  month?: number;
}) {
  return requestClient.get<{
    unallocated_amount: number | string;
    subject_code?: string;
    subject_name?: string;
  }>('/api/core/ledger/expense-allocations/unallocated', { params });
}

export async function createExpenseAllocationApi(data: {
  subject_id: string;
  dim: string;
  method: string;
  total_amount: number;
  alloc_date?: string;
  year?: number;
  month?: number;
  remark?: string;
  lines: Array<{ target_id: string; target_name: string; weight?: number }>;
}) {
  return requestClient.post('/api/core/ledger/expense-allocations', data);
}

export async function postExpenseAllocationApi(id: string) {
  return requestClient.post(`/api/core/ledger/expense-allocations/${id}/post`);
}

export async function voidExpenseAllocationApi(id: string) {
  return requestClient.post(`/api/core/ledger/expense-allocations/${id}/void`);
}

export async function createAccountingProjectApi(data: {
  code: string;
  name: string;
  remark?: string;
}) {
  return requestClient.post('/api/core/ledger/projects', data);
}

export async function getDepreciationDetailApi(year: number, month: number) {
  return requestClient.get<Record<string, any>>(
    '/api/core/ledger/fixed-assets/depreciation-detail',
    { params: { year, month } },
  );
}

export async function getVoucherAttachmentsApi(voucherId: string) {
  return requestClient.get<VoucherAttachment[]>(
    `/api/core/ledger/vouchers/${voucherId}/attachments`,
  );
}

export async function addVoucherAttachmentApi(
  voucherId: string,
  data: { file_id: string; name?: string; sort?: number },
) {
  return requestClient.post<VoucherAttachment>(
    `/api/core/ledger/vouchers/${voucherId}/attachments`,
    data,
  );
}

export async function deleteVoucherAttachmentApi(
  voucherId: string,
  attachmentId: string,
) {
  return requestClient.delete(
    `/api/core/ledger/vouchers/${voucherId}/attachments/${attachmentId}`,
  );
}

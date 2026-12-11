export const ERP_RECEIPT_ROUTE_CANDIDATES = [
  '/erp/finance/receipt',
  '/_core/erp/finance/receipt/index',
];

export const ERP_PAYMENT_ROUTE_CANDIDATES = [
  '/erp/finance/payment',
  '/_core/erp/finance/payment/index',
];

/** @deprecated 优先使用 resolveErpRoute + candidates */
export const ERP_RECEIPT_ROUTE = ERP_RECEIPT_ROUTE_CANDIDATES[0]!;
/** @deprecated 优先使用 resolveErpRoute + candidates */
export const ERP_PAYMENT_ROUTE = ERP_PAYMENT_ROUTE_CANDIDATES[0]!;

const RECEIPT_PREFILL_KEY = 'erp:writeoff:receipt';
const PAYMENT_PREFILL_KEY = 'erp:writeoff:payment';

export interface ReceiptWriteOffPrefill {
  clientId: string;
  salesOutId?: string;
  salesOutNumber?: string;
  /** sales_out | opening | advance */
  settleType?: 'sales_out' | 'opening' | 'advance';
  amount?: number;
  remark?: string;
}

export interface PaymentWriteOffPrefill {
  supplierId: string;
  purchaseInId?: string;
  purchaseInNumber?: string;
  /** purchase_in | opening | advance */
  settleType?: 'purchase_in' | 'opening' | 'advance';
  amount?: number;
  remark?: string;
}

type RouteLike = {
  getRoutes: () => Array<{ path: string }>;
};

const UNSETTLEABLE_STATUSES = new Set(['draft', 'pending', 'cancelled']);

export function remainingSettleAmount(total?: number, settled?: number) {
  return Math.max(Number(total || 0) - Number(settled || 0), 0);
}

export function canSettleDocument(status?: string, remaining?: number) {
  if (status && UNSETTLEABLE_STATUSES.has(status)) return false;
  return Number(remaining || 0) > 0;
}

/**
 * 在已注册路由中解析可用的 ERP 页面路径。
 * 兼容菜单 path 为 /erp/... 或组件路径 /_core/erp/... 两种写法。
 */
export function resolveErpRoute(
  router: RouteLike | undefined,
  candidates: string[],
  componentHint?: string,
): string {
  const fallback = candidates[0] || '/';
  try {
    const routes = router?.getRoutes?.() || [];
    const paths = new Set(routes.map((r) => r.path));

    for (const candidate of candidates) {
      if (paths.has(candidate)) return candidate;
    }

    if (componentHint) {
      const hint = componentHint.replace(/^\//, '').replace(/\/index$/, '');
      const matched = routes.find((r) => {
        const p = String(r.path || '');
        return p.includes(hint) || p.endsWith(componentHint);
      });
      if (matched?.path) return matched.path;
    }
  } catch {
    // ignore
  }
  return fallback;
}

export function resolveReceiptRoute(router?: RouteLike) {
  return resolveErpRoute(
    router,
    ERP_RECEIPT_ROUTE_CANDIDATES,
    '/_core/erp/finance/receipt/index',
  );
}

export function resolvePaymentRoute(router?: RouteLike) {
  return resolveErpRoute(
    router,
    ERP_PAYMENT_ROUTE_CANDIDATES,
    '/_core/erp/finance/payment/index',
  );
}

export function setReceiptWriteOffPrefill(data: ReceiptWriteOffPrefill) {
  sessionStorage.setItem(RECEIPT_PREFILL_KEY, JSON.stringify(data));
}

export function consumeReceiptWriteOffPrefill(): ReceiptWriteOffPrefill | null {
  const raw = sessionStorage.getItem(RECEIPT_PREFILL_KEY);
  if (!raw) return null;
  sessionStorage.removeItem(RECEIPT_PREFILL_KEY);
  try {
    return JSON.parse(raw) as ReceiptWriteOffPrefill;
  } catch {
    return null;
  }
}

export function setPaymentWriteOffPrefill(data: PaymentWriteOffPrefill) {
  sessionStorage.setItem(PAYMENT_PREFILL_KEY, JSON.stringify(data));
}

export function consumePaymentWriteOffPrefill(): PaymentWriteOffPrefill | null {
  const raw = sessionStorage.getItem(PAYMENT_PREFILL_KEY);
  if (!raw) return null;
  sessionStorage.removeItem(PAYMENT_PREFILL_KEY);
  try {
    return JSON.parse(raw) as PaymentWriteOffPrefill;
  } catch {
    return null;
  }
}

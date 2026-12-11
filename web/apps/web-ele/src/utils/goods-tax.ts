import { getTaxRateOptionsApi } from '#/api/core/erp-base';

/** 中国常见增值税税率（%）——税率档案只能选这些档位 */
export const CHINA_VAT_RATES = [0, 1, 3, 5, 6, 9, 13] as const;

export type TaxRateSelectOption = { label: string; value: number };

export interface TaxProfileOption {
  id: string;
  name: string;
  rate: number;
  price_includes_tax: boolean;
  label: string;
}

export function formatTaxRateOption(rate: number): TaxRateSelectOption {
  const value = Number(rate) || 0;
  if (value === 0) return { label: '0%（免税）', value: 0 };
  return { label: `${value}%`, value };
}

export function taxProfileLabel(item: {
  name?: string;
  rate?: number;
  price_includes_tax?: boolean;
}) {
  const rate = Number(item.rate) || 0;
  const flag = item.price_includes_tax ? '含税' : '不含税';
  return `${item.name || '税率'} ${rate}% ${flag}`;
}

let taxProfileCache: Promise<TaxProfileOption[]> | null = null;

export function loadTaxProfiles(): Promise<TaxProfileOption[]> {
  if (!taxProfileCache) {
    taxProfileCache = getTaxRateOptionsApi()
      .then((list) =>
        (list || []).map((item) => ({
          id: item.id,
          name: item.name,
          rate: Number(item.rate) || 0,
          price_includes_tax: !!item.price_includes_tax,
          label: taxProfileLabel(item),
        })),
      )
      .catch((error) => {
        taxProfileCache = null;
        throw error;
      });
  }
  return taxProfileCache;
}

/** 界面上的单价：含税档案显示含税价，保存时再倒算不含税单价。 */
export function presentUnitPrice(
  exclusivePrice: number | string | undefined,
  row: { tax_rate?: number; price_includes_tax?: boolean },
) {
  const price = Number(exclusivePrice) || 0;
  const rate = Number(row.tax_rate) || 0;
  if (row.price_includes_tax && rate > 0) {
    return Number((price * (1 + rate / 100)).toFixed(4));
  }
  return price;
}

export function submitUnitPrice(
  shownPrice: number | string | undefined,
  row: { tax_rate?: number; price_includes_tax?: boolean },
) {
  return exclusiveUnitPrice(shownPrice, Number(row.tax_rate) || 0, !!row.price_includes_tax);
}

export function taxedLineAmount(
  quantity: number | string | undefined,
  shownPrice: number | string | undefined,
  row: { tax_rate?: number; price_includes_tax?: boolean },
) {
  const qty = Number(quantity) || 0;
  const price = Number(shownPrice) || 0;
  if (row.price_includes_tax) return qty * price;
  return qty * price * (1 + (Number(row.tax_rate) || 0) / 100);
}

export function applyTaxProfile(
  row: Record<string, any>,
  tax: { id?: string; rate?: number; price_includes_tax?: boolean } | null | undefined,
  priceKey: string,
) {
  const prevInclusive = !!row.price_includes_tax;
  const prevRate = Number(row.tax_rate) || 0;
  const nextInclusive = !!tax?.price_includes_tax;
  const nextRate = Number(tax?.rate) || 0;
  let price = Number(row[priceKey]) || 0;
  if (prevInclusive && !nextInclusive) {
    price = exclusiveUnitPrice(price, prevRate, true);
  } else if (!prevInclusive && nextInclusive) {
    price = Number((price * (1 + nextRate / 100)).toFixed(4));
  } else if (prevInclusive && nextInclusive && prevRate !== nextRate) {
    const exclusive = exclusiveUnitPrice(price, prevRate, true);
    price = Number((exclusive * (1 + nextRate / 100)).toFixed(4));
  }
  row[priceKey] = price;
  row.tax_profile_id = tax?.id || '';
  row.tax_rate = nextRate;
  row.price_includes_tax = nextInclusive;
}

/** 单据行单价按不含税存储。档案标价含税时，选商品先倒算出不含税单价。 */
export function exclusiveUnitPrice(
  price: number | string | undefined,
  rate: number,
  priceIncludesTax: boolean,
) {
  const raw = Number(price) || 0;
  if (priceIncludesTax && rate > 0) {
    return Number((raw / (1 + rate / 100)).toFixed(4));
  }
  return raw;
}

export function applyInputTax(goods: {
  purchase_price?: number;
  input_tax_rate?: number;
  input_price_includes_tax?: boolean;
}) {
  const taxRate = Number(goods.input_tax_rate) || 0;
  return {
    price: exclusiveUnitPrice(goods.purchase_price, taxRate, !!goods.input_price_includes_tax),
    tax_rate: taxRate,
  };
}

export function applyOutputTax(goods: {
  retail_price?: number;
  output_tax_rate?: number;
  output_price_includes_tax?: boolean;
}) {
  const taxRate = Number(goods.output_tax_rate) || 0;
  return {
    price: exclusiveUnitPrice(goods.retail_price, taxRate, !!goods.output_price_includes_tax),
    tax_rate: taxRate,
  };
}

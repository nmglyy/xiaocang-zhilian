export function formatDetailAmount(value: Date | null | number | string | undefined) {
  const amount = Number(value ?? 0);
  if (!Number.isFinite(amount)) {
    return '¥0.00';
  }
  return `¥${amount.toFixed(2)}`;
}

export function formatDetailDate(value: Date | null | number | string | undefined) {
  if (!value) {
    return '-';
  }

  if (typeof value === 'string') {
    const normalized = value.includes('T') ? value.replace('T', ' ') : value;
    return normalized.length >= 19 ? normalized.slice(0, 19) : normalized;
  }

  if (value instanceof Date) {
    return value.toLocaleString();
  }

  return String(value);
}

export function formatDetailNumber(value: Date | null | number | string | undefined) {
  const number = Number(value ?? 0);
  if (!Number.isFinite(number)) {
    return '0';
  }
  return `${number}`;
}

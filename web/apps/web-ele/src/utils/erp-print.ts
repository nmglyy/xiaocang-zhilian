import { preferences } from '@vben/preferences';

export type PrintMetaItem = {
  label: string;
  value: unknown;
};

export type PrintSummaryItem = {
  label: string;
  value: unknown;
};

export type PrintColumn<Row> = {
  title: string;
  width?: string;
  align?: 'center' | 'left' | 'right';
  value: (row: Row, index: number) => unknown;
};

export type PrintSignatureItem = {
  label: string;
  value?: unknown;
};

export type SimplePrintDocumentOptions<Row> = {
  title: string;
  companyName?: string;
  docNumber?: unknown;
  /** 右上角条码，默认按单号生成；传 false 可关闭 */
  barcode?: unknown | false;
  meta: PrintMetaItem[];
  columns: PrintColumn<Row>[];
  rows: Row[];
  summary?: PrintSummaryItem[];
  remark?: unknown;
  signatures?: PrintSignatureItem[];
  footerLeft?: unknown;
  footerRight?: unknown;
  emptyText?: string;
};

/** Code 128 条宽模式（B/S 交替，共 6 段） */
const CODE128_PATTERNS = [
  '212222', '222122', '222221', '121223', '121322', '131222', '122213', '122312', '132212',
  '221213', '221312', '231212', '112232', '122132', '122231', '113222', '123122', '123221',
  '223211', '221132', '221231', '213212', '223112', '312131', '311222', '321122', '321221',
  '312212', '322112', '322211', '212123', '212321', '232121', '111323', '131123', '131321',
  '112313', '132113', '132311', '211313', '231113', '231311', '112133', '112331', '132131',
  '113123', '113321', '133121', '313121', '211331', '231131', '213113', '213311', '213131',
  '311123', '311321', '331121', '312113', '312311', '332111', '314111', '221411', '431111',
  '111224', '111422', '121124', '121421', '141122', '141221', '112214', '112412', '122114',
  '122411', '142112', '142211', '241211', '221114', '413111', '241112', '134111', '111242',
  '121142', '121241', '114212', '124112', '124211', '411212', '421112', '421211', '212141',
  '214121', '412121', '111143', '111341', '131141', '114113', '114311', '411113', '411311',
  '113141', '114131', '311141', '411131', '211412', '211214', '211232', '2331112',
] as const;

/**
 * 按单据号生成 Code128-B SVG，供打印右上角扫码识别。
 * 仅支持常见 ASCII（空格~DEL）；非法字符会跳过。
 */
export function buildCode128Svg(
  value: string,
  options?: { height?: number; moduleWidth?: number; quietModules?: number },
): string {
  const text = String(value ?? '').trim();
  if (!text) return '';

  const height = options?.height ?? 36;
  const moduleWidth = options?.moduleWidth ?? 1.2;
  const quietModules = options?.quietModules ?? 10;

  const codes: number[] = [104]; // Start B
  for (const ch of text) {
    const code = ch.charCodeAt(0) - 32;
    if (code < 0 || code > 95) continue;
    codes.push(code);
  }
  if (codes.length === 1) return '';

  let checksum = codes[0]!;
  for (let i = 1; i < codes.length; i += 1) {
    checksum += codes[i]! * i;
  }
  codes.push(checksum % 103);
  codes.push(106); // Stop

  let modules = quietModules;
  const bars: Array<{ x: number; w: number }> = [];
  for (const code of codes) {
    const pattern = CODE128_PATTERNS[code];
    if (!pattern) continue;
    let bar = true;
    for (const digit of pattern) {
      const w = Number(digit);
      if (bar) bars.push({ x: modules, w });
      modules += w;
      bar = !bar;
    }
  }
  modules += quietModules;

  const width = modules * moduleWidth;
  const rects = bars
    .map(
      (bar) =>
        `<rect x="${(bar.x * moduleWidth).toFixed(2)}" y="0" width="${(bar.w * moduleWidth).toFixed(2)}" height="${height}" fill="#000"/>`,
    )
    .join('');

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width.toFixed(2)}" height="${height}" viewBox="0 0 ${width.toFixed(2)} ${height}" role="img" aria-label="${escapePrintHtml(text)}">${rects}</svg>`;
}

function buildBarcodeBlock(docNumber: unknown, barcode: unknown | false | undefined) {
  if (barcode === false) return '';
  const codeValue = String((barcode === undefined || barcode === null || barcode === '' ? docNumber : barcode) ?? '').trim();
  if (!codeValue) return '';

  const svg = buildCode128Svg(codeValue);
  if (!svg) return '';

  return `
    <div class="barcode-box">
      ${svg}
      <div class="barcode-text">${escapePrintHtml(codeValue)}</div>
    </div>
  `;
}

export function escapePrintHtml(value: unknown): string {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export function formatPrintNumber(value: unknown): string {
  const number = Number(value ?? 0);
  return Number.isFinite(number) ? number.toFixed(2) : '0.00';
}

function buildMeta(items: PrintMetaItem[]) {
  return items
    .map(
      (item) => `
        <div class="meta-item">
          <span class="meta-label">${escapePrintHtml(item.label)}：</span>
          <span class="meta-value">${escapePrintHtml(item.value || '-')}</span>
        </div>
      `,
    )
    .join('');
}

function buildHeader(columns: PrintColumn<any>[]) {
  return columns
    .map(
      (column) =>
        `<th${column.width ? ` style="width: ${column.width};"` : ''}>${escapePrintHtml(column.title)}</th>`,
    )
    .join('');
}

function buildRows<Row>(columns: PrintColumn<Row>[], rows: Row[], emptyText: string) {
  if (!rows.length) {
    return `<tr><td colspan="${columns.length}" style="text-align:center;">${escapePrintHtml(emptyText)}</td></tr>`;
  }

  return rows
    .map((row, index) => {
      const cells = columns
        .map((column) => {
          const alignClass =
            column.align === 'right'
              ? 'text-right'
              : column.align === 'center'
                ? 'text-center'
                : '';
          return `<td${alignClass ? ` class="${alignClass}"` : ''}>${escapePrintHtml(column.value(row, index))}</td>`;
        })
        .join('');
      return `<tr>${cells}</tr>`;
    })
    .join('');
}

function buildSummary(summary: PrintSummaryItem[]) {
  if (!summary.length) return '';

  const rows = summary
    .map(
      (item) => `
        <tr>
          <td>${escapePrintHtml(item.label)}</td>
          <td class="text-right amount">${escapePrintHtml(item.value)}</td>
        </tr>
      `,
    )
    .join('');

  return `
    <div class="summary">
      <table class="summary-table">
        <tbody>${rows}</tbody>
      </table>
    </div>
  `;
}

function buildSignatures(signatures: PrintSignatureItem[]) {
  if (!signatures.length) return '';
  const items = signatures
    .map(
      (item) => `
        <div class="sign-item">
          <div class="sign-label">${escapePrintHtml(item.label)}：</div>
          <div class="sign-line">${escapePrintHtml(item.value || '')}</div>
        </div>
      `,
    )
    .join('');
  return `<div class="signatures">${items}</div>`;
}

export function buildSimplePrintHtml<Row>(options: SimplePrintDocumentOptions<Row>) {
  const {
    title,
    companyName = resolvePrintCompanyName(),
    docNumber = '',
    barcode,
    meta,
    columns,
    rows,
    summary = [],
    remark = '',
    signatures = [
      { label: '制单' },
      { label: '审核' },
      { label: '仓管' },
      { label: '签收' },
    ],
    footerLeft = '',
    footerRight = '',
    emptyText = '暂无明细',
  } = options;

  const barcodeHtml = buildBarcodeBlock(docNumber, barcode);
  const hasBarcode = Boolean(barcodeHtml);

  return `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <title>${escapePrintHtml(title)}${docNumber ? ` - ${escapePrintHtml(docNumber)}` : ''}</title>
  <style>
    @page { size: A4; margin: 12mm; }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 0;
      color: #111;
      font-family: "SimSun", "Songti SC", "Microsoft YaHei", serif;
      font-size: 12px;
      line-height: 1.45;
      background: #fff;
    }
    .sheet { width: 100%; position: relative; }
    .sheet-head {
      position: relative;
      min-height: ${hasBarcode ? '64px' : 'auto'};
      margin-bottom: 8px;
      padding-right: ${hasBarcode ? '168px' : '0'};
    }
    .company {
      text-align: center;
      font-size: 14px;
      color: #333;
      margin-bottom: 4px;
      letter-spacing: 1px;
    }
    .title {
      margin: 0 0 4px;
      text-align: center;
      font-size: 22px;
      font-weight: 700;
      letter-spacing: 6px;
    }
    .doc-no {
      text-align: ${hasBarcode ? 'left' : 'right'};
      margin-bottom: 2px;
      color: #333;
    }
    .doc-no strong { letter-spacing: 1px; }
    .barcode-box {
      position: absolute;
      top: 0;
      right: 0;
      width: 156px;
      text-align: center;
      line-height: 1;
    }
    .barcode-box svg {
      display: block;
      width: 100%;
      height: 36px;
    }
    .barcode-text {
      margin-top: 2px;
      font-size: 10px;
      letter-spacing: 0.5px;
      color: #222;
      word-break: break-all;
    }
    .meta {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 6px 16px;
      margin-bottom: 10px;
      border-top: 1px solid #222;
      border-bottom: 1px solid #222;
      padding: 8px 0;
    }
    .meta-item { min-height: 18px; }
    .meta-label { color: #444; }
    .meta-value { word-break: break-all; }
    table.lines {
      width: 100%;
      border-collapse: collapse;
      table-layout: fixed;
    }
    .lines th, .lines td {
      border: 1px solid #222;
      padding: 6px 4px;
      vertical-align: middle;
      word-break: break-word;
    }
    .lines th {
      background: #f5f5f5;
      font-weight: 700;
      text-align: center;
    }
    .text-right { text-align: right; }
    .text-center { text-align: center; }
    .amount { font-family: "Consolas", "Courier New", monospace; }
    .summary {
      margin-top: 8px;
      display: flex;
      justify-content: flex-end;
    }
    .summary-table { width: 280px; border-collapse: collapse; }
    .summary-table td {
      border: 1px solid #222;
      padding: 6px 8px;
    }
    .remark {
      margin-top: 10px;
      padding: 8px 10px;
      border: 1px solid #222;
      min-height: 48px;
    }
    .signatures {
      margin-top: 28px;
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 12px;
    }
    .sign-item { min-height: 36px; }
    .sign-label { margin-bottom: 18px; }
    .sign-line {
      border-bottom: 1px solid #222;
      min-height: 18px;
    }
    .footer {
      margin-top: 16px;
      display: flex;
      justify-content: space-between;
      color: #555;
      font-size: 11px;
      gap: 16px;
    }
    @media print {
      body { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    }
  </style>
</head>
<body>
  <div class="sheet">
    <div class="sheet-head">
      ${barcodeHtml}
      ${companyName ? `<div class="company">${escapePrintHtml(companyName)}</div>` : ''}
      <div class="title">${escapePrintHtml(title)}</div>
      ${docNumber && !hasBarcode ? `<div class="doc-no">单号：<strong>${escapePrintHtml(docNumber)}</strong></div>` : ''}
    </div>
    <div class="meta">${buildMeta(meta)}</div>
    <table class="lines">
      <thead>
        <tr>${buildHeader(columns)}</tr>
      </thead>
      <tbody>
        ${buildRows(columns, rows, emptyText)}
      </tbody>
    </table>
    ${buildSummary(summary)}
    <div class="remark"><strong>备注：</strong>${escapePrintHtml(remark || '无')}</div>
    ${buildSignatures(signatures)}
    <div class="footer">
      <div>${escapePrintHtml(footerLeft)}</div>
      <div>${escapePrintHtml(footerRight)}</div>
    </div>
  </div>
</body>
</html>`;
}

export function openPrintWindow(html: string) {
  const printWindow = window.open('', '_blank', 'width=960,height=720');
  if (!printWindow) {
    return false;
  }
  printWindow.document.open();
  printWindow.document.write(html);
  printWindow.document.close();
  printWindow.focus();

  let printed = false;
  const doPrint = () => {
    if (printed) return;
    printed = true;
    printWindow.print();
  };

  printWindow.onload = () => doPrint();
  // Some browsers fire load before onload is assigned
  setTimeout(doPrint, 250);
  return true;
}

/** 打印抬头：优先显式传入，否则取系统应用名（VITE_APP_TITLE） */
export function resolvePrintCompanyName(explicit?: string) {
  if (explicit) return explicit;
  return preferences.app?.name || '进销存单据';
}

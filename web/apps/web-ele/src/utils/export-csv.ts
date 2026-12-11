interface CsvColumn<T> {
  title: string;
  value: (row: T) => unknown;
}

function formatCsvValue(value: unknown) {
  if (value === null || value === undefined) {
    return '';
  }
  return String(value);
}

function escapeCsvCell(raw: string) {
  const escaped = raw.replaceAll('"', '""');
  if (/[",\n]/.test(escaped)) {
    return `"${escaped}"`;
  }
  return escaped;
}

function createCsvContent<T>(columns: CsvColumn<T>[], rows: T[]) {
  const headerLine = columns.map((column) => escapeCsvCell(column.title)).join(',');
  const bodyLines = rows.map((row) =>
    columns
      .map((column) => escapeCsvCell(formatCsvValue(column.value(row))))
      .join(','),
  );
  return [headerLine, ...bodyLines].join('\n');
}

export function exportRowsToCsv<T>(filename: string, columns: CsvColumn<T>[], rows: T[]) {
  const csv = createCsvContent(columns, rows);
  const blob = new Blob([`\uFEFF${csv}`], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename.endsWith('.csv') ? filename : `${filename}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

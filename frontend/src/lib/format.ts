export function formatNumber(
  value: number | null | undefined,
  options: Intl.NumberFormatOptions = {},
  locale?: string,
): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return 'Unavailable';
  }

  return new Intl.NumberFormat(locale, {
    maximumFractionDigits: 2,
    ...options,
  }).format(value);
}

export function formatChartValue(
  value: number | string | null | undefined,
  unit?: string,
  locale?: string,
): string {
  if (value === null || value === undefined) {
    return 'Unavailable';
  }

  const formatted =
    typeof value === 'number' ? formatNumber(value, {}, locale) : value;

  return unit ? `${formatted} ${unit}` : formatted;
}

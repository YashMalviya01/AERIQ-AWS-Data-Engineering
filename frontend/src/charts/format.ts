import { formatNumber } from '../lib/format';

export function formatAxisTick(
  value: number | string,
  unit?: string,
  locale?: string,
): string {
  const formatted =
    typeof value === 'number' ? formatNumber(value, {}, locale) : value;

  return unit ? `${formatted} ${unit}` : formatted;
}

export function formatTooltipValue(
  value: number | string | null | undefined,
  unit?: string,
  locale?: string,
): string {
  if (value === null || value === undefined) {
    return 'Unavailable';
  }

  return formatAxisTick(value, unit, locale);
}

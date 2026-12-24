import { displayCategory } from '../../charts/distributionFormat';
import type { TooltipContentProps } from 'recharts';
import { formatChartValue } from '../../lib/format';

type ChartTooltipProps = Partial<
  Pick<TooltipContentProps, 'active' | 'label' | 'payload'>
> & {
  unit?: string;
  formatter?: (value: number | string) => string;
};

function displayValue(value: unknown, unit?: string): string {
  if (typeof value === 'number' || typeof value === 'string') {
    return formatChartValue(value, unit);
  }

  if (Array.isArray(value)) {
    return value.map((part) => String(part)).join(' – ');
  }

  return 'Unavailable';
}

export function ChartTooltip({
  active,
  formatter,
  label,
  payload,
  unit,
}: ChartTooltipProps) {
  const entries = payload?.filter(
    (item) => item.value !== null && item.value !== undefined,
  );

  if (!active || !entries?.length) {
    return null;
  }

  const fullLabel = entries[0]?.payload?.fullLabel;
  const heading = typeof fullLabel === 'string' ? fullLabel : label;
  return (
    <div aria-live="polite" className="chart-tooltip" role="status">
      {heading !== null && heading !== undefined && (
        <p className="chart-tooltip__label">{typeof heading === 'string' ? displayCategory(heading) : heading}</p>
      )}
      <ul>
        {entries.map((entry, index) => {
          const entryUnit =
            typeof entry.unit === 'string' ? entry.unit : unit;
          const value =
            typeof entry.value === 'number' || typeof entry.value === 'string'
              ? formatter?.(entry.value) ?? displayValue(entry.value, entryUnit)
              : displayValue(entry.value, entryUnit);

          return (
            <li key={`${entry.name ?? 'series'}-${index}`}>
              <span
                aria-hidden="true"
                className="chart-tooltip__marker"
                style={{ backgroundColor: entry.color ?? 'var(--page-accent)' }}
              />
              <span>{displayCategory(String(entry.name ?? 'Value'))}</span>
              <strong>{value}</strong>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

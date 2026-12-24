import { formatNumber } from '../../lib/format';

export type MetricTone = 'positive' | 'negative' | 'neutral';

interface MetricComparisonProps {
  value: number | null | undefined;
  label: string;
  tone?: MetricTone;
  formatter?: (value: number) => string;
}

export function MetricComparison({
  formatter = (value) => formatNumber(value, { signDisplay: 'exceptZero' }),
  label,
  tone = 'neutral',
  value,
}: MetricComparisonProps) {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return null;
  }

  return (
    <span className={`metric-comparison metric-comparison--${tone}`}>
      <span className="metric-comparison__value">{formatter(value)}</span>
      <span>{label}</span>
    </span>
  );
}

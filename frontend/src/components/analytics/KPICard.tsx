import { Gauge, type LucideIcon } from 'lucide-react';
import type { CSSProperties } from 'react';
import { formatNumber } from '../../lib/format';
import { AnimatedNumber } from './AnimatedNumber';
import { MetricComparison, type MetricTone } from './MetricComparison';
import { Sparkline } from './Sparkline';
import { Card } from '../ui/Card';
import { LoadingState } from '../ui/LoadingState';

interface KPITrend {
  value: number;
  label: string;
  tone?: MetricTone;
}

interface KPICardProps {
  title: string;
  value: number | null | undefined;
  unit?: string;
  comparisonLabel?: string;
  trend?: KPITrend;
  sparkline?: readonly number[];
  icon?: LucideIcon;
  loading?: boolean;
  formatter?: (value: number) => string;
}

export function KPICard({
  comparisonLabel,
  formatter,
  icon: Icon,
  loading = false,
  sparkline,
  title,
  trend,
  unit,
  value,
}: KPICardProps) {
  const availableValue =
    typeof value === 'number' && Number.isFinite(value) ? value : null;

  const MetricIcon = Icon ?? Gauge;
  const valueLabel = availableValue === null ? '' : formatter?.(availableValue) ?? formatNumber(availableValue);
  return (
    <Card className="kpi-card" style={{ '--metric-digits': Math.max(7, valueLabel.length) } as CSSProperties}>
      <div className="kpi-card__topline">
        <MetricIcon aria-hidden="true" className="kpi-card__icon" size={22} style={{ color: 'var(--page-accent)' }} />
        <h3 className="kpi-card__title">{title}</h3>
      </div>
      {loading ? (
        <LoadingState label={`Loading ${title}`} lines={1} />
      ) : (
        <>
          <div className="kpi-card__value-row">
            <AnimatedNumber
              formatter={formatter}
              label={
                availableValue === null
                  ? `${title}: unavailable`
                  : `${title}: ${formatter?.(availableValue) ?? formatNumber(availableValue)}`
              }
              value={availableValue}
            />
          </div>
          {availableValue !== null && unit && <span className="kpi-card__unit">{unit}</span>}
          {availableValue === null && <span className="kpi-card__unit">Unavailable</span>}
          {(trend || comparisonLabel) && (
            <div className="kpi-card__comparison">
              {trend && (
                <MetricComparison
                  label={trend.label}
                  tone={trend.tone}
                  value={trend.value}
                />
              )}
              {comparisonLabel && (
                <span className="kpi-card__comparison-label">{comparisonLabel}</span>
              )}
            </div>
          )}
          {sparkline && sparkline.length > 1 && (
            <Sparkline label={`${title} historical values`} values={sparkline} />
          )}
        </>
      )}
    </Card>
  );
}

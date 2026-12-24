import { useReducedMotion } from 'motion/react';
import { Cell, Pie, PieChart, Tooltip } from 'recharts';
import { aircraftStatusData } from '../../charts/aircraftStatus';
import { getChartAnimation } from '../../charts/animations';
import { chartTooltipProps } from '../../charts/theme';
import { formatNumber } from '../../lib/format';
import type { OverviewMetrics } from '../../types/api';
import { AnimatedNumber } from '../analytics/AnimatedNumber';
import { DataUnavailable } from '../ui/DataUnavailable';
import { ChartTooltip } from './ChartTooltip';
import { ResponsiveChart } from './ResponsiveChart';

export function AircraftStatusDonut({ metrics }: { metrics: OverviewMetrics | undefined }) {
  const reducedMotion = Boolean(useReducedMotion());
  const status = aircraftStatusData(metrics);
  if (!status) return <DataUnavailable title="Aircraft status unavailable" description="Observed aircraft counts are unavailable in this snapshot. No proportions are estimated." />;
  const rows = status.rows.filter(row => row.count > 0).map(row => ({
    ...row, fullLabel: `${row.name} · ${formatNumber(row.percentage, { maximumFractionDigits: 1 })}% of observed aircraft`,
  }));
  return <div className="aircraft-status-donut">
    <div className="aircraft-status-donut__plot">
      <ResponsiveChart height={236} label="Aircraft status donut chart">
        <PieChart accessibilityLayer>
          <Tooltip {...chartTooltipProps} content={<ChartTooltip unit="aircraft" />} />
          <Pie {...getChartAnimation('donut', reducedMotion)} data={rows} dataKey="count" nameKey="name"
            innerRadius="60%" outerRadius="86%" startAngle={90} endAngle={-270} stroke="#FFFFFF" strokeWidth={2}>
            {rows.map(row => <Cell key={row.name} fill={row.color} />)}
          </Pie>
        </PieChart>
      </ResponsiveChart>
      {status.total === 0 && <div aria-hidden="true" className="aircraft-status-donut__empty-ring" />}
      <div className="aircraft-status-donut__center">
        <AnimatedNumber value={status.total} label={`Total observed aircraft: ${formatNumber(status.total)}`} />
        <span>Observed aircraft</span>
      </div>
    </div>
    <ul className="aircraft-status-donut__legend" aria-label="Aircraft status counts and percentages">
      {status.rows.map(row => <li key={row.name}>
        <span className="aircraft-status-donut__legend-label"><i aria-hidden="true" style={{ backgroundColor: row.color }} />{row.name}</span>
        <span className="aircraft-status-donut__legend-value">{formatNumber(row.count)} ({row.percentage === null ? '—' : `${formatNumber(row.percentage, { maximumFractionDigits: 1 })}%`})</span>
      </li>)}
    </ul>
    {status.total === 0 && <p className="aircraft-status-donut__empty-note">No aircraft observed in this published sample; percentages are undefined.</p>}
  </div>;
}

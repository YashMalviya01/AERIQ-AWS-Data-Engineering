import { displayCategory } from '../../charts/distributionFormat';
import { useId, useState } from 'react';
import { useReducedMotion } from 'motion/react';
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from 'recharts';
import { categoryAxisWidth, categoryChartHeight, categoryTickLabel } from '../../charts/categoryFormat';
import { chartAxisProps, chartGridProps, chartTooltipProps } from '../../charts/theme';
import { getChartAnimation } from '../../charts/animations';
import { formatAxisTick } from '../../charts/format';
import { formatNumber } from '../../lib/format';
import { useElementSize } from '../../hooks/useElementSize';
import { Button } from '../ui/Button';
import { FloatingChartTooltip } from './FloatingChartTooltip';
import { ResponsiveChart } from './ResponsiveChart';

export interface CategoryBarRow {
  label: string;
  fullLabel: string;
  [key: string]: string | number | null;
}
interface Series { key: string; name: string; color?: string; }
interface Props { rows: CategoryBarRow[]; series: Series[]; label: string; unit: string; stacked?: boolean; }

function CategoryTick({ x = 0, y = 0, payload, width }: { x?: number; y?: number; payload?: { value: string }; width: number }) {
  const value = displayCategory(payload?.value ?? '');
  return <text x={x - 8} y={y} dy="0.35em" textAnchor="end" fill="#566064" fontSize={11}
    >
    <title>{value}</title>{categoryTickLabel(value, width)}
  </text>;
}

/** Every category has its own row. Large datasets have an explicit ranking/all control. */
export function CategoryBarChart({ rows, series, label, unit, stacked = false }: Props) {
  const { ref, width } = useElementSize<HTMLDivElement>();
  const [showAll, setShowAll] = useState(false);
  const [showValues, setShowValues] = useState(false);
  const plotId = useId();
  const reduced = Boolean(useReducedMotion());
  const ranking = rows.length > 20;
  const shown = ranking && !showAll ? rows.slice(0, 20) : rows;
  const axisWidth = categoryAxisWidth(width);
  return <div ref={ref} className="category-chart">
    {ranking && <div className="category-chart__controls">
      <span>{showAll ? `All ${rows.length} categories` : `Ranking view · first 20 of ${rows.length} categories`}</span>
      <Button aria-controls={plotId} aria-expanded={showAll} onClick={() => setShowAll(!showAll)} size="small" variant="outline">
        {showAll ? 'Show ranking' : `Explore all ${rows.length} categories`}
      </Button>
    </div>}
    <div id={plotId} className="category-chart__viewport" aria-label={showAll ? `${label}: all categories, scroll to explore` : label} tabIndex={showAll ? 0 : undefined}>
      <ResponsiveChart height={categoryChartHeight(shown.length)} label={label}>
        <BarChart accessibilityLayer data={shown} layout="vertical" barSize={18} barCategoryGap={12} margin={{ top: 8, left: 0, right: 16, bottom: 8 }}>
          <CartesianGrid {...chartGridProps} horizontal={false} vertical />
          <XAxis {...chartAxisProps} type="number" tickMargin={8} tickFormatter={(value: number) => formatAxisTick(value)} minTickGap={24} />
          <YAxis {...chartAxisProps} dataKey="label" type="category" width={axisWidth} interval={0}
            tick={<CategoryTick width={axisWidth} />} />
          <Tooltip {...chartTooltipProps} content={(props) => <FloatingChartTooltip {...props} unit={unit} container={ref.current} />} allowEscapeViewBox={{ x: false, y: false }} />
          {series.map((item) => <Bar key={item.key} dataKey={item.key} name={item.name}
            stackId={stacked ? 'categories' : undefined} fill={item.color ?? 'var(--page-accent)'}
            radius={stacked ? undefined : [0, 3, 3, 0]} {...getChartAnimation('bar', reduced)} />)}
        </BarChart>
      </ResponsiveChart>
    </div>
    <Button aria-expanded={showValues} onClick={() => setShowValues(!showValues)} size="small" variant="ghost">{showValues ? 'Hide accessible values' : 'Explore accessible values'}</Button>
    {showValues && <div className="table-scroll" role="region" aria-label={`${label}: full names and values`} tabIndex={0}>
      <table className="category-chart__table"><caption>{label} · {unit} · all {rows.length} categories</caption>
        <thead><tr><th scope="col">Category</th>{series.map((item) => <th key={item.key} scope="col">{item.name} ({unit})</th>)}</tr></thead>
        <tbody>{rows.map((row, index) => <tr key={`${row.label}-${index}`}><th scope="row">{displayCategory(row.fullLabel)}</th>{series.map((item) => <td key={item.key}>{typeof row[item.key] === 'number' ? formatNumber(row[item.key] as number) : 'Unavailable'}</td>)}</tr>)}</tbody>
      </table>
    </div>}
  </div>;
}

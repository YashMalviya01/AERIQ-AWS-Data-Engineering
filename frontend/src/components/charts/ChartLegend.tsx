export interface ChartLegendItem {
  label: string;
  color?: string;
  dashed?: boolean;
}

interface ChartLegendProps {
  items: readonly ChartLegendItem[];
  label?: string;
}

export function ChartLegend({
  items,
  label = 'Chart legend',
}: ChartLegendProps) {
  return (
    <ul aria-label={label} className="chart-legend">
      {items.map((item) => (
        <li key={item.label}>
          <span
            aria-hidden="true"
            className={`chart-legend__marker${item.dashed ? ' chart-legend__marker--dashed' : ''}`}
            style={{
              backgroundColor: item.dashed
                ? 'transparent'
                : item.color ?? 'var(--page-accent)',
              borderColor: item.color ?? 'var(--page-accent)',
            }}
          />
          <span>{item.label}</span>
        </li>
      ))}
    </ul>
  );
}

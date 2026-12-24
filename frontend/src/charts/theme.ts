export const chartAxisProps = {
  axisLine: { stroke: 'var(--color-border-strong)' },
  tick: { fill: '#566064', fontSize: 12 },
  tickLine: false,
};

export const chartGridProps = {
  stroke: 'var(--color-border)',
  strokeDasharray: '3 4',
  vertical: false,
};

export const chartTooltipProps = {
  allowEscapeViewBox: { x: false, y: false },
  wrapperStyle: { zIndex: 30, maxWidth: 'min(260px, 85vw)', whiteSpace: 'normal' as const },
  contentStyle: {
    border: '1px solid var(--color-border)',
    borderRadius: 'var(--radius-md)',
    boxShadow: 'var(--shadow-md)',
  },
  cursor: { stroke: 'var(--color-border-strong)' },
};

export const chartAccentOutlineProps = {
  stroke: 'var(--color-runway-charcoal)',
  strokeWidth: 4,
};

export const chartPageAccentProps = {
  stroke: 'var(--page-accent)',
  strokeWidth: 2,
};

export const chartSeriesColors = [
  'var(--page-accent)',
  'var(--color-accent-pipeline-monitoring)',
  'var(--color-semantic-success)',
  'var(--color-semantic-warning)',
  'var(--color-semantic-error)',
] as const;

export function getSeriesColor(index: number): string {
  if (!Number.isInteger(index) || index < 0) {
    return 'var(--page-accent)';
  }

  return chartSeriesColors[index % chartSeriesColors.length] ?? 'var(--page-accent)';
}

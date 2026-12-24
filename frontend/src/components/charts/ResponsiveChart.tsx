import type { ReactNode } from 'react';
import { ResponsiveContainer } from 'recharts';

interface ResponsiveChartProps {
  children: ReactNode;
  height?: number;
  debounceMs?: number;
  label: string;
}

export function ResponsiveChart({
  children,
  debounceMs = 80,
  height = 288,
  label,
}: ResponsiveChartProps) {
  return (
    <div
      aria-label={label}
      className="responsive-chart"
      role="group"
      style={{ height }}
    >
      <ResponsiveContainer debounce={debounceMs} height="100%" width="100%">
        {children}
      </ResponsiveContainer>
    </div>
  );
}

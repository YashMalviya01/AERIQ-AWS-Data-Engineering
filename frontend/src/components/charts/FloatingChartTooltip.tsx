import { useEffect, useReducer } from 'react';
import { createPortal } from 'react-dom';
import type { TooltipContentProps } from 'recharts';
import { ChartTooltip } from './ChartTooltip';

type Props = Partial<Pick<TooltipContentProps, 'active' | 'label' | 'payload' | 'coordinate'>> & {
  unit: string;
  container: HTMLElement | null;
};
/** A fixed portal keeps tooltips out of chart scroll/overflow clipping contexts. */
export function FloatingChartTooltip({ active, coordinate, container, ...content }: Props) {
  const [, reposition] = useReducer((value: number) => value + 1, 0);
  useEffect(() => {
    if (!active) return;
    window.addEventListener('scroll', reposition, true);
    window.addEventListener('resize', reposition);
    return () => {
      window.removeEventListener('scroll', reposition, true);
      window.removeEventListener('resize', reposition);
    };
  }, [active]);
  if (!active || !container) return null;
  const rect = container.querySelector('.recharts-wrapper')?.getBoundingClientRect() ?? container.getBoundingClientRect();
  const left = Math.max(8, Math.min(window.innerWidth - 276, rect.left + (coordinate?.x ?? 0) + 12));
  const top = Math.max(8, Math.min(window.innerHeight - 180, rect.top + (coordinate?.y ?? 0) + 12));
  return createPortal(<div className="chart-tooltip-portal" style={{ left, top }}>
    <ChartTooltip active={active} {...content} />
  </div>, document.body);
}

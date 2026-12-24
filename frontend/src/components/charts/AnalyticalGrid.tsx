import { Children, useLayoutEffect, useRef, type ReactNode } from 'react';

const ROW_UNIT = 4;
const CARD_GAP = 16;
export function analyticalRowSpan(height: number) {
  return Math.max(1, Math.ceil((height + CARD_GAP) / ROW_UNIT));
}

/** Pack content-height cards without dense reordering or changing DOM/tab order. */
export function AnalyticalGrid({ children, columns = 2 }: { children: ReactNode; columns?: 2 | 3 }) {
  const items = Children.toArray(children);
  const measurements = useRef<Array<HTMLDivElement | null>>([]);
  useLayoutEffect(() => {
    const update = (element: HTMLDivElement) => {
      const item = element.parentElement;
      if (item) item.style.gridRowEnd = `span ${analyticalRowSpan(element.getBoundingClientRect().height)}`;
    };
    const elements = measurements.current.filter((element): element is HTMLDivElement => element !== null);
    elements.forEach(update);
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(entries => {
      entries.forEach(entry => update(entry.target as HTMLDivElement));
    });
    elements.forEach(element => observer?.observe(element));
    const resize = () => elements.forEach(update);
    window.addEventListener('resize', resize);
    return () => { observer?.disconnect(); window.removeEventListener('resize', resize); };
  }, [items.length]);
  return <div className={`dashboard-grid dashboard-grid--${columns === 3 ? 'three' : 'two'} analytical-grid`}>
    {items.map((child, index) => <div className="analytical-grid__item" key={index}>
      <div className="analytical-grid__measure" ref={element => { measurements.current[index] = element; }}>{child}</div>
    </div>)}
  </div>;
}

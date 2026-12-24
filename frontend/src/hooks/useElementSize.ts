import { useLayoutEffect, useRef, useState } from 'react';

/** Measure the content box, never the window or a CSS-scaled WebGL canvas. */
export function useElementSize<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  useLayoutEffect(() => {
    const element = ref.current;
    if (!element) return;
    const update = () => {
      const { width, height } = element.getBoundingClientRect();
      setSize((previous) => previous.width === Math.round(width) && previous.height === Math.round(height)
        ? previous : { width: Math.round(width), height: Math.round(height) });
    };
    update();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return { ref, ...size };
}

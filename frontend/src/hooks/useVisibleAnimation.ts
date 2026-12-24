import { useEffect, useRef, useState } from 'react';

/** Offscreen or hidden-tab visualizations stop their animation work. */
export function useVisibleAnimation<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [intersecting, setIntersecting] = useState(true);
  const [documentVisible, setDocumentVisible] = useState(!document.hidden);
  useEffect(() => {
    const element = ref.current;
    const visibility = () => setDocumentVisible(!document.hidden);
    document.addEventListener('visibilitychange', visibility);
    const observer = typeof IntersectionObserver === 'undefined' ? null : new IntersectionObserver(
      ([entry]) => setIntersecting(entry.isIntersecting), { threshold: 0.01 },
    );
    if (element) observer?.observe(element);
    return () => {
      observer?.disconnect();
      document.removeEventListener('visibilitychange', visibility);
    };
  }, []);
  return { ref, active: intersecting && documentVisible };
}

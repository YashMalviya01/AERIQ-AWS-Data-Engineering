import { motion, useReducedMotion } from 'motion/react';
import { motionDurations } from '../motion/AnimationPrimitives';

interface SparklineProps {
  values: readonly number[];
  label: string;
  className?: string;
}

function createPath(values: readonly number[]): string | null {
  if (values.length < 2 || values.some((value) => !Number.isFinite(value))) {
    return null;
  }

  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const width = 120;
  const height = 32;

  return values
    .map((value, index) => {
      const x = (index / (values.length - 1)) * width;
      const y = height - ((value - min) / range) * (height - 4) - 2;

      return `${index === 0 ? 'M' : 'L'} ${x.toFixed(2)} ${y.toFixed(2)}`;
    })
    .join(' ');
}

export function Sparkline({ className = '', label, values }: SparklineProps) {
  const reducedMotion = useReducedMotion();
  const path = createPath(values);

  if (!path) {
    return null;
  }

  return (
    <svg
      aria-label={label}
      className={`sparkline ${className}`.trim()}
      role="img"
      viewBox="0 0 120 36"
    >
      <motion.path
        animate={{ pathLength: 1 }}
        d={path}
        fill="none"
        initial={{ pathLength: reducedMotion ? 1 : 0 }}
        stroke="var(--color-runway-charcoal)"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="4"
        transition={{
          duration: reducedMotion ? 0 : motionDurations.sparklineReveal,
          ease: 'easeOut',
        }}
      />
      <motion.path
        animate={{ pathLength: 1 }}
        d={path}
        fill="none"
        initial={{ pathLength: reducedMotion ? 1 : 0 }}
        stroke="var(--page-accent)"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2"
        transition={{
          duration: reducedMotion ? 0 : motionDurations.sparklineReveal,
          ease: 'easeOut',
        }}
      />
    </svg>
  );
}

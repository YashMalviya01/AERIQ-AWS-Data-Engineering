import { animate, motion, useMotionValue, useReducedMotion, useTransform } from 'motion/react';
import { useEffect } from 'react';
import { motionDurations } from '../motion/AnimationPrimitives';
import { formatNumber } from '../../lib/format';

const defaultFormatter = (value: number) => formatNumber(value);

interface AnimatedNumberProps {
  value: number | null | undefined;
  formatter?: (value: number) => string;
  className?: string;
  label?: string;
}

export function AnimatedNumber({
  className = '',
  formatter = defaultFormatter,
  label,
  value,
}: AnimatedNumberProps) {
  const reducedMotion = useReducedMotion();
  const count = useMotionValue(0);
  const formattedCount = useTransform(count, formatter);
  const available =
    value !== null && value !== undefined && Number.isFinite(value);

  useEffect(() => {
    if (value === null || value === undefined || !Number.isFinite(value)) {
      return;
    }

    if (reducedMotion) {
      count.set(value);
      return;
    }

    const animation = animate(count, value, {
      duration: motionDurations.countUp,
      ease: 'easeOut',
    });

    return () => animation.stop();
  }, [count, reducedMotion, value]);

  if (!available) {
    return (
      <span aria-label={label ?? 'Unavailable'} className={`metric-value ${className}`.trim()}>
        —
      </span>
    );
  }

  return (
    <motion.span
      aria-label={label ?? formatter(value)}
      className={`metric-value ${className}`.trim()}
    >
      {formattedCount}
    </motion.span>
  );
}

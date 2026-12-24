import { motion, useReducedMotion } from 'motion/react';
import { formatNumber } from '../../lib/format';
import { motionDurations } from '../motion/AnimationPrimitives';

interface GaugeProps {
  value: number | null | undefined;
  label: string;
  min?: number;
  max?: number;
  unit?: string;
}

export function Gauge({
  label,
  max = 100,
  min = 0,
  unit,
  value,
}: GaugeProps) {
  const reducedMotion = useReducedMotion();
  const available =
    value !== null &&
    value !== undefined &&
    Number.isFinite(value) &&
    Number.isFinite(min) &&
    Number.isFinite(max) &&
    max > min;
  const boundedValue =
    available && value !== null && value !== undefined
      ? Math.min(max, Math.max(min, value))
      : null;
  const progress =
    boundedValue === null ? 0 : ((boundedValue - min) / (max - min)) * 100;
  const circumference = 2 * Math.PI * 43;
  const strokeOffset = circumference * (1 - progress / 100);
  const valueLabel = boundedValue === null ? 'unavailable' : formatNumber(boundedValue);

  return (
    <figure
      aria-label={`${label}: ${valueLabel}${boundedValue !== null && unit ? ` ${unit}` : ''}`}
      className="gauge"
      role="img"
    >
      <svg aria-hidden="true" viewBox="0 0 100 100">
        <circle className="gauge__track" cx="50" cy="50" r="43" />
        <motion.circle
          animate={{ strokeDashoffset: strokeOffset }}
          className="gauge__value"
          cx="50"
          cy="50"
          initial={{ strokeDashoffset: reducedMotion ? strokeOffset : circumference }}
          r="43"
          strokeDasharray={circumference}
          transform="rotate(-90 50 50)"
          transition={{
            duration: reducedMotion ? 0 : motionDurations.gauge,
            ease: 'easeOut',
          }}
        />
      </svg>
      <figcaption className="gauge__caption">
        <strong>{boundedValue === null ? '—' : `${formatNumber(boundedValue)}${unit ?? ''}`}</strong>
        <span className="gauge__label">{label}</span>
      </figcaption>
    </figure>
  );
}

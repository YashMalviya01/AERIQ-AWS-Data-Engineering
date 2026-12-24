import type { ReactNode } from 'react';
import type { BadgeTone } from './Badge';

interface StatusIndicatorProps {
  label: ReactNode;
  status: BadgeTone | 'info';
}

export function StatusIndicator({ label, status }: StatusIndicatorProps) {
  return (
    <span
      aria-label={`${status}: ${typeof label === 'string' ? label : 'status'}`}
      className={`status-indicator status-indicator--${status}`}
      role="status"
    >
      <span aria-hidden="true" className="status-indicator__dot" />
      <span>{label}</span>
    </span>
  );
}

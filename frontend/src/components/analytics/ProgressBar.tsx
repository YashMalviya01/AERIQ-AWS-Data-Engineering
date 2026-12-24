import { DataUnavailable } from '../ui/DataUnavailable';

interface ProgressBarProps {
  value: number;
  max?: number;
  min?: number;
  label: string;
  valueText?: string;
  tone?: 'accent' | 'success' | 'warning' | 'error';
}

export function ProgressBar({
  label,
  max = 100,
  min = 0,
  tone = 'accent',
  value,
  valueText,
}: ProgressBarProps) {
  if (
    !Number.isFinite(value) ||
    !Number.isFinite(max) ||
    !Number.isFinite(min) ||
    max <= min
  ) {
    return (
      <DataUnavailable
        description="A valid progress value and range are required."
        title={`${label} unavailable`}
      />
    );
  }

  const boundedValue = Math.min(max, Math.max(min, value));
  const percentage = ((boundedValue - min) / (max - min)) * 100;

  return (
    <div className="progress">
      <div className="progress__label">
        <span>{label}</span>
        <span>{valueText ?? `${Math.round(percentage)}%`}</span>
      </div>
      <div
        aria-label={label}
        aria-valuemax={max}
        aria-valuemin={min}
        aria-valuenow={boundedValue}
        aria-valuetext={valueText}
        className={`progress__track progress__track--${tone}`}
        role="progressbar"
      >
        <span
          className="progress__fill"
          style={{ transform: `scaleX(${percentage / 100})` }}
        />
      </div>
    </div>
  );
}


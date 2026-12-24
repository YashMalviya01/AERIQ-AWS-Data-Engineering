import { Skeleton } from './Skeleton';

interface LoadingStateProps {
  label?: string;
  lines?: number;
}

export function LoadingState({
  label = 'Loading data',
  lines = 3,
}: LoadingStateProps) {
  return (
    <div
      aria-busy="true"
      aria-label={label}
      className="loading-state"
      role="status"
    >
      {Array.from({ length: Math.max(1, lines) }, (_, index) => (
        <Skeleton
          className={index === 0 ? 'loading-state__lead' : ''}
          key={index}
          variant="text"
        />
      ))}
    </div>
  );
}

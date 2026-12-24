import { useId, type ReactNode } from 'react';
import { EmptyState } from '../ui/EmptyState';
import { ErrorState } from '../ui/ErrorState';
import { LoadingState } from '../ui/LoadingState';
import { Card } from '../ui/Card';

type ChartState = 'ready' | 'loading' | 'empty' | 'error';

interface ChartCardProps {
  title: string;
  description?: string;
  state?: ChartState;
  children: ReactNode;
  onRetry?: () => void;
}

export function ChartCard({
  children,
  description,
  onRetry,
  state = 'ready',
  title,
}: ChartCardProps) {
  const titleId = useId();

  return (
    <Card aria-labelledby={titleId} className="chart-card">
      <header className="chart-card__header">
        <div>
          <h2 id={titleId}>{title}</h2>
          {description && <p>{description}</p>}
        </div>
      </header>
      <div className="chart-card__body">
        {state === 'loading' && <LoadingState label={`Loading ${title}`} />}
        {state === 'empty' && (
          <EmptyState
            description="There is no data to display for this selection."
            title="No chart data"
          />
        )}
        {state === 'error' && (
          <ErrorState
            description="The chart data could not be loaded."
            onRetry={onRetry}
            title="Chart unavailable"
          />
        )}
        {state === 'ready' && (
          <div className="chart-card__plot">{children}</div>
        )}
      </div>
    </Card>
  );
}

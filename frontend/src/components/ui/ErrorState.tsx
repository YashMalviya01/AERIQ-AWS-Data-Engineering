import type { ReactNode } from 'react';
import { useId } from 'react';
import { Button } from './Button';

interface ErrorStateProps {
  title: string;
  description: string;
  onRetry?: () => void;
  action?: ReactNode;
}

export function ErrorState({
  action,
  description,
  onRetry,
  title,
}: ErrorStateProps) {
  const titleId = useId();

  return (
    <section aria-labelledby={titleId} className="state-panel state-panel--error" role="alert">
      <h2 id={titleId}>{title}</h2>
      <p>{description}</p>
      {onRetry && (
        <div className="state-panel__action">
          <Button onClick={onRetry} variant="outline">
            Try again
          </Button>
        </div>
      )}
      {action && <div className="state-panel__action">{action}</div>}
    </section>
  );
}

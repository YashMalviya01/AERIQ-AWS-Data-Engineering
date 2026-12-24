import type { ReactNode } from 'react';
import type { LucideIcon } from 'lucide-react';
import { useId } from 'react';

interface EmptyStateProps {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: LucideIcon;
}

export function EmptyState({
  action,
  description,
  icon: Icon,
  title,
}: EmptyStateProps) {
  const titleId = useId();

  return (
    <section aria-labelledby={titleId} className="state-panel">
      {Icon && <Icon aria-hidden="true" className="state-panel__icon" size={24} />}
      <h2 id={titleId}>{title}</h2>
      <p>{description}</p>
      {action && <div className="state-panel__action">{action}</div>}
    </section>
  );
}

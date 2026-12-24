import type { ReactNode } from 'react';
import type { LucideIcon } from 'lucide-react';

interface PageHeaderProps {
  title: string;
  description?: string;
  eyebrow?: string;
  icon?: LucideIcon;
  actions?: ReactNode;
}

export function PageHeader({
  actions,
  description,
  eyebrow,
  icon: Icon,
  title,
}: PageHeaderProps) {
  return (
    <header className="page-heading">
      <div className="page-heading__copy">
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1>
          {Icon && (
            <Icon
              aria-hidden="true"
              className="page-heading__icon"
              color="var(--page-accent)"
              size={26}
              strokeWidth={1.8}
            />
          )}
          {title}
        </h1>
        {description && <p className="page-heading__description">{description}</p>}
      </div>
      {actions && <div className="page-heading__actions">{actions}</div>}
    </header>
  );
}

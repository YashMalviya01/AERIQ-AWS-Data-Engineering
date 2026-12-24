import type { ReactNode } from 'react';

interface SectionHeaderProps {
  title: string;
  id?: string;
  description?: string;
  actions?: ReactNode;
  level?: 2 | 3;
}

export function SectionHeader({
  actions,
  description,
  id,
  level = 2,
  title,
}: SectionHeaderProps) {
  const Heading = level === 2 ? 'h2' : 'h3';

  return (
    <header className="section-header">
      <div>
        <Heading id={id}>{title}</Heading>
        {description && <p>{description}</p>}
      </div>
      {actions && <div className="section-header__actions">{actions}</div>}
    </header>
  );
}

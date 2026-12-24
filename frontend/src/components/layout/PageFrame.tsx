import type { ReactNode } from 'react';
import type { PageRoute } from '../../config/routes';
import { PageHeader } from '../ui/PageHeader';

interface PageFrameProps {
  page: PageRoute;
  children: ReactNode;
}

export function PageFrame({ page, children }: PageFrameProps) {
  const PageIcon = page.icon;

  return (
    <main className="page-frame" data-page-accent={page.accent}>
      <PageHeader
        eyebrow="AERIQ / AVIATION INTELLIGENCE"
        icon={PageIcon}
        description={page.description}
        title={page.name}
      />
      {children}
    </main>
  );
}

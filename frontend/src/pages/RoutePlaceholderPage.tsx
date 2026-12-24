import type { PageRoute } from '../config/routes';
import { PageFrame } from '../components/layout/PageFrame';

interface RoutePlaceholderPageProps {
  page: PageRoute;
}

export function RoutePlaceholderPage({ page }: RoutePlaceholderPageProps) {
  return (
    <PageFrame page={page}>
      <p className="page-placeholder">
        This analytical view is a placeholder for a future implementation batch.
      </p>
    </PageFrame>
  );
}

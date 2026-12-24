import { lazy, Suspense } from 'react';
import { Skeleton } from '../components/ui/Skeleton';
import { Route, Routes } from 'react-router-dom';
import { PAGE_ROUTES } from '../config/routes';
import { ApplicationShell } from '../components/layout/ApplicationShell';
const ComponentShowcase = import.meta.env.DEV
  ? lazy(() => import('../pages/ComponentShowcase').then(module => ({ default: module.ComponentShowcase })))
  : () => null;
const AnalyticalDashboardPage = lazy(() => import('../pages/AnalyticalDashboardPage').then(module => ({ default: module.AnalyticalDashboardPage })));
const AircraftExplorerPage = lazy(() => import('../pages/AircraftExplorerPage').then(module => ({ default: module.AircraftExplorerPage })));
const FlightRadarPage = lazy(() => import('../pages/FlightRadarPage').then(module => ({ default: module.FlightRadarPage })));
const PipelineMonitoringPage = lazy(() => import('../pages/PipelineMonitoringPage').then(module => ({ default: module.PipelineMonitoringPage })));
const FlightManualPage = lazy(() => import('../pages/FlightManualPage').then(module => ({ default: module.FlightManualPage })));
import { RoutePlaceholderPage } from '../pages/RoutePlaceholderPage';

const ANALYTICAL_PATHS = new Set(['/', '/traffic', '/regions', '/operations']);

export function App() {
  return (
    <ApplicationShell>
      <Suspense fallback={<main className="page-frame" aria-busy="true" aria-label="Loading dashboard page"><p role="status">Loading page…</p><Skeleton height="15rem" variant="rectangular" /></main>}>
      <Routes>
        {PAGE_ROUTES.map((page) => (
          <Route
            key={page.path}
            path={page.path}
            element={
              page.path === '/radar'
                ? <FlightRadarPage />
                : page.path === '/aircraft'
                  ? <AircraftExplorerPage />
                  : page.path === '/pipeline'
                    ? <PipelineMonitoringPage />
                    : page.path === '/manual'
                      ? <FlightManualPage />
                  : ANALYTICAL_PATHS.has(page.path)
                    ? <AnalyticalDashboardPage page={page} />
                    : <RoutePlaceholderPage page={page} />
            }
          />
        ))}
        {import.meta.env.DEV && (
          <Route path="/__dev/components" element={<ComponentShowcase />} />
        )}
        <Route
          path="*"
          element={
            <main className="page-frame">
              <p className="eyebrow">AERIQ / AVIATION INTELLIGENCE</p>
              <h1>Page not found</h1>
            </main>
          }
        />
      </Routes>
      </Suspense>
    </ApplicationShell>
  );
}

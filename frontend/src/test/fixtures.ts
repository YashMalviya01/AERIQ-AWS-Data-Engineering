import type { DashboardSnapshot } from '../types/api';
import fixture from '../../../tests/fixtures/dashboard_snapshot.json';

// Shared with Python contract tests. All records and permission evidence are test-only.
export const dashboardSnapshot = fixture as DashboardSnapshot;

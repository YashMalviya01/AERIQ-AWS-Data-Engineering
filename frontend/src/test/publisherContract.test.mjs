import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { cwd } from 'node:process';
import { describe, expect, it } from 'vitest';
import { parseDashboardSnapshot } from '../api/snapshot';

// Test tooling only: deliberately outside the application's TypeScript Node types.
describe('publisher/frontend compatibility', () => {
  it('accepts a real publisher-built and Python-validated unavailable projection', () => {
    const root = resolve(cwd(), '..');
    const python = resolve(root, '.venv/bin/python');
    const payload = execFileSync(python, ['-c',
      "import json,runpy; m=runpy.run_path('tests/unit/test_publication_safeguards.py'); print(json.dumps(m['build_snapshot_without_permissions']()))",
    ], { cwd: root, encoding: 'utf8' });
    const snapshot = parseDashboardSnapshot(JSON.parse(payload));
    expect(snapshot.data.overview.metrics.aircraft_observed).toBeNull();
    expect(snapshot.data.overview.coverage.route_total).toBeNull();
    expect(snapshot.data.aircraft.directory).toEqual([]);
  });
});

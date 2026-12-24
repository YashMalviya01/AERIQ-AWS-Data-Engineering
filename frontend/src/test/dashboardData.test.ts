import { describe, expect, it } from 'vitest';
import { ApiClientError } from '../api/client';
import { parseDashboardSnapshot } from '../api/snapshot';
import { formatSnapshotTimestamp, getSnapshotFreshness } from '../lib/snapshotFormat';
import { dashboardSnapshot } from './fixtures';

describe('dashboard snapshot boundary', () => {
  it('accepts the publisher contract and preserves nullable telemetry', () => {
    const parsed = parseDashboardSnapshot(dashboardSnapshot);

    expect(parsed.gold_processing_run_id).toBe('a'.repeat(32));
    expect(parsed.measurement_scope).toBe('sampled_regional_traffic');
    expect(parsed.data.radar.positions[0].ground_speed_knots).toBeNull();
    expect(parsed.data.radar.positions[0].on_ground).toBeNull();
  });

  it('rejects a snapshot missing required publisher structure', () => {
    const invalid = structuredClone(dashboardSnapshot);
    delete (invalid.data as Partial<typeof invalid.data>).regions;

    expect(() => parseDashboardSnapshot(invalid)).toThrow(
      expect.objectContaining({
        kind: 'invalid_snapshot',
        code: 'INVALID_DASHBOARD_SNAPSHOT',
      }) satisfies Partial<ApiClientError>,
    );
  });

  it('rejects malformed aircraft telemetry without coercing null to zero', () => {
    const invalid = structuredClone(dashboardSnapshot);
    (invalid.data.radar.positions[0] as { ground_speed_knots: unknown }).ground_speed_knots =
      'unknown';

    expect(() => parseDashboardSnapshot(invalid)).toThrow(
      expect.objectContaining({ kind: 'invalid_snapshot' }),
    );
  });

  it('validates the published radar and aircraft record shapes', () => {
    const snapshot = structuredClone(dashboardSnapshot);
    snapshot.data.radar.trajectories = [
      {
        icao24: '001234',
        observed_at: '2026-12-21T09:30:00Z',
        latitude: 0,
        longitude: 0,
        altitude_ft: null,
      },
    ];
    snapshot.data.radar.routes = [
      {
        departure_code: 'AAA',
        arrival_code: 'BBB',
        code_system: null,
        departure_airport_name: null,
        arrival_airport_name: null,
        departure_latitude: 1,
        departure_longitude: 2,
        arrival_latitude: 3,
        arrival_longitude: 4,
        sampled_flight_observations: 5,
        unique_aircraft: 2,
      },
    ];
    snapshot.data.aircraft.directory = [
      {
        icao24: '001234',
        registration: null,
        aircraft_type: null,
        first_observed_at: null,
        last_observed_at: null,
        source_observations: 0,
        provider_count: 0,
      },
    ];
    expect(parseDashboardSnapshot(snapshot).data.radar.trajectories).toHaveLength(1);

    Reflect.deleteProperty(snapshot.data.radar.trajectories[0], 'altitude_ft');
    expect(() => parseDashboardSnapshot(snapshot)).toThrow(
      expect.objectContaining({ kind: 'invalid_snapshot' }),
    );
  });

  it('formats the generated timestamp in UTC and derives snapshot freshness', () => {
    expect(formatSnapshotTimestamp('2026-12-21T10:00:00+00:00')).toContain(
      'Dec 21, 2026',
    );
    expect(formatSnapshotTimestamp('2026-12-21T10:00:00+00:00')).toContain('UTC');
    expect(formatSnapshotTimestamp(null)).toBe('Unavailable');
    expect(
      getSnapshotFreshness('2026-12-21T10:00:00Z', Date.parse('2026-12-21T10:04:59Z')),
    ).toBe('FRESH');
    expect(
      getSnapshotFreshness('2026-12-21T10:00:00Z', Date.parse('2026-12-21T10:05:01Z')),
    ).toBe('AGING');
  });
});

import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiClientError } from '../api/client';
import { App } from '../app/App';
import type { DashboardSnapshot } from '../types/api';
import { dashboardSnapshot } from './fixtures';

const harness = vi.hoisted(() => ({
  snapshot: null as unknown,
  refetch: vi.fn(),
}));

vi.mock('../api/queries', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api/queries')>();
  return {
    ...actual,
    useApiHealth: () => ({
      isPending: false,
      data: { service: 'AERIQ API', status: 'healthy' },
      error: null,
    }),
    useDashboardSnapshot: () => harness.snapshot,
    useLatestPipelineExecution: () => ({
      isPending: false,
      data: { status: 'NOT_STARTED' },
    }),
  };
});

vi.mock('../auth/AuthProvider', () => ({
  useAuth: () => ({
    isConfigured: false,
    isLoading: false,
    user: null,
    accessToken: null,
    isAdministrator: false,
    signIn: vi.fn(),
    signOut: vi.fn(),
    clearSession: vi.fn(),
  }),
}));

vi.mock('motion/react', async (importOriginal) => {
  const actual = await importOriginal<typeof import('motion/react')>();
  return { ...actual, useReducedMotion: () => true };
});

function makeSnapshot(): DashboardSnapshot {
  const snapshot = structuredClone(dashboardSnapshot);
  snapshot.data.overview.metrics = {
    ...snapshot.data.overview.metrics,
    aircraft_observed: 6,
    airborne: 3,
    grounded: 2,
    unknown_status: 1,
    avg_airborne_altitude_ft: 28500,
    avg_ground_speed_knots: 218.5,
  };
  snapshot.data.overview.coverage = {
    ...snapshot.data.overview.coverage,
    monitored_regions: 2,
    published_airports: 2,
  };
  snapshot.data.overview.network = [
    {
      snapshot_at: '2026-12-21T11:00:00Z',
      aircraft_count: 7,
      beast_count: 80,
      mlat_count: 12,
      provider: 'Test network',
    },
  ];
  snapshot.data.regions.directory = [
    {
      region_id: 'region-a',
      region_name: 'North Field',
      city: 'North City',
      country_code: 'AA',
      continent: 'Europe',
      center_latitude: 50,
      center_longitude: 8,
      is_monitored: true,
    },
    {
      region_id: 'region-b',
      region_name: 'South Field',
      city: 'South City',
      country_code: 'BB',
      continent: 'Asia',
      center_latitude: 20,
      center_longitude: 70,
      is_monitored: true,
    },
  ];
  snapshot.data.traffic.regional = [
    {
      region_id: 'region-a',
      snapshot_at: '2026-12-21T10:00:00Z',
      total_observations: 14,
      unique_aircraft: 4,
      aircraft_observations: 10,
      airborne_observations: 7,
      ground_aircraft_observations: 2,
      ground_vehicle_observations: 1,
      ground_obstacle_observations: 0,
      unknown_entity_observations: 1,
      avg_airborne_altitude_ft: 28500,
      avg_ground_speed_knots: 218.5,
    },
    {
      region_id: 'region-a',
      snapshot_at: '2026-12-21T11:00:00Z',
      total_observations: 18,
      unique_aircraft: 5,
      aircraft_observations: 13,
      airborne_observations: 9,
      ground_aircraft_observations: 3,
      ground_vehicle_observations: 1,
      ground_obstacle_observations: 0,
      unknown_entity_observations: 1,
      avg_airborne_altitude_ft: 29000,
      avg_ground_speed_knots: 220,
    },
    {
      region_id: 'region-b',
      snapshot_at: '2026-12-21T11:00:00Z',
      total_observations: 9,
      unique_aircraft: 2,
      aircraft_observations: 7,
      airborne_observations: 4,
      ground_aircraft_observations: 2,
      ground_vehicle_observations: 1,
      ground_obstacle_observations: 0,
      unknown_entity_observations: 0,
      avg_airborne_altitude_ft: null,
      avg_ground_speed_knots: null,
    },
  ];
  snapshot.data.traffic.daily = Array.from({ length: 8 }, (_, index) => {
    const date = new Date(Date.UTC(2026, 11, 14 + index))
      .toISOString()
      .slice(0, 10);
    return {
      traffic_date: date,
      region_id: index % 2 === 0 ? 'region-a' : 'region-b',
      snapshots_collected: 4,
      total_observations: 100 + index,
      aircraft_observations: 80 + index,
      unique_aircraft_observed: 20 + index,
      airborne_observations: 50 + index,
      ground_aircraft_observations: 10 + index,
    };
  });
  snapshot.data.traffic.hourly = Array.from({ length: 8 }, (_, index) => ({
    traffic_hour: `2026-12-21T${String(index).padStart(2, '0')}:00:00Z`,
    region_id: index % 2 === 0 ? 'region-a' : 'region-b',
    aircraft_observations: 10 + index,
    unique_aircraft: 4 + index,
  }));
  snapshot.data.radar.positions = [
    {
      ...snapshot.data.radar.positions[0],
      region_id: 'region-a',
      latitude: 50,
      longitude: 8,
      altitude_ft: 28000,
      ground_speed_knots: 220,
      on_ground: false,
    },
  ];
  snapshot.data.radar.routes = [
    {
      departure_code: 'AAA',
      arrival_code: 'BBB',
      code_system: 'IATA',
      departure_airport_name: 'North Airport',
      arrival_airport_name: 'South Airport',
      departure_latitude: 50,
      departure_longitude: 8,
      arrival_latitude: 20,
      arrival_longitude: 70,
      sampled_flight_observations: 34,
      unique_aircraft: 8,
    },
  ];
  snapshot.data.radar.airports = [
    {
      airport_id: 1,
      airport_name: 'North Airport',
      airport_type: 'large_airport',
      iata_code: 'AAA',
      icao_code: 'AAAA',
      country_code: 'AA',
      continent: 'EU',
      municipality: 'North City',
      latitude: 50,
      longitude: 8,
      elevation_ft: 300,
    },
    {
      airport_id: 2,
      airport_name: 'South Airport',
      airport_type: 'large_airport',
      iata_code: 'BBB',
      icao_code: 'BBBB',
      country_code: 'BB',
      continent: 'AS',
      municipality: 'South City',
      latitude: 20,
      longitude: 70,
      elevation_ft: null,
    },
  ];
  snapshot.data.operations.altitude_distribution = [
    { altitude_band: '20,000–30,000 ft', observation_count: 24 },
  ];
  snapshot.data.operations.speed_distribution = [
    { speed_band: '200–250 kt', observation_count: 18 },
  ];
  snapshot.data.operations.vertical_movement = [
    { movement: 'climbing', aircraft_count: 1 },
    { movement: 'level', aircraft_count: 2 },
  ];
  snapshot.data.operations.atmospheric_conditions = [
    {
      region_id: 'region-a',
      observation_count: 5,
      avg_wind_speed_knots: 8,
      avg_outside_air_temperature: -30,
      avg_total_air_temperature: -22,
    },
    {
      region_id: 'region-b',
      observation_count: 4,
      avg_wind_speed_knots: null,
      avg_outside_air_temperature: null,
      avg_total_air_temperature: null,
    },
  ];
  return snapshot;
}

function setSnapshot(snapshot: DashboardSnapshot | null) {
  harness.snapshot = snapshot
    ? {
        isPending: false,
        isFetching: false,
        isRefetchError: false,
        data: snapshot,
        error: null,
        refetch: harness.refetch,
      }
    : {
        isPending: false,
        isFetching: false,
        isRefetchError: false,
        data: undefined,
        error: new ApiClientError(
          'No public snapshot has been published.',
          'http',
          503,
          'DASHBOARD_NOT_READY',
        ),
        refetch: harness.refetch,
      };
}

async function renderRoute(path: string) {
  const view = render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
  await screen.findByRole('heading', { level: 1 });
  return view;
}

describe('analytical dashboard pages', () => {
  beforeEach(() => {
    harness.refetch.mockReset();
    setSnapshot(null);
  });

  it.each([
    ['/', 'Global Overview', 'Aircraft status', 'Geographic overview'],
    ['/traffic', 'Traffic Analytics', 'Daily traffic trends', 'Hourly traffic pattern'],
    ['/regions', 'Regional Intelligence', 'Monitored region directory', 'Latest region rankings'],
    ['/operations', 'Operational Intelligence', 'Altitude distribution', 'Vertical movement'],
  ])('renders the %s analytical structure without a snapshot', async (path, title, firstChart, secondChart) => {
    await renderRoute(path);

    expect(screen.getByRole('heading', { level: 1, name: title })).toBeTruthy();
    expect(screen.getByRole('heading', { name: firstChart })).toBeTruthy();
    expect(screen.getByRole('heading', { name: secondChart })).toBeTruthy();
    expect(screen.getByText('Snapshot not yet published')).toBeTruthy();
    expect(screen.getByText(/No public snapshot is available/)).toBeTruthy();
  });

  it('distinguishes a pending snapshot from a confirmed unpublished snapshot', async () => {
    harness.snapshot = {
      isPending: true,
      isFetching: true,
      isRefetchError: false,
      data: undefined,
      error: null,
      refetch: harness.refetch,
    };
    await renderRoute('/');

    expect(screen.getByText(/Loading the shared dashboard snapshot/)).toBeTruthy();
    expect(screen.queryByText('Snapshot not yet published')).toBeNull();
  });

  it('maps supported snapshot fields to values, units, and scoped route observations', async () => {
    setSnapshot(makeSnapshot());
    await renderRoute('/');

    expect(screen.getByLabelText('Observed aircraft: 6')).toBeTruthy();
    expect(screen.getByLabelText('Average ground speed: 218.5')).toBeTruthy();
    expect(screen.getByLabelText('Average airborne altitude: 28,500')).toBeTruthy();
    expect(screen.getByText('Not catalog totals')).toBeTruthy();
    expect(screen.getByText('knots')).toBeTruthy();
    expect(screen.getByText('feet')).toBeTruthy();
    expect(screen.getByText('Sampled flight observations')).toBeTruthy();
    expect(screen.getByText(/not a per-aircraft journey/i)).toBeTruthy();
    expect(screen.getByText(/Test network/)).toBeTruthy();
  });

  it('keeps nullable telemetry unavailable and handles empty supported datasets', async () => {
    const snapshot = makeSnapshot();
    snapshot.data.overview.metrics.avg_ground_speed_knots = null;
    snapshot.data.overview.metrics.avg_airborne_altitude_ft = null;
    snapshot.data.traffic.daily = [];
    snapshot.data.traffic.hourly = [];
    snapshot.data.traffic.regional = [];
    snapshot.data.operations.altitude_distribution = [];
    snapshot.data.operations.speed_distribution = [];
    setSnapshot(snapshot);
    await renderRoute('/operations');

    expect(screen.getByLabelText('Average ground speed: unavailable')).toBeTruthy();
    expect(screen.getByLabelText('Average airborne altitude: unavailable')).toBeTruthy();
    expect(screen.getAllByRole('heading', { name: 'No chart data' }).length).toBeGreaterThan(0);
  });

  it('filters only available date and region dimensions', async () => {
    setSnapshot(makeSnapshot());
    await renderRoute('/traffic');

    const dates = screen.getByLabelText('Available-date window') as HTMLSelectElement;
    const region = screen.getByLabelText('Monitored region') as HTMLSelectElement;
    expect(screen.getByLabelText('Available daily periods: 8')).toBeTruthy();
    fireEvent.change(dates, { target: { value: '7' } });
    expect(screen.getByLabelText('Available daily periods: 7')).toBeTruthy();
    fireEvent.change(region, { target: { value: 'region-a' } });
    expect(region.value).toBe('region-a');
    expect(dates.value).toBe('7');
  });

  it('provides a real regional directory drill-down with available geography only', async () => {
    setSnapshot(makeSnapshot());
    await renderRoute('/regions');

    const region = screen.getByLabelText('Region drill-down') as HTMLSelectElement;
    fireEvent.change(region, { target: { value: 'region-a' } });

    expect(screen.getByRole('heading', { name: 'North Field' })).toBeTruthy();
    expect(screen.getByText('North City')).toBeTruthy();
    expect(screen.getAllByText('AA').length).toBeGreaterThan(0);
    expect(screen.getByText('Europe')).toBeTruthy();
  });
});

import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiClientError } from '../api/client';
import { App } from '../app/App';
import { dashboardSnapshot } from './fixtures';
import type {
  AircraftDirectoryRecord,
  AircraftPosition,
  DashboardSnapshot,
  TrajectoryPoint,
} from '../types/api';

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

function makePosition(
  icao24: string,
  overrides: Partial<AircraftPosition> = {},
): AircraftPosition {
  return {
    icao24,
    callsign: 'UAL123',
    registration: 'N123AA',
    aircraft_type: 'A320',
    region_id: 'region-a',
    observed_at: '2026-12-21T10:00:00Z',
    latitude: 37,
    longitude: -122,
    altitude_ft: 34_000,
    on_ground: false,
    ground_speed_knots: 420,
    track_degrees: 90,
    vertical_rate_fpm: 0,
    emergency: null,
    ...overrides,
  };
}

function makeCatalog(
  icao24: string,
  index: number,
  overrides: Partial<AircraftDirectoryRecord> = {},
): AircraftDirectoryRecord {
  return {
    icao24,
    registration: `REG${String(index).padStart(2, '0')}`,
    aircraft_type: 'A320',
    first_observed_at: '2026-12-20T10:00:00Z',
    last_observed_at: '2026-12-21T09:00:00Z',
    source_observations: index + 10,
    provider_count: 2,
    ...overrides,
  };
}

function makeSnapshot(): DashboardSnapshot {
  const snapshot = structuredClone(dashboardSnapshot);
  snapshot.data.radar.positions = [];
  snapshot.data.radar.trajectories = [];
  snapshot.data.radar.routes = [];
  snapshot.data.radar.airports = [];
  snapshot.data.aircraft.directory = [];
  snapshot.data.aircraft.types = [];
  snapshot.data.aircraft.type_catalog = [];
  snapshot.data.regions.directory = [];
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

function LocationProbe() {
  const location = useLocation();
  return <output data-testid="location">{`${location.pathname}${location.search}`}</output>;
}

async function renderRoute(path: string) {
  const view = render(
    <MemoryRouter initialEntries={[path]}>
      <LocationProbe />
      <App />
    </MemoryRouter>,
  );
  await screen.findByRole('heading', { level: 1 });
  return view;
}

describe('Flight Radar and Aircraft Explorer', () => {
  beforeEach(() => {
    harness.refetch.mockReset();
    setSnapshot(null);
  });

  it.each([
    ['/radar', 'Flight Radar', 'Geographic airspace view'],
    ['/aircraft', 'Aircraft Explorer', 'Aircraft directory'],
  ])('renders the %s analytical structure and honest unavailable state', async (path, title, section) => {
    await renderRoute(path);

    expect(screen.getByRole('heading', { level: 1, name: title })).toBeTruthy();
    expect(screen.getByRole('heading', { name: section })).toBeTruthy();
    expect(screen.getByText('Snapshot not yet published')).toBeTruthy();
    expect(screen.queryByText(/Publication remains disabled/)).toBeNull();
    expect(screen.getByRole('button', { name: 'Retry snapshot' })).toBeTruthy();
  });

  it('searches and filters radar positions using status, region, altitude and speed', async () => {
    const snapshot = makeSnapshot();
    snapshot.data.radar.positions = [
      makePosition('4CA001', { callsign: 'UAL100', altitude_ft: 35_000, ground_speed_knots: 430 }),
      makePosition('4CA002', { callsign: 'UAL200', on_ground: true, altitude_ft: 0, ground_speed_knots: 0 }),
      makePosition('4CA003', {
        callsign: null,
        registration: null,
        aircraft_type: null,
        region_id: null,
        on_ground: null,
        altitude_ft: null,
        ground_speed_knots: null,
      }),
    ];
    snapshot.data.regions.directory = [
      {
        region_id: 'region-a',
        region_name: 'West Field',
        city: 'West City',
        country_code: 'US',
        continent: 'North America',
        center_latitude: 37,
        center_longitude: -122,
        is_monitored: true,
      },
    ];
    setSnapshot(snapshot);
    await renderRoute('/radar');

    const search = screen.getByRole('searchbox', {
      name: 'Search ICAO, registration, type or callsign',
    });
    fireEvent.change(search, { target: { value: 'UAL100' } });
    expect(screen.getByText('1 matching observed positions')).toBeTruthy();
    expect(screen.getByRole('button', { name: /4CA001/ })).toBeTruthy();

    fireEvent.change(search, { target: { value: '' } });
    fireEvent.change(screen.getByLabelText('Aircraft status'), { target: { value: 'grounded' } });
    expect(screen.getByRole('button', { name: /4CA002/ })).toBeTruthy();
    expect(screen.queryByRole('button', { name: /4CA001/ })).toBeNull();

    fireEvent.change(screen.getByLabelText('Aircraft status'), { target: { value: 'all' } });
    fireEvent.change(screen.getByLabelText('Minimum altitude'), { target: { value: '30000' } });
    fireEvent.change(screen.getByLabelText('Minimum speed'), { target: { value: '400' } });
    fireEvent.change(screen.getByLabelText('Monitored region'), { target: { value: 'region-a' } });
    expect(screen.getByText('1 matching observed positions')).toBeTruthy();
    expect(screen.getByRole('button', { name: /4CA001/ })).toBeTruthy();
  });

  it('selects aircraft and presents nullable telemetry without converting it to zero', async () => {
    const snapshot = makeSnapshot();
    snapshot.data.radar.positions = [
      makePosition('4CA003', {
        callsign: null,
        registration: null,
        aircraft_type: null,
        region_id: null,
        on_ground: null,
        altitude_ft: null,
        ground_speed_knots: null,
        track_degrees: null,
        vertical_rate_fpm: null,
      }),
    ];
    setSnapshot(snapshot);
    await renderRoute('/radar');

    fireEvent.click(screen.getByRole('button', { name: /4CA003/ }));
    const telemetry = screen.getByLabelText('Selected aircraft telemetry');
    expect(within(telemetry).getByRole('heading', { name: '4CA003' })).toBeTruthy();
    expect(within(telemetry).getByText('Unknown')).toBeTruthy();
    for (const field of ['Heading', 'Altitude', 'Ground speed', 'Vertical rate']) {
      expect(within(telemetry).getByText(field).nextElementSibling?.textContent).toBe('Unavailable');
    }
  });

  it('sorts and paginates catalog rows, and searches observed callsigns', async () => {
    const snapshot = makeSnapshot();
    snapshot.data.aircraft.directory = Array.from({ length: 21 }, (_, index) =>
      makeCatalog(
        `00${String(index + 1).padStart(4, '0')}`,
        index + 1,
        index === 20 ? { registration: 'AAA00' } : {},
      ),
    );
    snapshot.data.radar.positions = [
      makePosition('000021', { callsign: 'TAIL21', registration: 'AAA00' }),
    ];
    setSnapshot(snapshot);
    await renderRoute('/aircraft');

    fireEvent.click(screen.getByRole('button', { name: 'Sort by Registration' }));
    const table = screen.getByRole('table', {
      name: 'Paginated aircraft directory and latest observed records',
    });
    expect(within(table).getAllByRole('row')[1].textContent).toContain('000021');
    expect(screen.getByText('21 matching aircraft records')).toBeTruthy();

    const search = screen.getByRole('searchbox', { name: 'Search aircraft' });
    fireEvent.change(search, { target: { value: 'TAIL21' } });
    expect(within(table).getAllByRole('row')).toHaveLength(2);
    expect(within(table).getByText('TAIL21')).toBeTruthy();
    fireEvent.change(search, { target: { value: '' } });
    fireEvent.click(screen.getByRole('button', { name: 'Sort by ICAO address' }));
    fireEvent.click(screen.getByRole('button', { name: 'Next' }));
    expect(within(table).getByText('000021')).toBeTruthy();
    expect(screen.getByText('Page 2 of 2')).toBeTruthy();
  });

  it('keeps catalog-only and observed-only records distinct and locates by ICAO in radar', async () => {
    const snapshot = makeSnapshot();
    snapshot.data.aircraft.directory = [
      makeCatalog('CAT001', 1, { aircraft_type: null, registration: null }),
    ];
    snapshot.data.radar.positions = [
      makePosition('OBS001', {
        callsign: null,
        registration: null,
        aircraft_type: null,
      }),
    ];
    snapshot.data.radar.trajectories = [
      {
        icao24: 'OBS001',
        observed_at: '2026-12-21T09:30:00Z',
        latitude: 36,
        longitude: -121,
        altitude_ft: null,
      },
    ] satisfies TrajectoryPoint[];
    snapshot.data.aircraft.types = [{ aircraft_type: 'A320', aircraft_count: 1 }];
    snapshot.data.aircraft.type_catalog = [
      { aircraft_type: 'A320', type_category: 'Narrow body' },
    ];
    setSnapshot(snapshot);
    await renderRoute('/aircraft');

    expect(screen.getByText('Catalog')).toBeTruthy();
    expect(screen.getByText('Observed only')).toBeTruthy();
    expect(screen.getByLabelText('Aircraft catalog records: 1')).toBeTruthy();
    expect(screen.getByLabelText('Observed aircraft: 1')).toBeTruthy();
    expect(screen.getByText('Narrow body')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'OBS001' }));
    expect(screen.getByRole('heading', { name: 'OBS001' })).toBeTruthy();
    fireEvent.click(screen.getByRole('link', { name: 'Locate on Radar' }));
    await screen.findByRole('heading', { level: 1, name: 'Flight Radar' });

    expect(screen.getByRole('heading', { level: 1, name: 'Flight Radar' })).toBeTruthy();
    expect(screen.getByTestId('location').textContent).toBe('/radar?icao24=OBS001');
    expect(screen.getByRole('heading', { name: 'OBS001' })).toBeTruthy();
  });

  it('shows missing-position unavailable state when locating a catalog-only aircraft', async () => {
    const snapshot = makeSnapshot();
    snapshot.data.aircraft.directory = [makeCatalog('CAT001', 1)];
    setSnapshot(snapshot);
    await renderRoute('/aircraft');

    fireEvent.click(screen.getByRole('button', { name: 'CAT001' }));
    expect(screen.getByText(/No published latest position is associated/)).toBeTruthy();
    fireEvent.click(screen.getByRole('link', { name: 'Locate on Radar' }));
    await screen.findByRole('heading', { level: 1, name: 'Flight Radar' });
    expect(screen.getByText(/No position is available for ICAO CAT001/)).toBeTruthy();
    expect(screen.getByTestId('location').textContent).toBe('/radar?icao24=CAT001');
  });
});

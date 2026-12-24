import { buildHistoricalTrails, filterHistoricalPoints } from '../lib/historicalTrails';
import { isSnapshotLoading, publicDatasetCount } from '../api/queries';
import { lazy, Suspense, useMemo, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { Plane } from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { useDashboardSnapshot } from '../api/queries';
import { KPICard } from '../components/analytics/KPICard';
import { StaggerItem, StaggeredGrid } from '../components/motion/AnimationPrimitives';
import { Button } from '../components/ui/Button';
import { DataUnavailable } from '../components/ui/DataUnavailable';
import { ErrorState } from '../components/ui/ErrorState';
import { SearchInput } from '../components/ui/SearchInput';
import { SectionHeader } from '../components/ui/SectionHeader';
import { Select } from '../components/ui/Select';
import { StatusNotice } from '../components/ui/StatusNotice';
import { PageFrame } from '../components/layout/PageFrame';
import { filterAircraftPositions, normalizeIcao24 } from '../lib/aircraftIntelligence';
import { formatNumber } from '../lib/format';
import { formatSnapshotTimestamp } from '../lib/snapshotFormat';
import type { AircraftPosition, AirportRecord, RegionDirectoryRecord, TrajectoryPoint } from '../types/api';
import {
  RADAR_CAMERA_OPTIONS,
  RADAR_MODE_OPTIONS,
  type RadarCameraPreset,
  type RadarLayerVisibility,
  type RadarVisualizationMode,
  type RadarVisualizationState,
} from '../types/radarVisualization';
import { PAGE_ROUTES } from '../config/routes';

const page = PAGE_ROUTES.find((route) => route.path === '/radar')!;
const MARKER_LIMIT = 1_200;
const ROUTE_LIMIT = 500;
const AIRPORT_LIMIT = 600;

const LazyGlobeRadar = lazy(() => import('../components/radar/GlobeRadar'));

function supportsWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas');
    return Boolean(
      window.WebGLRenderingContext &&
      (canvas.getContext('webgl') || canvas.getContext('experimental-webgl')),
    );
  } catch {
    return false;
  }
}

const CAMERA_BOUNDS: Record<
  RadarCameraPreset,
  { west: number; east: number; south: number; north: number }
> = {
  global: { west: -180, east: 180, south: -90, north: 90 },
  asia: { west: 25, east: 180, south: -12, north: 82 },
  europe: { west: -25, east: 46, south: 34, north: 72 },
  'north-america': { west: -170, east: -50, south: 5, north: 85 },
  'south-america': { west: -82, east: -34, south: -56, north: 13 },
  africa: { west: -20, east: 55, south: -36, north: 38 },
  'middle-east': { west: 25, east: 65, south: 10, north: 45 },
  oceania: { west: 110, east: 180, south: -50, north: 10 },
};

const defaultLayers: RadarLayerVisibility = {
  markers: true,
  trails: true,
  routes: false,
  airports: false,
  labels: false,
  density: false,
};

const defaultVisualization: RadarVisualizationState = {
  renderer: 'coordinate-map',
  mode: 'all-aircraft',
  cameraPreset: 'global',
  layers: defaultLayers,
  selectedAircraftIcao24: null,
};

interface NumericRangeProps {
  label: string;
  minLabel: string;
  maxLabel: string;
  minValue: string;
  maxValue: string;
  onMinChange: (value: string) => void;
  onMaxChange: (value: string) => void;
}

function NumericRange({
  label,
  maxLabel,
  maxValue,
  minLabel,
  minValue,
  onMaxChange,
  onMinChange,
}: NumericRangeProps) {
  return (
    <fieldset className="radar-range">
      <legend>{label}</legend>
      <label className="field">
        <span className="field__label">{minLabel}</span>
        <input
          className="input"
          onChange={(event) => onMinChange(event.currentTarget.value)}
          type="number"
          value={minValue}
        />
      </label>
      <label className="field">
        <span className="field__label">{maxLabel}</span>
        <input
          className="input"
          onChange={(event) => onMaxChange(event.currentTarget.value)}
          type="number"
          value={maxValue}
        />
      </label>
    </fieldset>
  );
}

function numberFilter(value: string): number | null {
  if (!value.trim()) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function observationFreshness(timestamp: string): string {
  const age = Date.now() - Date.parse(timestamp);
  if (!Number.isFinite(age)) return 'Unavailable';
  if (age < 0) return 'Timestamp is in the future';
  if (age <= 5 * 60 * 1000) return 'Recent snapshot observation';
  if (age <= 60 * 60 * 1000) return 'Earlier snapshot observation';
  return 'Older snapshot observation';
}

function telemetryValue(value: number | null, unit: string): string {
  return value === null ? 'Unavailable' : `${formatNumber(value)} ${unit}`;
}

function cameraOptions() {
  return RADAR_CAMERA_OPTIONS.map(({ value, label }) => ({ value, label }));
}

function selectedPosition(
  positions: readonly AircraftPosition[],
  selectedIcao24: string | null,
): AircraftPosition | null {
  if (!selectedIcao24) return null;
  const normalized = normalizeIcao24(selectedIcao24);
  return positions.find((position) => normalizeIcao24(position.icao24) === normalized) ?? null;
}

function CoordinateRadar({
  cameraPreset,
  layers,
  positions,
  routes,
  airports,
  trajectories,
  selectedIcao24,
}: {
  cameraPreset: RadarCameraPreset;
  layers: RadarLayerVisibility;
  positions: readonly AircraftPosition[];
  routes: readonly {
    departure_code: string;
    arrival_code: string;
    departure_latitude: number;
    departure_longitude: number;
    arrival_latitude: number;
    arrival_longitude: number;
  }[];
  airports: readonly {
    airport_name: string;
    iata_code: string | null;
    icao_code: string | null;
    latitude: number;
    longitude: number;
  }[];
  trajectories: readonly TrajectoryPoint[];
  selectedIcao24: string | null;
}) {
  const bounds = CAMERA_BOUNDS[cameraPreset];
  const isVisible = (latitude: number, longitude: number) =>
    latitude >= bounds.south &&
    latitude <= bounds.north &&
    longitude >= bounds.west &&
    longitude <= bounds.east;
  const project = (latitude: number, longitude: number) => ({
    x: 24 + ((longitude - bounds.west) / (bounds.east - bounds.west)) * 952,
    y: 24 + ((bounds.north - latitude) / (bounds.north - bounds.south)) * 452,
  });
  const visiblePositions = positions.filter((item) =>
    isVisible(item.latitude, item.longitude),
  );
  const historicalTrails = buildHistoricalTrails(trajectories, selectedIcao24);
  const visibleRoutes = routes
    .filter(
      (route) =>
        isVisible(route.departure_latitude, route.departure_longitude) &&
        isVisible(route.arrival_latitude, route.arrival_longitude),
    )
    .slice(0, ROUTE_LIMIT);
  const visibleAirports = airports
    .filter((airport) => isVisible(airport.latitude, airport.longitude))
    .slice(0, AIRPORT_LIMIT);
  const renderedPositions = visiblePositions.slice(0, MARKER_LIMIT);
  const density = new Map<string, { x: number; y: number; count: number }>();
  if (layers.density) {
    for (const position of visiblePositions) {
      const { x, y } = project(position.latitude, position.longitude);
      const column = Math.min(23, Math.floor((x / 1000) * 24));
      const row = Math.min(11, Math.floor((y / 500) * 12));
      const key = `${column}:${row}`;
      const bin = density.get(key) ?? {
        x: 24 + (column + 0.5) * (952 / 24),
        y: 24 + (row + 0.5) * (452 / 12),
        count: 0,
      };
      bin.count += 1;
      density.set(key, bin);
    }
  }
  const hasContent =
    visiblePositions.length > 0 ||
    historicalTrails.length > 0 ||
    visibleRoutes.length > 0 ||
    visibleAirports.length > 0;

  return (
    <figure className="coordinate-map radar-map">
      <svg
        aria-label={`${RADAR_CAMERA_OPTIONS.find((option) => option.value === cameraPreset)?.label ?? 'Global'} coordinate view`}
        preserveAspectRatio="xMidYMid meet"
        role="img"
        viewBox="0 0 1000 500"
      >
        <rect fill="var(--color-titanium-mist)" height="500" rx="8" width="1000" />
        {[1, 2, 3].map((line) => (
          <g key={line}>
            <line stroke="#d7dcda" strokeDasharray="4 7" x1="24" x2="976" y1={line * 125} y2={line * 125} />
            <line stroke="#d7dcda" strokeDasharray="4 7" x1={line * 250} x2={line * 250} y1="24" y2="476" />
          </g>
        ))}
        {layers.density &&
          [...density.entries()].map(([key, bin]) => (
            <circle
              cx={bin.x}
              cy={bin.y}
              fill="var(--page-accent)"
              fillOpacity="0.5"
              key={key}
              r={Math.min(18, 4 + Math.sqrt(bin.count) * 2)}
            >
              <title>{`${formatNumber(bin.count)} observed positions in this coordinate bin`}</title>
            </circle>
          ))}
        {layers.routes &&
          visibleRoutes.map((route) => {
            const departure = project(route.departure_latitude, route.departure_longitude);
            const arrival = project(route.arrival_latitude, route.arrival_longitude);
            return (
              <line
                key={`${route.departure_code}-${route.arrival_code}`}
                stroke="var(--color-semantic-info)"
                strokeDasharray="3 7"
                strokeOpacity="0.75"
                strokeWidth="1.5"
                x1={departure.x}
                x2={arrival.x}
                y1={departure.y}
                y2={arrival.y}
              >
                <title>{`Airport connection ${route.departure_code} to ${route.arrival_code}; sampled observations, not an aircraft track`}</title>
              </line>
            );
          })}
        {layers.trails && historicalTrails.flatMap((trail, index) => trail.points.slice(1).map((point, segment) => {
          const previous = trail.points[segment];
          // Clip adjacent pairs, rather than filtering points and joining across hidden gaps.
          if (!isVisible(previous.lat, previous.lng) || !isVisible(point.lat, point.lng) || Math.abs(point.lng - previous.lng) > 180) return null;
          const start = project(previous.lat, previous.lng), end = project(point.lat, point.lng);
          return <line key={`${trail.icao24}-${index}-${segment}`} x1={start.x} y1={start.y} x2={end.x} y2={end.y}
            stroke={trail.colors[segment + 1]} strokeWidth={trail.selected ? 2.5 : 1.8} strokeLinecap="round">
            <title>{`Historical sampled trajectory for ${trail.icao24}; consecutive observations only`}</title>
          </line>;
        }))}
        {layers.airports &&
          visibleAirports.map((airport) => {
            const point = project(airport.latitude, airport.longitude);
            const label = airport.iata_code ?? airport.icao_code ?? airport.airport_name;
            return (
              <g key={`${airport.iata_code ?? airport.icao_code ?? airport.airport_name}-${airport.latitude}-${airport.longitude}`}>
                <rect fill="var(--color-surface)" height="7" stroke="var(--color-runway-charcoal)" width="7" x={point.x - 3.5} y={point.y - 3.5} />
                <title>{airport.airport_name}</title>
                {layers.labels && (
                  <text className="radar-map__label" x={point.x + 6} y={point.y - 5}>{label}</text>
                )}
              </g>
            );
          })}
        {layers.markers &&
          renderedPositions.map((position) => {
            const point = project(position.latitude, position.longitude);
            const isSelected =
              normalizeIcao24(position.icao24) === normalizeIcao24(selectedIcao24);
            return (
              <g key={`${position.icao24}-${position.observed_at}`}>
                {isSelected && (
                  <circle
                    cx={point.x}
                    cy={point.y}
                    fill="none"
                    r="8"
                    stroke="var(--color-runway-charcoal)"
                    strokeWidth="1.5"
                  />
                )}
                <circle
                  cx={point.x}
                  cy={point.y}
                  fill="var(--page-accent)"
                  fillOpacity="0.82"
                  r="3.2"
                >
                  <title>{`${position.icao24} · ${position.region_id ?? 'region unavailable'} · ${position.observed_at}`}</title>
                </circle>
                {layers.labels && (
                  <text className="radar-map__label" x={point.x + 6} y={point.y - 5}>{position.icao24}</text>
                )}
              </g>
            );
          })}
      </svg>
      <figcaption>
        {hasContent
          ? `${formatNumber(visiblePositions.length)} positions in camera · ${formatNumber(historicalTrails.length)} continuous historical sections · ${formatNumber(visibleRoutes.length)} airport connections · ${formatNumber(visibleAirports.length)} airports`
          : 'No published geographic records fall within this camera preset.'}
        {visiblePositions.length > renderedPositions.length &&
          ` · Showing ${formatNumber(renderedPositions.length)} markers; density includes all visible positions.`}
      </figcaption>
    </figure>
  );
}

function SnapshotNotice({
  isPending,
  error,
  refetch,
}: {
  isPending: boolean;
  error: unknown;
  refetch: () => void;
}) {
  if (isPending || !error) return null;
  const notReady =
    typeof error === 'object' &&
    error !== null &&
    'code' in error &&
    error.code === 'DASHBOARD_NOT_READY';
  return (
    <div className="dashboard-availability">
      {notReady ? (
        <DataUnavailable
          description="The API reports no published snapshot. Radar data remains unavailable until a validated snapshot is returned."
          title="Snapshot not yet published"
        />
      ) : (
        <ErrorState
          description="Radar controls remain available. Retry the shared dashboard snapshot."
          onRetry={refetch}
          title="Dashboard data unavailable"
        />
      )}
      {notReady && (
        <Button onClick={refetch} variant="secondary">Retry snapshot</Button>
      )}
    </div>
  );
}

export function FlightRadarPage() {
  const query = useDashboardSnapshot();
  const reducedMotion = Boolean(useReducedMotion());
  const [searchParams, setSearchParams] = useSearchParams();
  const queryIcao = normalizeIcao24(searchParams.get('icao24'));
  const [visualization, setVisualization] = useState<RadarVisualizationState>({
    ...defaultVisualization,
    selectedAircraftIcao24: queryIcao || null,
  });
  const [webGLAvailable] = useState(supportsWebGL);
  const [resetRequest, setResetRequest] = useState(0);
  const [selectedAirport, setSelectedAirport] = useState<AirportRecord | null>(null);
  const [status, setStatus] = useState<'all' | 'airborne' | 'grounded' | 'unknown'>('all');
  const [search, setSearch] = useState('');
  const [regionId, setRegionId] = useState('all');
  const [minAltitude, setMinAltitude] = useState('');
  const [maxAltitude, setMaxAltitude] = useState('');
  const [minSpeed, setMinSpeed] = useState('');
  const [maxSpeed, setMaxSpeed] = useState('');
  const data = query.data?.data;
  const positions = data?.radar.positions ?? [];
  const trajectories = data?.radar.trajectories ?? [];
  const monitoredRegions = (data?.regions.directory ?? []).filter(
    (region: RegionDirectoryRecord) => region.is_monitored,
  );
  const regionOptions = [
    { value: 'all', label: 'All monitored regions' },
    ...monitoredRegions.map((region) => ({
      value: region.region_id,
      label: [region.region_name, region.city, region.country_code]
        .filter(Boolean)
        .join(' · '),
    })),
  ];
  const filteredPositions = useMemo(
    () =>
      filterAircraftPositions(positions, {
        search,
        status,
        regionId,
        minAltitude: numberFilter(minAltitude),
        maxAltitude: numberFilter(maxAltitude),
        minSpeed: numberFilter(minSpeed),
        maxSpeed: numberFilter(maxSpeed),
      }),
    [maxAltitude, maxSpeed, minAltitude, minSpeed, positions, regionId, search, status],
  );
  const filteredIcao24s = useMemo(
    () => new Set(filteredPositions.map((position) => normalizeIcao24(position.icao24))),
    [filteredPositions],
  );
  const invalidRange = (min: string, max: string) => {
    const minValue = numberFilter(min);
    const maxValue = numberFilter(max);
    return minValue !== null && maxValue !== null && minValue > maxValue;
  };
  const selectedIcao24 = queryIcao || visualization.selectedAircraftIcao24;
  const selected = selectedPosition(positions, selectedIcao24);
  const filtersActive = Boolean(search.trim() || status !== 'all' || regionId !== 'all' || minAltitude || maxAltitude || minSpeed || maxSpeed);
  const trajectoryState = data?.documentation.availability?.trajectories;
  const restrictedTrajectories = trajectoryState !== undefined && trajectoryState !== 'available';
  const visibleHistoricalPoints = useMemo(() => restrictedTrajectories ? [] : filterHistoricalPoints(trajectories, filteredIcao24s, filtersActive), [trajectories, filteredIcao24s, filtersActive, restrictedTrajectories]);
  const eligibleTrails = useMemo(() => buildHistoricalTrails(visibleHistoricalPoints, selectedIcao24), [visibleHistoricalPoints, selectedIcao24]);
  const trailExplanation = !query.data ? 'Historical trajectory availability will be known after a valid snapshot loads.'
    : restrictedTrajectories ? 'Historical trajectory data is unavailable under the snapshot’s recorded publication permissions.'
    : !trajectories.length ? 'The published snapshot contains no historical trajectory observations.'
    : !visibleHistoricalPoints.length ? 'Current-position filters exclude the historical aircraft. Clear filters to explore independent historical observations.'
    : !eligibleTrails.length ? 'No continuous historical trail can be drawn: at least two distinct, valid observations of the same aircraft within two minutes and 100 km are required.'
    : !visualization.layers.trails ? 'Historical trails are switched off. Enable Historical trails to show them alongside aircraft markers.'
    :  `Historical trails for ${new Set(eligibleTrails.map(trail => trail.icao24)).size} aircraft from eligible observations. Older points fade; gaps over two minutes or jumps over 100 km are not connected. Historical aircraft may be absent from the latest-position sample.`;
  const setSelection = (icao24: string | null) => {
    const next = new URLSearchParams(searchParams);
    if (icao24) next.set('icao24', normalizeIcao24(icao24));
    else next.delete('icao24');
    setSearchParams(next, { replace: true });
    setVisualization((current) => ({ ...current, selectedAircraftIcao24: icao24 }));
  };
  const setMode = (mode: RadarVisualizationMode) => {
    const layers: Record<RadarVisualizationMode, RadarLayerVisibility> = {
      'all-aircraft': { ...defaultLayers },
      'flight-trails': { ...defaultLayers, trails: true },
      'route-network': { ...defaultLayers, markers: false, trails: false, routes: true },
      airports: { ...defaultLayers, markers: false, trails: false, airports: true },
      'traffic-density': { ...defaultLayers, markers: false, trails: false, density: true },
    };
    setVisualization((current) => ({ ...current, mode, layers: layers[mode] }));
  };

  return (
    <PageFrame page={page}>
      <div className="dashboard-stack">
        <SnapshotNotice
          error={query.data ? null : query.error}
          isPending={isSnapshotLoading(query)}
          refetch={() => void query.refetch()}
        />
        <StatusNotice title="Observation scope">
          Latest published positions and sampled regional observations from the shared snapshot.
          This is not continuously live flight tracking.
        </StatusNotice>
        <StaggeredGrid className="kpi-grid dashboard-kpis" label="Flight radar metrics">
          <StaggerItem><KPICard icon={Plane} loading={isSnapshotLoading(query)} title="Aircraft positions" unit="latest observed" value={publicDatasetCount(query.data, 'positions', positions.length)} /></StaggerItem>
          <StaggerItem><KPICard icon={Plane} loading={isSnapshotLoading(query)} title="Historical trajectory points" unit="sampled" value={publicDatasetCount(query.data, 'trajectories', trajectories.length)} /></StaggerItem>
          <StaggerItem><KPICard loading={isSnapshotLoading(query)} title="Airport connections" unit="not per-aircraft routes" value={publicDatasetCount(query.data, 'routes', data?.radar.routes.length ?? 0)} /></StaggerItem>
          <StaggerItem><KPICard loading={isSnapshotLoading(query)} title="Airport records" unit="published catalog" value={publicDatasetCount(query.data, 'airports', data?.radar.airports.length ?? 0)} /></StaggerItem>
        </StaggeredGrid>
        <section className="dashboard-panel card radar-controls" aria-label="Radar filters">
          <SectionHeader
            description="Search identifiers and constrain the latest-position set; unavailable telemetry is not treated as zero."
            title="Aircraft search and filters"
          />
          <div className="radar-filter-grid">
            <SearchInput
              label="Search ICAO, registration, type or callsign"
              onChange={(event) => setSearch(event.currentTarget.value)}
              placeholder="e.g. 4CA123 or callsign"
              value={search}
            />
            <Select
              label="Aircraft status"
              onChange={(event) => setStatus(event.currentTarget.value as typeof status)}
              options={[
                { value: 'all', label: 'All statuses' },
                { value: 'airborne', label: 'Airborne' },
                { value: 'grounded', label: 'Grounded' },
                { value: 'unknown', label: 'Unknown status' },
              ]}
              value={status}
            />
            <Select
              label="Monitored region"
              onChange={(event) => setRegionId(event.currentTarget.value)}
              options={regionOptions}
              value={regionId}
            />
            <NumericRange
              label="Altitude · feet"
              maxLabel="Maximum altitude"
              maxValue={maxAltitude}
              minLabel="Minimum altitude"
              minValue={minAltitude}
              onMaxChange={setMaxAltitude}
              onMinChange={setMinAltitude}
            />
            <NumericRange
              label="Ground speed · knots"
              maxLabel="Maximum speed"
              maxValue={maxSpeed}
              minLabel="Minimum speed"
              minValue={minSpeed}
              onMaxChange={setMaxSpeed}
              onMinChange={setMinSpeed}
            />
          </div>
          {invalidRange(minAltitude, maxAltitude) || invalidRange(minSpeed, maxSpeed) ? (
            <p className="field-error" role="status">A minimum filter cannot exceed its maximum.</p>
          ) : null}
          <p className="radar-result-count" aria-live="polite">
            {query.data ? `${formatNumber(filteredPositions.length)} matching observed positions` : 'Position totals unavailable'}
          </p>
        </section>
        <div className="radar-layout">
          <div className="radar-main-column">
            <section className="dashboard-panel card">
              <SectionHeader
                description="Interactive 3D Earth with sampled aircraft positions, historical trajectories and airport connections."
                title="Geographic airspace view"
              />
              <div className="radar-mode-switch" role="group" aria-label="Visualization mode">
                {RADAR_MODE_OPTIONS.map((option) => (
                  <Button
                    aria-pressed={visualization.mode === option.value}
                    key={option.value}
                    onClick={() => setMode(option.value)}
                    variant={visualization.mode === option.value ? 'primary' : 'outline'}
                  >
                    {option.label}
                  </Button>
                ))}
              </div>
              <div className="radar-map-toolbar">
                <Select
                  label="Geographic camera preset"
                  onChange={(event) => {
                    const cameraPreset = event.currentTarget.value as RadarCameraPreset;
                    setVisualization((current) => ({
                      ...current,
                      cameraPreset,
                    }));
                  }}
                  options={cameraOptions()}
                  value={visualization.cameraPreset}
                />
                <Button
                  onClick={() => {
                    setSelection(null);
                    setVisualization((current) => ({ ...current, cameraPreset: 'global' }));
                    setResetRequest((value) => value + 1);
                  }}
                  variant="outline"
                >
                  Reset camera
                </Button>
                <span>
                  {webGLAvailable
                    ? 'Current renderer: interactive 3D globe'
                    : 'Current renderer: lightweight coordinate map'}
                </span>
              </div>
              <fieldset className="radar-layer-controls">
                <legend>Map layers</legend>
                {(
                  [
                    ['markers', 'Aircraft markers'],
                    ['trails', 'Historical trails'],
                    ['routes', 'Airport connections'],
                    ['airports', 'Airports'],
                    ['density', 'Traffic density'],
                    ['labels', 'Labels'],
                  ] as const
                ).map(([layer, label]) => (
                  <label key={layer}>
                    <input
                      checked={visualization.layers[layer] && (layer !== 'trails' || !restrictedTrajectories)}
                      disabled={layer === 'trails' && restrictedTrajectories}
                      onChange={(event) => {
                        const checked = event.currentTarget.checked;
                        setVisualization((current) => ({
                          ...current,
                          layers: { ...current.layers, [layer]: checked },
                        }));
                      }}
                      type="checkbox"
                    />
                    {label}
                  </label>
                ))}
              </fieldset>
              <StatusNotice title="Historical trajectory availability">{trailExplanation}</StatusNotice>
              {query.data ? (
                data?.documentation.availability?.[visualization.mode === 'route-network' ? 'routes' : visualization.mode === 'airports' ? 'airports' : visualization.mode === 'flight-trails' ? 'trajectories' : 'positions']?.startsWith('unavailable') ? (
                  <DataUnavailable title="This map layer is unavailable" description="The published snapshot restricts this source data under its recorded publication permissions. Choose an available layer; no records are estimated." />
                ) : webGLAvailable ? (
                  <Suspense fallback={<div className="coordinate-map--empty"><DataUnavailable title="Loading interactive globe" /></div>}>
                    <LazyGlobeRadar
                      airports={data?.radar.airports ?? []}
                      cameraPreset={visualization.cameraPreset}
                      resetRequest={resetRequest}
                      layers={visualization.layers}
                      onSelectAircraft={setSelection}
                      onSelectAirport={setSelectedAirport}
                      positions={filteredPositions}
                      reducedMotion={reducedMotion}
                      routes={data?.radar.routes ?? []}
                      selectedIcao24={selectedIcao24}
                      trajectories={visibleHistoricalPoints}
                    />
                  </Suspense>
                ) : (
                  <CoordinateRadar
                    airports={data?.radar.airports ?? []}
                    cameraPreset={visualization.cameraPreset}
                    layers={visualization.layers}
                    positions={filteredPositions}
                    routes={data?.radar.routes ?? []}
                    selectedIcao24={selectedIcao24}
                    trajectories={visibleHistoricalPoints}
                  />
                )
              ) : (
                <div className="coordinate-map--empty"><DataUnavailable title="Position data unavailable" /></div>
              )}
              <StatusNotice title="Data provenance">
                Flight trails connect sampled historical trajectory points by matching ICAO identifier.
                Dotted network lines are resolved airport-to-airport aggregates and are not aircraft tracks.
              </StatusNotice>
              {selectedAirport && (
                <StatusNotice title="Selected airport">
                  {`${selectedAirport.airport_name} · ${selectedAirport.iata_code ?? 'IATA unavailable'} / ${selectedAirport.icao_code ?? 'ICAO unavailable'} · ${selectedAirport.municipality ?? 'Municipality unavailable'} · ${selectedAirport.country_code ?? 'Country unavailable'} · ${selectedAirport.elevation_ft === null ? 'Elevation unavailable' : `${formatNumber(selectedAirport.elevation_ft)} ft`} · ${selectedAirport.airport_type}`}
                </StatusNotice>
              )}
            </section>
            <section className="dashboard-panel card radar-aircraft-list">
              <SectionHeader description="Select a latest-position record for telemetry." title="Observed aircraft" />
              {filteredPositions.length ? (
                <div className="radar-aircraft-list__items">
                  {filteredPositions.slice(0, 100).map((position) => (
                    <button
                      aria-pressed={normalizeIcao24(position.icao24) === normalizeIcao24(selectedIcao24)}
                      className="radar-aircraft-list__item"
                      key={position.icao24}
                      onClick={() => setSelection(position.icao24)}
                      type="button"
                    >
                      <strong>{position.icao24}</strong>
                      <span>{position.callsign ?? position.registration ?? 'Identifier only'}</span>
                      <span>{position.region_id ?? 'Region unavailable'}</span>
                    </button>
                  ))}
                  {filteredPositions.length > 100 && (
                    <p>Showing 100 of {formatNumber(filteredPositions.length)} matching positions.</p>
                  )}
                </div>
              ) : (
                <DataUnavailable description="No published latest positions match the current filters." title="No matching aircraft" />
              )}
            </section>
          </div>
          <aside className="dashboard-panel card radar-telemetry" aria-label="Selected aircraft telemetry">
            <SectionHeader description="Latest available snapshot telemetry for the selected ICAO address." title="Selected aircraft" />
            <AnimatePresence mode="wait" initial={false}>
              {selected ? (
                <motion.div
                  animate={{ opacity: 1, x: 0 }}
                  initial={reducedMotion ? false : { opacity: 0, x: 10 }}
                  exit={reducedMotion ? undefined : { opacity: 0, x: -8 }}
                  key={selected.icao24}
                  transition={{ duration: reducedMotion ? 0 : 0.18 }}
                >
                  <h3 className="radar-telemetry__icao">{selected.icao24}</h3>
                  <p>{selected.callsign ?? 'Callsign unavailable'}</p>
                  <dl className="radar-telemetry__grid">
                    <div><dt>Position</dt><dd>{formatNumber(selected.latitude)}, {formatNumber(selected.longitude)}</dd></div>
                    <div><dt>Heading</dt><dd>{telemetryValue(selected.track_degrees, '°')}</dd></div>
                    <div><dt>Altitude</dt><dd>{telemetryValue(selected.altitude_ft, 'ft')}</dd></div>
                    <div><dt>Ground speed</dt><dd>{telemetryValue(selected.ground_speed_knots, 'kt')}</dd></div>
                    <div><dt>Vertical rate</dt><dd>{telemetryValue(selected.vertical_rate_fpm, 'ft/min')}</dd></div>
                    <div><dt>Flight status</dt><dd>{selected.on_ground === null ? 'Unknown' : selected.on_ground ? 'Grounded' : 'Airborne'}</dd></div>
                    <div><dt>Region</dt><dd>{selected.region_id ?? 'Unavailable'}</dd></div>
                    <div><dt>Observed</dt><dd>{formatSnapshotTimestamp(selected.observed_at)}</dd></div>
                    <div><dt>Freshness</dt><dd>{observationFreshness(selected.observed_at)}</dd></div>
                    <div><dt>Trajectory samples</dt><dd>{formatNumber(trajectories.filter((point) => normalizeIcao24(point.icao24) === normalizeIcao24(selected.icao24)).length)}</dd></div>
                  </dl>
                </motion.div>
              ) : (
                <motion.div
                  animate={{ opacity: 1 }}
                  initial={reducedMotion ? false : { opacity: 0 }}
                  key="no-position"
                  transition={{ duration: reducedMotion ? 0 : 0.16 }}
                >
                  <DataUnavailable
                    description={selectedIcao24
                      ? `No position is available for ICAO ${selectedIcao24}. Coordinates are not inferred.`
                      : 'Choose an observed aircraft to inspect available telemetry.'}
                    title={selectedIcao24 ? 'Position unavailable' : 'No aircraft selected'}
                  />
                </motion.div>
              )}
            </AnimatePresence>
          </aside>
        </div>
      </div>
    </PageFrame>
  );
}


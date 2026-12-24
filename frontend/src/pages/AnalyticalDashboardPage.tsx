import { compareDistributionBands, displayCategory } from '../charts/distributionFormat';
import { AircraftStatusDonut } from '../components/charts/AircraftStatusDonut';
import { AIRCRAFT_STATUS_COLORS } from '../charts/aircraftStatus';
import { AnalyticalGrid } from '../components/charts/AnalyticalGrid';
import { CategoryBarChart } from '../components/charts/CategoryBarChart';
import { regionCategory } from '../charts/categoryFormat';
import { isSnapshotLoading, publicDatasetCount } from '../api/queries';
import { useMemo, useState, type ReactNode } from 'react';
import {
  Activity,
  BarChart3,
  Clock3,
  Compass,
  Gauge as GaugeIcon,
  Globe2,
  Layers3,
  MapPin,
  Plane,
  Radio,
  ShieldCheck,
  Wind,
} from 'lucide-react';
import { useReducedMotion } from 'motion/react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Scatter,
  ScatterChart,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useDashboardSnapshot } from '../api/queries';
import {
  chartAxisProps,
  chartGridProps,
  chartPageAccentProps,
  chartTooltipProps,
} from '../charts/theme';
import { formatAxisTick } from '../charts/format';
import { getChartAnimation } from '../charts/animations';
import { ChartCard } from '../components/charts/ChartCard';
import { ChartLegend } from '../components/charts/ChartLegend';
import { ChartTooltip } from '../components/charts/ChartTooltip';
import { ResponsiveChart } from '../components/charts/ResponsiveChart';
import { Gauge } from '../components/analytics/Gauge';
import { KPICard } from '../components/analytics/KPICard';
import { StaggeredGrid, StaggerItem } from '../components/motion/AnimationPrimitives';
import { DataTable, type DataTableColumn } from '../components/ui/DataTable';
import { DataUnavailable } from '../components/ui/DataUnavailable';
import { ErrorState } from '../components/ui/ErrorState';
import { Select } from '../components/ui/Select';
import { SectionHeader } from '../components/ui/SectionHeader';
import { StatusNotice } from '../components/ui/StatusNotice';
import { PageFrame } from '../components/layout/PageFrame';
import { formatNumber } from '../lib/format';
import { formatSnapshotTimestamp } from '../lib/snapshotFormat';
import type {
  AirportRoute,
  DashboardSnapshot,
  DailyTrafficRecord,
  DistributionRecord,
  HourlyTrafficRecord,
  RegionalTrafficRecord,
  RegionDirectoryRecord,
  SnapshotRow,
  SpeedDistributionRecord,
} from '../types/api';
import type { PageRoute } from '../config/routes';

type SnapshotQuery = ReturnType<typeof useDashboardSnapshot>;
type PeriodChoice = '7' | '30' | 'all';

const numberFormatter = (value: number) =>
  formatNumber(value, { maximumFractionDigits: 1 });

function isNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

function numericValue(row: SnapshotRow | undefined, field: string): number | null {
  const value = row?.[field];
  return isNumber(value) ? value : null;
}

function displayRegion(
  regionId: string,
  directory: readonly RegionDirectoryRecord[],
): string {
  const region = directory.find((item) => item.region_id === regionId);
  return region?.region_name ?? regionId;
}

function availableRegions(directory: readonly RegionDirectoryRecord[]) {
  return directory.map((region) => ({
    value: region.region_id,
    label: [region.region_name, region.city, region.country_code]
      .filter(Boolean)
      .join(' · '),
  }));
}

function datesIn(rows: readonly SnapshotRow[], field: string): string[] {
  return [...new Set(
    rows.flatMap((row) => {
      const value = row[field];
      if (typeof value !== 'string' || !Number.isFinite(Date.parse(value))) {
        return [];
      }
      return [value.slice(0, 10)];
    }),
  )].sort();
}

function keepRecentDates<T extends SnapshotRow>(
  rows: readonly T[],
  field: string,
  period: PeriodChoice,
): T[] {
  if (period === 'all') return [...rows];
  const dates = datesIn(rows, field);
  const limit = Number(period);
  const allowed = new Set(dates.slice(-limit));
  return rows.filter((row) => {
    const value = row[field];
    return typeof value === 'string' && allowed.has(value.slice(0, 10));
  });
}

function formatDay(value: string): string {
  const date = new Date(`${value.slice(0, 10)}T00:00:00Z`);
  return Number.isFinite(date.getTime())
    ? new Intl.DateTimeFormat('en', {
        month: 'short',
        day: 'numeric',
        timeZone: 'UTC',
      }).format(date)
    : value;
}

function formatHour(value: number): string {
  return `${String(value).padStart(2, '0')}:00`;
}

function SnapshotNotice({ query }: { query: SnapshotQuery }) {
  if (isSnapshotLoading(query) || query.data) return null;
  const notReady = Boolean(
    query.error &&
    typeof query.error === 'object' &&
    'code' in query.error &&
    query.error.code === 'DASHBOARD_NOT_READY',
  );

  return (
    <div className="dashboard-availability">
      {notReady ? (
        <DataUnavailable
          description="The API reports that no dashboard snapshot is available. This response does not establish the deployed publication configuration."
          title="Snapshot not yet published"
        />
      ) : (
        <ErrorState
          description="The analytical layout remains available. Check the API connection and retry the shared snapshot request."
          onRetry={() => void query.refetch()}
          title="Dashboard data unavailable"
        />
      )}
      {notReady && (
        <button
          className="button button--secondary dashboard-availability__retry"
          onClick={() => void query.refetch()}
          type="button"
        >
          Retry snapshot
        </button>
      )}
    </div>
  );
}

interface AnalyticalChartProps {
  query: SnapshotQuery;
  title: string;
  description: string;
  rowCount: number;
  keepEmptyContent?: boolean;
  children: ReactNode;
}

function AnalyticalChart({
  children,
  description,
  keepEmptyContent = false,
  query,
  rowCount,
  title,
}: AnalyticalChartProps) {
  return (
    <ChartCard
      description={description}
      state={
        isSnapshotLoading(query)
          ? 'loading'
          : query.data && rowCount === 0 && !keepEmptyContent
            ? 'empty'
            : 'ready'
      }
      title={title}
    >
      {query.data ? (
        children
      ) : (
        <DataUnavailable
          description="This visualization will populate from the next published dashboard snapshot."
          title="Published data unavailable"
        />
      )}
    </ChartCard>
  );
}

function ScopeNote({
  isPending,
  snapshot,
}: {
  isPending: boolean;
  snapshot: DashboardSnapshot | undefined;
}) {
  return (
    <StatusNotice title="Measurement scope">
      {snapshot
        ? `Sampled regional traffic only — generated ${formatSnapshotTimestamp(snapshot.generated_at)}. Observed counts are not global totals.`
        : isPending
          ? 'Loading the shared dashboard snapshot. Metrics remain unavailable until published data is confirmed.'
          : 'No public snapshot is available. Metrics are shown as unavailable rather than estimated or filled with zero.'}
    </StatusNotice>
  );
}

function DashboardKpis({
  query,
  items,
}: {
  query: SnapshotQuery;
  items: Array<{
    title: string;
    value: number | null;
    unit?: string;
    icon: typeof Plane;
    formatter?: (value: number) => string;
    comparisonLabel?: string;
    sparkline?: readonly number[];
  }>;
}) {
  return (
    <StaggeredGrid className="kpi-grid dashboard-kpis" label="Dashboard key metrics">
      {items.map((item) => (
        <StaggerItem key={item.title}>
          <KPICard
            comparisonLabel={item.comparisonLabel}
            formatter={item.formatter}
            icon={item.icon}
            loading={isSnapshotLoading(query)}
            sparkline={item.sparkline}
            title={item.title}
            unit={item.unit}
            value={item.value}
          />
        </StaggerItem>
      ))}
    </StaggeredGrid>
  );
}

function DashboardFrame({
  page,
  query,
  children,
}: {
  page: PageRoute;
  query: SnapshotQuery;
  children: ReactNode;
}) {
  return (
    <PageFrame page={page}>
      <div className="dashboard-stack">
        <SnapshotNotice query={query} />
        <ScopeNote isPending={isSnapshotLoading(query)} snapshot={query.data} />
        {children}
      </div>
    </PageFrame>
  );
}

function latestRegionalRows(
  rows: readonly RegionalTrafficRecord[],
): RegionalTrafficRecord[] {
  const latest = new Map<string, RegionalTrafficRecord>();
  for (const row of rows) {
    const previous = latest.get(row.region_id);
    if (!previous || Date.parse(row.snapshot_at) > Date.parse(previous.snapshot_at)) {
      latest.set(row.region_id, row);
    }
  }
  return [...latest.values()].sort(
    (left, right) => right.aircraft_observations - left.aircraft_observations,
  );
}

function groupByRegion(
  rows: readonly RegionalTrafficRecord[],
  directory: readonly RegionDirectoryRecord[],
): Array<{
  region_id: string;
  region_name: string;
  aircraft_observations: number;
  airborne_observations: number;
  ground_aircraft_observations: number;
}> {
  const grouped = new Map<string, {
    aircraft_observations: number;
    airborne_observations: number;
    ground_aircraft_observations: number;
  }>();
  for (const row of rows) {
    const current = grouped.get(row.region_id) ?? {
      aircraft_observations: 0,
      airborne_observations: 0,
      ground_aircraft_observations: 0,
    };
    current.aircraft_observations += row.aircraft_observations;
    current.airborne_observations += row.airborne_observations;
    current.ground_aircraft_observations += row.ground_aircraft_observations;
    grouped.set(row.region_id, current);
  }
  return [...grouped.entries()]
    .map(([region_id, metrics]) => ({
      region_id,
      region_name: displayRegion(region_id, directory),
      ...metrics,
    }))
    .sort((left, right) => right.aircraft_observations - left.aircraft_observations);
}

function dailyTrend(
  rows: readonly DailyTrafficRecord[],
  regionId = 'all',
): Array<{ date: string; observations: number }> {
  const selected = rows.filter(
    (row) => regionId === 'all' || row.region_id === regionId,
  );
  const totals = new Map<string, number>();
  for (const row of selected) {
    totals.set(
      row.traffic_date,
      (totals.get(row.traffic_date) ?? 0) + row.aircraft_observations,
    );
  }
  return [...totals.entries()]
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([date, observations]) => ({ date, observations }));
}

function hourlyTrend(
  rows: readonly HourlyTrafficRecord[],
  regionId = 'all',
): Array<{ hour: number; observations: number }> {
  const selected = rows.filter(
    (row) => regionId === 'all' || row.region_id === regionId,
  );
  const totals = new Map<number, number>();
  for (const row of selected) {
    const timestamp = Date.parse(row.traffic_hour);
    if (!Number.isFinite(timestamp)) continue;
    const hour = new Date(timestamp).getUTCHours();
    totals.set(hour, (totals.get(hour) ?? 0) + row.aircraft_observations);
  }
  return [...totals.entries()]
    .sort(([left], [right]) => left - right)
    .map(([hour, observations]) => ({ hour, observations }));
}

function GlobalOverview({ page }: { page: PageRoute }) {
  const query = useDashboardSnapshot();
  const reducedMotion = Boolean(useReducedMotion());
  const data = query.data?.data;
  const metrics = data?.overview.metrics;
  const daily = useMemo(
    () => dailyTrend(data?.traffic.daily ?? []),
    [data?.traffic.daily],
  );
  const regional = useMemo(
    () => latestRegionalRows(data?.traffic.regional ?? []).map((row) => ({
      region_id: row.region_id,
      region: displayRegion(row.region_id, data?.regions.directory ?? []),
      observations: row.aircraft_observations,
    })),
    [data?.regions.directory, data?.traffic.regional],
  );
  const routes = data?.radar.routes.slice(0, 10) ?? [];
  const routeColumns: DataTableColumn<AirportRoute>[] = [
    {
      key: 'route',
      header: 'Resolved airport connection',
      render: (row) => (
        <span className="route-code" title={`${row.departure_airport_name ?? row.departure_code} → ${row.arrival_airport_name ?? row.arrival_code}`}
          aria-label={`${row.departure_code} to ${row.arrival_code}: ${row.departure_airport_name ?? row.departure_code} to ${row.arrival_airport_name ?? row.arrival_code}`}>
          {row.departure_code} <span aria-hidden="true">→</span> {row.arrival_code}
        </span>
      ),
    },
    {
      key: 'observations',
      header: 'Sampled flight observations',
      align: 'end',
      render: (row) => formatNumber(row.sampled_flight_observations),
    },
    {
      key: 'aircraft',
      header: 'Unique observed aircraft',
      align: 'end',
      render: (row) => formatNumber(row.unique_aircraft),
    },
  ];
  const network = data?.overview.network[0];
  const coverage = data?.overview.coverage;

  return (
    <DashboardFrame page={page} query={query}>
      <DashboardKpis
        query={query}
        items={[
          {
            title: 'Observed aircraft',
            value: metrics?.aircraft_observed ?? null,
            unit: 'latest observed',
            icon: Plane,
            comparisonLabel: 'Not catalog totals',
          },
          {
            title: 'Airborne aircraft',
            value: metrics?.airborne ?? null,
            unit: 'latest observed',
            icon: Activity,
          },
          {
            title: 'Grounded aircraft',
            value: metrics?.grounded ?? null,
            unit: 'latest observed',
            icon: Layers3,
          },
          {
            title: 'Monitored regions',
            value: numericValue(coverage, 'monitored_regions'),
            unit: 'airport-centered',
            icon: MapPin,
          },
          {
            title: 'Average ground speed',
            value: metrics?.avg_ground_speed_knots ?? null,
            unit: 'knots',
            icon: GaugeIcon,
            formatter: numberFormatter,
          },
          {
            title: 'Average airborne altitude',
            value: metrics?.avg_airborne_altitude_ft ?? null,
            unit: 'feet',
            icon: Compass,
            formatter: numberFormatter,
          },
        ]}
      />

      <AnalyticalGrid columns={2}>
        <AnalyticalChart
          description="Latest per-aircraft status within the sampled regional observation scope."
          query={query}
          rowCount={metrics?.aircraft_observed ?? 0}
          keepEmptyContent
          title="Aircraft status"
        >
          <AircraftStatusDonut metrics={metrics} />
        </AnalyticalChart>

        <AnalyticalChart
          description="Latest published regional traffic rows; these are airport-centered monitored areas, not country or continental totals."
          query={query}
          rowCount={regional.length}
          title="Regional traffic comparison"
        >
          <CategoryBarChart label="Latest regional aircraft observations" unit="aircraft observations"
            rows={regional.map((row) => ({ ...row, ...regionCategory(row.region_id, data?.regions.directory ?? [], data?.radar.airports ?? []) }))}
            series={[{ key: 'observations', name: 'Aircraft observations' }]} stacked={false} />
        </AnalyticalChart>

        <AnalyticalChart
          description="Daily aircraft observations aggregated across the regions represented in this snapshot; missing dates are not interpolated."
          query={query}
          rowCount={daily.length}
          title="Historical traffic observations"
        >
          <ResponsiveChart height={300} label="Daily sampled aircraft observation trend">
            <ComposedChart accessibilityLayer data={daily} margin={{ left: 8, right: 16 }}>
              <CartesianGrid {...chartGridProps} />
              <XAxis
                {...chartAxisProps}
                dataKey="date"
                tickFormatter={formatDay}
              />
              <YAxis
                {...chartAxisProps}
                tickFormatter={(value: number) => formatAxisTick(value)}
              />
              <RechartsTooltip
                content={<ChartTooltip unit="aircraft observations" />}
                {...chartTooltipProps}
              />
              <Area
                dataKey="observations"
                fill="var(--page-accent)"
                fillOpacity={0.14}
                name="Aircraft observations"
                type="monotone"
                {...getChartAnimation('area', reducedMotion)}
                {...chartPageAccentProps}
              />
            </ComposedChart>
          </ResponsiveChart>
          <ChartLegend items={[{ label: 'Daily aircraft observations' }]} />
        </AnalyticalChart>

        <AnalyticalChart
          description="Latest observed positions from the sampled, monitored-area feed. This lightweight coordinate view has no basemap; advanced geographic mapping is reserved for Step 36."
          query={query}
          rowCount={data?.radar.positions.length ?? 0}
          keepEmptyContent
          title="Geographic overview"
        >
          <PositionMap positions={data?.radar.positions ?? []} />
        </AnalyticalChart>

        <section className="dashboard-panel card">
          <SectionHeader
            description="Catalog coverage is distinct from aircraft observations."
            title="Coverage and network statistics"
          />
          {coverage ? (
            <div className="stat-list">
              <div><span>Aircraft catalog records</span><strong>{formatNumber(coverage.aircraft_directory_total)}</strong></div>
              <div><span>Major airport catalog records</span><strong>{formatNumber(coverage.published_airports)}</strong></div>
              <div><span>Resolved airport connections</span><strong>{formatNumber(coverage.resolved_route_total)}</strong></div>
              <div><span>Published trajectory points</span><strong>{formatNumber(coverage.published_trajectory_points)}</strong></div>
            </div>
          ) : (
            <DataUnavailable title="Coverage unavailable" />
          )}
          {network ? (
            <div className="network-summary">
              <SectionHeader
                description={`Published receiver-network row · ${network.provider}`}
                level={3}
                title="Network observation"
              />
              <div className="stat-list">
                <div><span>Network aircraft count</span><strong>{formatNumber(network.aircraft_count)}</strong></div>
                <div><span>BEAST messages</span><strong>{formatNumber(network.beast_count)}</strong></div>
                <div><span>MLAT messages</span><strong>{formatNumber(network.mlat_count)}</strong></div>
                <div><span>Recorded at</span><strong>{formatSnapshotTimestamp(network.snapshot_at)}</strong></div>
              </div>
            </div>
          ) : (
            <DataUnavailable description="No receiver-network statistics were included in this snapshot." title="Network statistics unavailable" />
          )}
        </section>

        <section className="dashboard-panel card">
          <SectionHeader
            description="Publication evidence included with this exact snapshot."
            title="Snapshot pipeline health"
          />
          {data ? (
            <>
              <div className="pipeline-health">
                <span className="pipeline-health__status">
                  <ShieldCheck aria-hidden="true" size={18} />
                  {data.pipeline.gold_status}
                </span>
                <span>Execution {data.pipeline.execution_id}</span>
              </div>
              <div className="stat-list">
                <div><span>Validation checks passed</span><strong>{formatNumber(data.pipeline.checks_passed)}</strong></div>
                <div><span>Validation checks failed</span><strong>{formatNumber(data.pipeline.checks_failed)}</strong></div>
                <div><span>Gold tables validated</span><strong>{formatNumber(data.pipeline.tables_validated)}</strong></div>
                <div><span>Snapshot generated</span><strong>{formatSnapshotTimestamp(query.data?.generated_at ?? null)}</strong></div>
              </div>
            </>
          ) : (
            <DataUnavailable description="Pipeline publication metadata will appear with a valid snapshot." />
          )}
        </section>
      </AnalyticalGrid>

      <section className="dashboard-panel card">
        <SectionHeader
          description="Resolved airport connections ranked by sampled flight observations. This is not a per-aircraft journey or a schedule."
          title="Observed route rankings"
        />
        {data ? (
          <DataTable
            caption="Observed airport connection rankings"
            columns={routeColumns}
            emptyMessage="No resolved airport connections were published."
            getRowKey={(row) => `${row.departure_code}-${row.arrival_code}-${row.code_system ?? ''}`}
            rows={routes}
          />
        ) : (
          <DataUnavailable title="Route rankings unavailable" />
        )}
      </section>
    </DashboardFrame>
  );
}

function PositionMap({
  positions,
}: {
  positions: DashboardSnapshot['data']['radar']['positions'];
}) {
  if (positions.length === 0) {
    return (
      <div className="coordinate-map coordinate-map--empty">
        <DataUnavailable description="Latest observed aircraft coordinates will appear here when positions are published." title="Position data unavailable" />
        <span>GEOGRAPHIC MAP AREA · STEP 36</span>
      </div>
    );
  }

  return (
    <figure className="coordinate-map">
      <svg
        aria-label={`Coordinate overview with ${formatNumber(positions.length)} latest observed aircraft positions`}
        preserveAspectRatio="xMidYMid meet"
        role="img"
        viewBox="0 0 1000 500"
      >
        <rect fill="var(--color-titanium-mist)" height="500" rx="8" width="1000" />
        {[1, 2, 3].map((line) => (
          <g key={line}>
            <line
              stroke="#d7dcda"
              strokeDasharray="4 7"
              x1="30"
              x2="970"
              y1={line * 125}
              y2={line * 125}
            />
            <line
              stroke="#d7dcda"
              strokeDasharray="4 7"
              x1={line * 250}
              x2={line * 250}
              y1="24"
              y2="476"
            />
          </g>
        ))}
        {positions.map((position) => (
          <circle
            cx={30 + ((position.longitude + 180) / 360) * 940}
            cy={24 + ((90 - position.latitude) / 180) * 452}
            fill="var(--page-accent)"
            fillOpacity="0.78"
            key={`${position.icao24}-${position.observed_at}`}
            r="3.2"
          >
            <title>
              {`${position.icao24} · ${position.region_id ?? 'region unavailable'} · ${position.observed_at}`}
            </title>
          </circle>
        ))}
      </svg>
      <figcaption>
        Latest observed aircraft coordinates · {formatNumber(positions.length)} positions ·
        no basemap or inferred routes
      </figcaption>
    </figure>
  );
}

function TrafficAnalytics({ page }: { page: PageRoute }) {
  const query = useDashboardSnapshot();
  const reducedMotion = Boolean(useReducedMotion());
  const data = query.data?.data;
  const [period, setPeriod] = useState<PeriodChoice>('30');
  const [regionId, setRegionId] = useState('all');
  const dailyRows = useMemo(
    () => keepRecentDates(data?.traffic.daily ?? [], 'traffic_date', period),
    [data?.traffic.daily, period],
  );
  const hourlyRows = useMemo(
    () => keepRecentDates(data?.traffic.hourly ?? [], 'traffic_hour', period),
    [data?.traffic.hourly, period],
  );
  const regionalRows = useMemo(
    () => keepRecentDates(data?.traffic.regional ?? [], 'snapshot_at', period),
    [data?.traffic.regional, period],
  );
  const daily = useMemo(
    () => dailyTrend(dailyRows, regionId),
    [dailyRows, regionId],
  );
  const hourly = useMemo(
    () => hourlyTrend(hourlyRows, regionId),
    [hourlyRows, regionId],
  );
  const regional = useMemo(
    () => groupByRegion(
      regionId === 'all'
        ? regionalRows
        : regionalRows.filter((row) => row.region_id === regionId),
      data?.regions.directory ?? [],
    ),
    [data?.regions.directory, regionalRows, regionId],
  );
  const dailyTotal = daily.at(-1)?.observations ?? null;
  const latestDailyDate = daily.at(-1)?.date;
  const peakHour = hourly.reduce<(typeof hourly)[number] | null>(
    (peak, row) => !peak || row.observations > peak.observations ? row : peak,
    null,
  );
  const regionOptions = [
    { value: 'all', label: 'All monitored regions' },
    ...availableRegions(data?.regions.directory ?? []),
  ];
  const filterActions = (
    <div className="dashboard-filters" aria-label="Traffic data filters">
      <Select
        label="Available-date window"
        onChange={(event) => setPeriod(event.currentTarget.value as PeriodChoice)}
        options={[
          { value: '7', label: 'Latest 7 available dates' },
          { value: '30', label: 'Latest 30 available dates' },
          { value: 'all', label: 'All available dates' },
        ]}
        value={period}
      />
      <Select
        label="Monitored region"
        onChange={(event) => setRegionId(event.currentTarget.value)}
        options={regionOptions}
        value={regionId}
      />
    </div>
  );
  const hourlyMax = hourly.reduce(
    (peak, row) => Math.max(peak, row.observations),
    -1,
  );
  const peakHourText = peakHour ? formatHour(peakHour.hour) : 'Unavailable';

  return (
    <DashboardFrame page={page} query={query}>
      <div className="dashboard-section-heading">
        <SectionHeader
          description="Filters use only dates and airport-centered monitored regions present in this snapshot. Missing dates are not filled."
          title="Traffic analysis controls"
        />
        {filterActions}
      </div>
      <DashboardKpis
        query={query}
        items={[
          {
            title: 'Latest daily aircraft observations',
            value: dailyTotal,
            unit: latestDailyDate ? formatDay(latestDailyDate) : 'available data',
            icon: BarChart3,
            comparisonLabel: 'Regional observations summed for that date',
            sparkline: daily.map((row) => row.observations),
          },
          {
            title: 'Available daily periods',
            value: publicDatasetCount(query.data, 'positions', daily.length),
            unit: 'observed dates',
            icon: Clock3,
          },
          {
            title: 'Peak hourly observations',
            value: peakHour?.observations ?? null,
            unit: peakHourText === 'Unavailable' ? undefined : `at ${peakHourText} UTC`,
            icon: Activity,
          },
          {
            title: 'Regional comparisons',
            value: publicDatasetCount(query.data, 'positions', regional.length),
            unit: 'regions with observations',
            icon: MapPin,
          },
        ]}
      />
      <AnalyticalGrid columns={2}>
        <AnalyticalChart
          description="Aircraft observations by available date; each date sums the publisher's regional daily rows."
          query={query}
          rowCount={daily.length}
          title="Daily traffic trends"
        >
          <ResponsiveChart height={300} label="Daily aircraft observation trend chart">
            <AreaChart accessibilityLayer data={daily} margin={{ left: 8, right: 16 }}>
              <CartesianGrid {...chartGridProps} />
              <XAxis dataKey="date" tickFormatter={formatDay} {...chartAxisProps} />
              <YAxis tickFormatter={(value: number) => formatAxisTick(value)} {...chartAxisProps} />
              <RechartsTooltip
                content={<ChartTooltip unit="aircraft observations" />}
                {...chartTooltipProps}
              />
              <Area
                dataKey="observations"
                fill="var(--page-accent)"
                fillOpacity={0.15}
                name="Aircraft observations"
                type="monotone"
                {...getChartAnimation('area', reducedMotion)}
                {...chartPageAccentProps}
              />
            </AreaChart>
          </ResponsiveChart>
          <ChartLegend items={[{ label: 'Aircraft observations' }]} />
        </AnalyticalChart>

        <AnalyticalChart
          description="Hourly aircraft observations grouped by UTC hour using only timestamps present in the selected window."
          query={query}
          rowCount={hourly.length}
          title="Hourly traffic pattern"
        >
          <ResponsiveChart height={300} label="Hourly aircraft observation pattern">
            <BarChart accessibilityLayer data={hourly} margin={{ left: 8, right: 16 }}>
              <CartesianGrid {...chartGridProps} />
              <XAxis
                dataKey="hour"
                tickFormatter={(value: number) => formatHour(value)}
                {...chartAxisProps}
              />
              <YAxis tickFormatter={(value: number) => formatAxisTick(value)} {...chartAxisProps} />
              <RechartsTooltip
                content={<ChartTooltip unit="aircraft observations" formatter={(value) =>
                  typeof value === 'number' ? `${formatNumber(value)} observations` : value
                } />}
                {...chartTooltipProps}
              />
              <Bar
                dataKey="observations"
                fill="var(--page-accent)"
                name="Aircraft observations"
                {...getChartAnimation('bar', reducedMotion)}
                radius={[3, 3, 0, 0]}
              />
            </BarChart>
          </ResponsiveChart>
          <ChartLegend items={[{ label: 'Aircraft observations per UTC hour' }]} />
        </AnalyticalChart>

        <AnalyticalChart
          description="The selected window aggregates observed aircraft observation counts across available regional snapshots; it is not unique-flight traffic."
          query={query}
          rowCount={regional.length}
          title="Regional traffic comparison"
        >
          <CategoryBarChart label="Regional observed aircraft comparisons" unit="aircraft observations"
            rows={regional.map((row) => ({ ...row, ...regionCategory(row.region_id, data?.regions.directory ?? [], data?.radar.airports ?? []) }))}
            series={[{ key: 'aircraft_observations', name: 'Aircraft observations' }]} stacked={false} />
        </AnalyticalChart>

        <AnalyticalChart
          description={`Airborne and ground-aircraft observation totals grouped within the selected region and available dates. Peak observed UTC hour: ${peakHourText}.`}
          query={query}
          rowCount={regional.length}
          title="Observed airborne and grounded distributions"
        >
          <CategoryBarChart label="Regional airborne and grounded observation groups" unit="aircraft observations"
            rows={regional.map((row) => ({ ...row, ...regionCategory(row.region_id, data?.regions.directory ?? [], data?.radar.airports ?? []) }))}
            series={[{ key: 'airborne_observations', name: 'Airborne observations', color: AIRCRAFT_STATUS_COLORS.airborne }, { key: 'ground_aircraft_observations', name: 'Ground-aircraft observations', color: AIRCRAFT_STATUS_COLORS.grounded }]} stacked={true} />
          <ChartLegend
            items={[
              { color: AIRCRAFT_STATUS_COLORS.airborne, label: 'Airborne observations' },
              { color: AIRCRAFT_STATUS_COLORS.grounded, label: 'Ground-aircraft observations' },
            ]}
          />
        </AnalyticalChart>
      </AnalyticalGrid>
      <StatusNotice title="Historical comparison limits">
        This snapshot contains sampled regional daily and hourly observations, not successive published snapshot history. Comparisons describe only the dates and regions included above; they do not imply growth or missing periods.
      </StatusNotice>
      <p className="sr-only" aria-live="polite">
        {hourlyMax >= 0 ? `Highest hourly count in the current selection: ${formatNumber(hourlyMax)} observations.` : 'No hourly observations are available for this selection.'}
      </p>
    </DashboardFrame>
  );
}

function RegionalIntelligence({ page }: { page: PageRoute }) {
  const query = useDashboardSnapshot();
  const data = query.data?.data;
  const [regionId, setRegionId] = useState('all');
  const directory = data?.regions.directory ?? [];
  const latest = latestRegionalRows(data?.traffic.regional ?? []);
  const regionOptions = [
    { value: 'all', label: 'All monitored regions' },
    ...availableRegions(directory),
  ];
  const selectedRegion =
    regionId === 'all' ? null : directory.find((region) => region.region_id === regionId) ?? null;
  const selectedRows =
    regionId === 'all'
      ? latest
      : latest.filter((row) => row.region_id === regionId);
  const airports = data?.radar.airports ?? [];
  const countryCounts = new Map<string, number>();
  for (const airport of airports) {
    if (airport.country_code) {
      countryCounts.set(
        airport.country_code,
        (countryCounts.get(airport.country_code) ?? 0) + 1,
      );
    }
  }
  const airportCountryRows = [...countryCounts.entries()]
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([country_code, airport_count]) => ({ country_code, airport_count }));
  const airportCountryColumns: DataTableColumn<{
    country_code: string;
    airport_count: number;
  }>[] = [
    { key: 'country', header: 'Country code', render: (row) => row.country_code },
    {
      key: 'airports',
      header: 'Published major airports',
      align: 'end',
      render: (row) => formatNumber(row.airport_count),
    },
  ];
  const regionColumns: DataTableColumn<{
    region_id: string;
    aircraft_observations: number;
    unique_aircraft: number;
    airborne_observations: number;
    ground_aircraft_observations: number;
  }>[] = [
    {
      key: 'region',
      header: 'Monitored region',
      render: (row) => displayRegion(row.region_id, directory),
    },
    {
      key: 'observations',
      header: 'Aircraft observations',
      align: 'end',
      render: (row) => formatNumber(row.aircraft_observations),
    },
    {
      key: 'unique',
      header: 'Unique aircraft',
      align: 'end',
      render: (row) => formatNumber(row.unique_aircraft),
    },
    {
      key: 'airborne',
      header: 'Airborne observations',
      align: 'end',
      render: (row) => formatNumber(row.airborne_observations),
    },
    {
      key: 'ground',
      header: 'Ground-aircraft observations',
      align: 'end',
      render: (row) => formatNumber(row.ground_aircraft_observations),
    },
  ];
  const rankingRows = selectedRows.map((row) => ({
    region_id: row.region_id,
    aircraft_observations: row.aircraft_observations,
    unique_aircraft: row.unique_aircraft,
    airborne_observations: row.airborne_observations,
    ground_aircraft_observations: row.ground_aircraft_observations,
  }));
  const regionChartRows = selectedRows.map((row) => ({
    region_id: row.region_id,
    region: displayRegion(row.region_id, directory),
    aircraft_observations: row.aircraft_observations,
  }));
  const regionCoverage = numericValue(data?.overview.coverage, 'monitored_regions');
  const continentCount = new Set(
    directory.flatMap((region) => region.continent ? [region.continent] : []),
  ).size;

  return (
    <DashboardFrame page={page} query={query}>
      <div className="dashboard-section-heading">
        <SectionHeader
          description="Each monitored region represents an airport-centered coverage area. It is not a country, continent, or global footprint."
          title="Monitored region directory"
        />
        <Select
          label="Region drill-down"
          onChange={(event) => setRegionId(event.currentTarget.value)}
          options={regionOptions}
          value={regionId}
        />
      </div>
      <DashboardKpis
        query={query}
        items={[
          {
            title: 'Monitored regions',
            value: regionCoverage,
            unit: 'airport-centered',
            icon: MapPin,
          },
          {
            title: 'Regions with latest observations',
            value: publicDatasetCount(query.data, 'positions', latest.length),
            unit: 'regions',
            icon: Activity,
          },
          {
            title: 'Published major airports',
            value: data?.overview.coverage.published_airports ?? null,
            unit: 'airport catalog',
            icon: Compass,
          },
          {
            title: 'Continents represented',
            value: publicDatasetCount(query.data, 'airports', continentCount),
            unit: 'directory context only',
            icon: Globe2,
          },
        ]}
      />
      {selectedRegion && (
        <section className="dashboard-panel card region-detail" aria-label="Selected region geographic context">
          <SectionHeader
            description="Directory context is not inferred from aircraft observations."
            title={selectedRegion.region_name}
          />
          <dl className="region-context">
            <div><dt>Region ID</dt><dd>{selectedRegion.region_id}</dd></div>
            <div><dt>City</dt><dd>{selectedRegion.city ?? 'Unavailable'}</dd></div>
            <div><dt>Country code</dt><dd>{selectedRegion.country_code ?? 'Unavailable'}</dd></div>
            <div><dt>Continent</dt><dd>{selectedRegion.continent ?? 'Unavailable'}</dd></div>
            <div><dt>Directory status</dt><dd>{selectedRegion.is_monitored ? 'Monitored' : 'Not monitored'}</dd></div>
            <div><dt>Center coordinates</dt><dd>{formatNumber(selectedRegion.center_latitude, { maximumFractionDigits: 3 })}, {formatNumber(selectedRegion.center_longitude, { maximumFractionDigits: 3 })}</dd></div>
          </dl>
        </section>
      )}
      <AnalyticalGrid columns={2}>
        <AnalyticalChart
          description="Latest available regional traffic observation rows; no unreported region values are estimated."
          query={query}
          rowCount={regionChartRows.length}
          title="Latest region rankings"
        >
          <CategoryBarChart label="Latest regional aircraft observation ranking" unit="aircraft observations"
            rows={regionChartRows.map((row) => ({ ...row, ...regionCategory(row.region_id, data?.regions.directory ?? [], data?.radar.airports ?? []) }))}
            series={[{ key: 'aircraft_observations', name: 'Aircraft observations' }]} stacked={false} />
        </AnalyticalChart>

        <AnalyticalChart
          description="Airport and country coverage comes from the published major-airport catalog subset only."
          query={query}
          rowCount={airports.length}
          keepEmptyContent
          title="Airport and country coverage"
        >
          {data ? (
            <>
              <div className="stat-list stat-list--compact">
                <div><span>Major airports in snapshot</span><strong>{formatNumber(airports.length)}</strong></div>
                <div><span>Countries represented</span><strong>{formatNumber(airportCountryRows.length)}</strong></div>
              </div>
              <DataTable
                caption="Major airports by country code"
                columns={airportCountryColumns}
                emptyMessage="No airport-country records were published."
                getRowKey={(row) => row.country_code}
                rows={airportCountryRows}
              />
            </>
          ) : (
            <DataUnavailable title="Airport coverage unavailable" />
          )}
        </AnalyticalChart>
      </AnalyticalGrid>
      <section className="dashboard-panel card">
        <SectionHeader
          description="Latest traffic rows by monitored region. These are regional observations, not per-aircraft routes."
          title="Regional aircraft observations"
        />
        {data ? (
          <DataTable
            caption="Aircraft observation rankings by monitored region"
            columns={regionColumns}
            emptyMessage="No regional traffic observations were published."
            getRowKey={(row) => row.region_id}
            rows={rankingRows}
          />
        ) : (
          <DataUnavailable title="Regional rankings unavailable" />
        )}
      </section>
      {data && directory.length > 0 && (
        <StatusNotice title="Geographic coverage context">
          Directory centers, cities, country codes, and continents describe the configured monitored areas. Aircraft observations are not attributed to countries or continents, and no per-aircraft route is inferred from regional data.
        </StatusNotice>
      )}
    </DashboardFrame>
  );
}

function groupDistributions<T extends DistributionRecord | SpeedDistributionRecord>(
  rows: readonly T[],
  labelField: 'altitude_band' | 'speed_band',
): Array<{ band: string; observations: number }> {
  return rows
    .map((row) => ({
      band: String(row[labelField]),
      observations: row.observation_count,
    }))
    .sort((left, right) => compareDistributionBands(left.band, right.band, labelField === 'altitude_band' ? 'altitude' : 'speed'));
}

function OperationalIntelligence({ page }: { page: PageRoute }) {
  const query = useDashboardSnapshot();
  const reducedMotion = Boolean(useReducedMotion());
  const data = query.data?.data;
  const [regionId, setRegionId] = useState('all');
  const regions = data?.regions.directory ?? [];
  const altitude = groupDistributions(data?.operations.altitude_distribution ?? [], 'altitude_band');
  const speed = groupDistributions(data?.operations.speed_distribution ?? [], 'speed_band');
  const movement = data?.operations.vertical_movement ?? [];
  const atmospheres = (data?.operations.atmospheric_conditions ?? [])
    .filter((row) => regionId === 'all' || row.region_id === regionId);
  const positions = (data?.radar.positions ?? [])
    .filter((position) =>
      (regionId === 'all' || position.region_id === regionId) &&
      position.altitude_ft !== null &&
      position.ground_speed_knots !== null,
    )
    .map((position) => ({
      altitude_ft: position.altitude_ft,
      ground_speed_knots: position.ground_speed_knots,
      icao24: position.icao24,
    }));
  const regionOptions = [
    { value: 'all', label: 'All available regions' },
    ...availableRegions(regions),
  ];
  const movementColumns: DataTableColumn<{
    movement: string;
    aircraft_count: number;
  }>[] = [
    { key: 'movement', header: 'Publisher category', render: (row) => displayCategory(row.movement) },
    {
      key: 'aircraft',
      header: 'Latest observed aircraft',
      align: 'end',
      render: (row) => formatNumber(row.aircraft_count),
    },
  ];
  const atmosphereColumns: DataTableColumn<{
    region_id: string;
    observation_count: number;
    avg_wind_speed_knots: number | null;
    avg_outside_air_temperature: number | null;
    avg_total_air_temperature: number | null;
  }>[] = [
    {
      key: 'region',
      header: 'Region',
      render: (row) => displayRegion(row.region_id, regions),
    },
    {
      key: 'observations',
      header: 'Atmospheric observations',
      align: 'end',
      render: (row) => formatNumber(row.observation_count),
    },
    {
      key: 'wind',
      header: 'Average wind speed',
      align: 'end',
      render: (row) => row.avg_wind_speed_knots === null
        ? 'Unavailable'
        : `${formatNumber(row.avg_wind_speed_knots)} kt`,
    },
    {
      key: 'outside',
      header: 'Outside-air temperature (source units)',
      align: 'end',
      render: (row) => row.avg_outside_air_temperature === null
        ? 'Unavailable'
        : formatNumber(row.avg_outside_air_temperature),
    },
    {
      key: 'total',
      header: 'Total-air temperature (source units)',
      align: 'end',
      render: (row) => row.avg_total_air_temperature === null
        ? 'Unavailable'
        : formatNumber(row.avg_total_air_temperature),
    },
  ];
  const altitudes = data?.overview.metrics.avg_airborne_altitude_ft ?? null;
  const speeds = data?.overview.metrics.avg_ground_speed_knots ?? null;
  const climate = data?.operations.atmospheric_conditions ?? [];
  const threshold = data?.operations.vertical_rate_threshold_fpm;

  return (
    <DashboardFrame page={page} query={query}>
      <div className="dashboard-section-heading">
        <SectionHeader
          description="Distributions and movement use publisher-provided observation categories. The region filter applies only to fields that carry a region dimension."
          title="Operational observation controls"
        />
        <Select
          label="Atmospheric region"
          onChange={(event) => setRegionId(event.currentTarget.value)}
          options={regionOptions}
          value={regionId}
        />
      </div>
      <DashboardKpis
        query={query}
        items={[
          {
            title: 'Average airborne altitude',
            value: altitudes,
            unit: 'feet',
            icon: GaugeIcon,
            formatter: numberFormatter,
          },
          {
            title: 'Average ground speed',
            value: speeds,
            unit: 'knots',
            icon: Wind,
            formatter: numberFormatter,
          },
          {
            title: 'Atmospheric regions',
            value: publicDatasetCount(query.data, 'positions', climate.length),
            unit: 'with published summaries',
            icon: Globe2,
          },
          {
            title: 'Position telemetry pairs',
            value: publicDatasetCount(query.data, 'positions', positions.length),
            unit: 'altitude + speed available',
            icon: Radio,
          },
        ]}
      />
      <AnalyticalGrid columns={3}>
        <AnalyticalChart
          description="Latest published aircraft with a known status."
          query={query}
          rowCount={data ? 1 : 0}
          title="Airborne share"
        >
          <div className="gauge-panel">
            {data ? (
              <Gauge
                label="Airborne share"
                max={100}
                unit="%"
                value={
                  data.overview.metrics.airborne !== null && data.overview.metrics.grounded !== null &&
                  data.overview.metrics.airborne + data.overview.metrics.grounded > 0
                    ? (data.overview.metrics.airborne /
                        (data.overview.metrics.airborne + data.overview.metrics.grounded)) *
                      100
                    : null
                }
              />
            ) : (
              <DataUnavailable title="Airborne share unavailable" />
            )}
          </div>
          <p className="chart-explanation">Airborne share among latest observed aircraft with a known airborne/grounded state.</p>
        </AnalyticalChart>
        <AnalyticalChart
          description="Publisher-binned altitude observations; altitude bands are measured in feet (ft)."
          query={query}
          rowCount={altitude.length}
          title="Altitude distribution"
        >
          <DistributionChart rows={altitude} label="Altitude observation histogram (ft)" categoryUnit="ft" unit="observations" />
        </AnalyticalChart>
        <AnalyticalChart
          description="Publisher-binned ground-speed observations; speed bands are measured in knots (kt)."
          query={query}
          rowCount={speed.length}
          title="Ground speed distribution"
        >
          <DistributionChart rows={speed} label="Ground speed observation histogram (kt)" categoryUnit="kt" unit="observations" />
        </AnalyticalChart>
      </AnalyticalGrid>
      <AnalyticalGrid columns={2}>
        <AnalyticalChart
          description="Latest per-aircraft position pairs with both altitude and ground speed present. This shows observation association, not aircraft performance."
          query={query}
          rowCount={positions.length}
          title="Latest speed and altitude observations"
        >
          <ResponsiveChart height={300} label="Scatter plot of latest observed speed versus altitude">
            <ScatterChart accessibilityLayer margin={{ left: 8, right: 20 }}>
              <CartesianGrid {...chartGridProps} />
              <XAxis
                dataKey="ground_speed_knots"
                name="Ground speed"
                tickFormatter={(value: number) => formatAxisTick(value)}
                type="number"
                unit="knots"
                {...chartAxisProps}
              />
              <YAxis
                dataKey="altitude_ft"
                name="Altitude"
                tickFormatter={(value: number) => formatAxisTick(value)}
                type="number"
                unit="feet"
                {...chartAxisProps}
              />
              <RechartsTooltip
                content={<ChartTooltip />}
                {...chartTooltipProps}
              />
              <Scatter
                data={positions}
                fill="var(--page-accent)"
                name="Latest observed position"
                {...getChartAnimation('scatter', reducedMotion)}
              />
            </ScatterChart>
          </ResponsiveChart>
          <ChartLegend items={[{ label: 'Latest observed aircraft positions' }]} />
        </AnalyticalChart>

        <AnalyticalChart
          description={`Vertical movement is inferred from the publisher's latest-position rule and ±${threshold ?? 'unavailable'} ft/min threshold; it is not a declared flight phase.`}
          query={query}
          rowCount={movement.length}
          title="Vertical movement"
        >
          {data ? (
            <DataTable
              caption="Publisher-inferred vertical movement categories"
              columns={movementColumns}
              emptyMessage="No vertical movement categories were published."
              getRowKey={(row) => row.movement}
              rows={movement}
            />
          ) : (
            <DataUnavailable title="Vertical movement unavailable" />
          )}
        </AnalyticalChart>
      </AnalyticalGrid>
      <section className="dashboard-panel card">
        <SectionHeader
          description="Publisher-provided regional atmospheric summaries. Temperature values are displayed in source units because the snapshot contract does not declare a conversion scale."
          title="Atmospheric conditions"
        />
        {data ? (
          <DataTable
            caption="Regional atmospheric observation metrics"
            columns={atmosphereColumns}
            emptyMessage="No atmospheric summaries were published for this selection."
            getRowKey={(row) => row.region_id}
            rows={atmospheres}
          />
        ) : (
          <DataUnavailable title="Atmospheric metrics unavailable" />
        )}
      </section>
      <StatusNotice title="Operational interpretation">
        {`Vertical movement is assigned from latest observed positions using the publisher's threshold of ${threshold ?? 'unavailable'} ft/min. Altitude and speed distributions count observations, not aircraft capabilities; no emergency counts, operational phases, or performance classifications are inferred.`}
      </StatusNotice>
    </DashboardFrame>
  );
}

function DistributionChart({
  rows,
  label,
  unit,
  categoryUnit,
}: {
  rows: Array<{ band: string; observations: number }>;
  categoryUnit: string;
  label: string;
  unit: string;
}) {
  return <CategoryBarChart label={label} unit={unit}
    rows={rows.map((row) => ({ ...row, label: displayCategory(row.band), fullLabel: `${displayCategory(row.band)} (${categoryUnit})` }))}
    series={[{ key: 'observations', name: 'Observations' }]} />;
}

export function AnalyticalDashboardPage({ page }: { page: PageRoute }) {
  switch (page.path) {
    case '/':
      return <GlobalOverview page={page} />;
    case '/traffic':
      return <TrafficAnalytics page={page} />;
    case '/regions':
      return <RegionalIntelligence page={page} />;
    case '/operations':
      return <OperationalIntelligence page={page} />;
    default:
      return <GlobalOverview page={page} />;
  }
}

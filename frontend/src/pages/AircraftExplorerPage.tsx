import { AnalyticalGrid } from '../components/charts/AnalyticalGrid';
import { CategoryBarChart } from '../components/charts/CategoryBarChart';
import { isSnapshotLoading, publicDatasetCount } from '../api/queries';
import { useMemo, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { Link, useSearchParams } from 'react-router-dom';
import { useDashboardSnapshot } from '../api/queries';
import { ChartCard } from '../components/charts/ChartCard';
import { KPICard } from '../components/analytics/KPICard';
import { StaggerItem, StaggeredGrid } from '../components/motion/AnimationPrimitives';
import { DataTable, type DataTableColumn } from '../components/ui/DataTable';
import { Button } from '../components/ui/Button';
import { DataUnavailable } from '../components/ui/DataUnavailable';
import { ErrorState } from '../components/ui/ErrorState';
import { Pagination } from '../components/ui/Pagination';
import { SearchInput } from '../components/ui/SearchInput';
import { SectionHeader } from '../components/ui/SectionHeader';
import { StatusNotice } from '../components/ui/StatusNotice';
import { PageFrame } from '../components/layout/PageFrame';
import { buildAircraftRecords, normalizeIcao24, paginateItems, searchAircraftRecords, sortAircraftRecords, type AircraftRecord, type AircraftSortKey, type SortDirection } from '../lib/aircraftIntelligence';
import { formatNumber } from '../lib/format';
import { formatSnapshotTimestamp } from '../lib/snapshotFormat';
import type { AircraftTypeCatalogRecord, AircraftTypeCount, TrajectoryPoint } from '../types/api';
import { PAGE_ROUTES } from '../config/routes';

const page = PAGE_ROUTES.find((route) => route.path === '/aircraft')!;
const PAGE_SIZE = 20;

function nullableTelemetry(value: number | null, unit: string): string {
  return value === null ? 'Unavailable' : `${formatNumber(value)} ${unit}`;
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
          description="The API reports no published snapshot. Aircraft data remains unavailable until a validated snapshot is returned."
          title="Snapshot not yet published"
        />
      ) : (
        <ErrorState
          description="The directory layout remains available. Retry the shared dashboard snapshot."
          onRetry={refetch}
          title="Dashboard data unavailable"
        />
      )}
      {notReady && <Button onClick={refetch} variant="secondary">Retry snapshot</Button>}
    </div>
  );
}

function typeDistribution(rows: readonly AircraftTypeCount[]) {
  return [...rows]
    .sort((left, right) => right.aircraft_count - left.aircraft_count)
    .map((row) => ({
      type: row.aircraft_type,
      count: row.aircraft_count,
    }));
}

function typeCatalogColumns(): DataTableColumn<AircraftTypeCatalogRecord>[] {
  return [
    { key: 'type', header: 'Aircraft type', render: (row) => row.aircraft_type },
    {
      key: 'category',
      header: 'Type category',
      render: (row) => row.type_category ?? 'Unavailable',
    },
  ];
}

function ObservationHistory({ points }: { points: readonly TrajectoryPoint[] }) {
  const columns: DataTableColumn<TrajectoryPoint>[] = [
    { key: 'observed_at', header: 'Observed at', render: (point) => formatSnapshotTimestamp(point.observed_at) },
    { key: 'altitude_ft', header: 'Altitude', align: 'end', render: (point) => nullableTelemetry(point.altitude_ft, 'ft') },
    { key: 'latitude', header: 'Latitude', align: 'end', render: (point) => formatNumber(point.latitude) },
    { key: 'longitude', header: 'Longitude', align: 'end', render: (point) => formatNumber(point.longitude) },
  ];
  const recent = [...points]
    .sort((left, right) => Date.parse(right.observed_at) - Date.parse(left.observed_at))
    .slice(0, 10);
  return (
    <section className="dashboard-panel card">
      <SectionHeader
        description={`Sampled historical trajectory points, not continuous position tracking. Showing ${formatNumber(recent.length)} of ${formatNumber(points.length)} available.`}
        title="Observation history"
      />
      <DataTable
        caption="Sampled aircraft historical trajectory observations"
        columns={columns}
        getRowKey={(point) => `${point.icao24}-${point.observed_at}`}
        rows={recent}
      />
    </section>
  );
}

function ProfilePanel({ record }: { record: AircraftRecord | null }) {
  const reducedMotion = Boolean(useReducedMotion());
  return (
    <section className="dashboard-panel card aircraft-profile" aria-label="Selected aircraft profile">
      <SectionHeader
        description="Catalog attributes and observed telemetry are presented separately."
        title="Aircraft profile"
      />
      <AnimatePresence mode="wait" initial={false}>
        {record ? (
          <motion.div
            animate={{ opacity: 1, y: 0 }}
            initial={reducedMotion ? false : { opacity: 0, y: 8 }}
            exit={reducedMotion ? undefined : { opacity: 0, y: -6 }}
            key={record.icao24}
            transition={{ duration: reducedMotion ? 0 : 0.18 }}
          >
            <h3 className="aircraft-profile__icao">{record.icao24}</h3>
            <dl className="aircraft-profile__attributes">
              <div><dt>Record source</dt><dd>{record.catalog && record.position ? 'Catalog + latest position' : record.catalog ? 'Aircraft catalog only' : 'Observed position only'}</dd></div>
              <div><dt>Registration</dt><dd>{record.catalog?.registration ?? record.position?.registration ?? 'Unavailable'}</dd></div>
              <div><dt>Aircraft type</dt><dd>{record.catalog?.aircraft_type ?? record.position?.aircraft_type ?? 'Unavailable'}</dd></div>
              <div><dt>Type category</dt><dd>{record.typeCategory ?? 'Unavailable'}</dd></div>
              {record.position && (
                <>
                  <div><dt>Callsign</dt><dd>{record.position.callsign ?? 'Unavailable'}</dd></div>
                  <div><dt>Latest observed</dt><dd>{formatSnapshotTimestamp(record.position.observed_at)}</dd></div>
                </>
              )}
              {record.catalog && (
                <>
                  <div><dt>First observation</dt><dd>{formatSnapshotTimestamp(record.catalog.first_observed_at)}</dd></div>
                  <div><dt>Last catalog observation</dt><dd>{formatSnapshotTimestamp(record.catalog.last_observed_at)}</dd></div>
                  <div><dt>Source observations</dt><dd>{formatNumber(record.catalog.source_observations)}</dd></div>
                  <div><dt>Provider count</dt><dd>{formatNumber(record.catalog.provider_count)}</dd></div>
                </>
              )}
            </dl>
            <section className="aircraft-profile__telemetry">
              <SectionHeader description="Only telemetry from the matching ICAO position record is shown." level={3} title="Latest available telemetry" />
              {record.position ? (
                <dl className="aircraft-profile__attributes">
                  <div><dt>Position</dt><dd>{formatNumber(record.position.latitude)}, {formatNumber(record.position.longitude)}</dd></div>
                  <div><dt>Altitude</dt><dd>{nullableTelemetry(record.position.altitude_ft, 'ft')}</dd></div>
                  <div><dt>Ground speed</dt><dd>{nullableTelemetry(record.position.ground_speed_knots, 'kt')}</dd></div>
                  <div><dt>Heading</dt><dd>{nullableTelemetry(record.position.track_degrees, '°')}</dd></div>
                  <div><dt>Vertical rate</dt><dd>{nullableTelemetry(record.position.vertical_rate_fpm, 'ft/min')}</dd></div>
                  <div><dt>Flight status</dt><dd>{record.position.on_ground === null ? 'Unknown' : record.position.on_ground ? 'Grounded' : 'Airborne'}</dd></div>
                </dl>
              ) : (
                <DataUnavailable
                  description="No published latest position is associated with this ICAO address. Coordinates are not inferred."
                  title="Position unavailable"
                />
              )}
            </section>
            <Link
              className="button button--primary aircraft-profile__locate"
              to={`/radar?icao24=${encodeURIComponent(record.icao24)}`}
            >
              Locate on Radar
            </Link>
          </motion.div>
        ) : (
          <motion.div
            animate={{ opacity: 1 }}
            initial={reducedMotion ? false : { opacity: 0 }}
            key="no-aircraft"
            transition={{ duration: reducedMotion ? 0 : 0.16 }}
          >
            <DataUnavailable
              description="Select a directory or observed-aircraft record to inspect available attributes."
              title="No aircraft selected"
            />
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}

export function AircraftExplorerPage() {
  const query = useDashboardSnapshot();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedIcao = normalizeIcao24(searchParams.get('icao24'));
  const [search, setSearch] = useState('');
  const [pageNumber, setPageNumber] = useState(1);
  const [sortKey, setSortKey] = useState<AircraftSortKey>('last_observed_at');
  const [sortDirection, setSortDirection] = useState<SortDirection>('descending');
  const data = query.data?.data;
  const records = useMemo(
    () =>
      buildAircraftRecords(
        data?.aircraft.directory ?? [],
        data?.radar.positions ?? [],
        data?.radar.trajectories ?? [],
        data?.aircraft.type_catalog ?? [],
      ),
    [data?.aircraft.directory, data?.aircraft.type_catalog, data?.radar.positions, data?.radar.trajectories],
  );
  const filteredRecords = useMemo(
    () => searchAircraftRecords(records, search),
    [records, search],
  );
  const sortedRecords = useMemo(
    () => sortAircraftRecords(filteredRecords, sortKey, sortDirection),
    [filteredRecords, sortDirection, sortKey],
  );
  const pageItems = paginateItems(sortedRecords, pageNumber, PAGE_SIZE);
  const selectedRecord =
    records.find((record) => record.icao24 === selectedIcao) ?? null;
  const distribution = typeDistribution(data?.aircraft.types ?? []);
  const catalogTypes = data?.aircraft.type_catalog ?? [];
  const observedCount = new Set(
    (data?.radar.positions ?? []).map((position) => normalizeIcao24(position.icao24)),
  ).size;

  const changeSort = (key: AircraftSortKey) => {
    setPageNumber(1);
    if (sortKey === key) {
      setSortDirection((direction) =>
        direction === 'ascending' ? 'descending' : 'ascending',
      );
    } else {
      setSortKey(key);
      setSortDirection(key === 'last_observed_at' ? 'descending' : 'ascending');
    }
  };
  const sortButton = (label: string, key: AircraftSortKey) => (
    <button
      aria-label={`Sort by ${label}`}
      className="aircraft-sort-button"
      onClick={() => changeSort(key)}
      type="button"
    >
      {label}{sortKey === key ? (sortDirection === 'ascending' ? ' ↑' : ' ↓') : ''}
    </button>
  );
  const columns: DataTableColumn<AircraftRecord>[] = [
    {
      key: 'icao24',
      header: sortButton('ICAO address', 'icao24'),
      render: (record) => (
        <button
          aria-pressed={record.icao24 === selectedIcao}
          className="aircraft-icao-button"
          onClick={() => {
            const next = new URLSearchParams(searchParams);
            next.set('icao24', record.icao24);
            setSearchParams(next, { replace: true });
          }}
          type="button"
        >
          {record.icao24}
        </button>
      ),
    },
    { key: 'registration', header: sortButton('Registration', 'registration'), render: (record) => record.catalog?.registration ?? record.position?.registration ?? 'Unavailable' },
    { key: 'aircraft_type', header: sortButton('Type', 'aircraft_type'), render: (record) => record.catalog?.aircraft_type ?? record.position?.aircraft_type ?? 'Unavailable' },
    { key: 'callsign', header: sortButton('Callsign', 'callsign'), render: (record) => record.position?.callsign ?? 'Unavailable' },
    {
      key: 'source',
      header: 'Record source',
      render: (record) => record.catalog && record.position ? 'Catalog + observed' : record.catalog ? 'Catalog' : 'Observed only',
    },
    { key: 'last_observed_at', header: sortButton('Last observed', 'last_observed_at'), render: (record) => formatSnapshotTimestamp(record.position?.observed_at ?? record.catalog?.last_observed_at ?? null) },
    { key: 'source_observations', header: sortButton('Observations', 'source_observations'), align: 'end', render: (record) => record.catalog ? formatNumber(record.catalog.source_observations) : 'Unavailable' },
    { key: 'provider_count', header: sortButton('Providers', 'provider_count'), align: 'end', render: (record) => record.catalog ? formatNumber(record.catalog.provider_count) : 'Unavailable' },
  ];
  const typeColumns = typeCatalogColumns();

  return (
    <PageFrame page={page}>
      <div className="dashboard-stack">
        <SnapshotNotice
          error={query.data ? null : query.error}
          isPending={isSnapshotLoading(query)}
          refetch={() => void query.refetch()}
        />
        <StatusNotice title="Directory scope">
          Aircraft catalog entries and latest observed positions are separate records joined only by ICAO address.
          Positions are the latest available snapshot, not continuous tracking.
        </StatusNotice>
        <StaggeredGrid className="kpi-grid dashboard-kpis" label="Aircraft explorer metrics">
          <StaggerItem><KPICard loading={isSnapshotLoading(query)} title="Aircraft catalog records" unit="directory" value={publicDatasetCount(query.data, 'aircraft', data?.aircraft.directory.length ?? 0)} /></StaggerItem>
          <StaggerItem><KPICard loading={isSnapshotLoading(query)} title="Observed aircraft" unit="latest positions" value={publicDatasetCount(query.data, 'positions', observedCount)} /></StaggerItem>
          <StaggerItem><KPICard loading={isSnapshotLoading(query)} title="Aircraft type records" unit="type distribution" value={publicDatasetCount(query.data, 'aircraft', data?.aircraft.types.length ?? 0)} /></StaggerItem>
          <StaggerItem><KPICard loading={isSnapshotLoading(query)} title="Type catalog entries" unit="type categories" value={publicDatasetCount(query.data, 'aircraft', catalogTypes.length)} /></StaggerItem>
        </StaggeredGrid>
        <section className="dashboard-panel card aircraft-directory">
          <SectionHeader
            description="Search by ICAO address, registration, aircraft type or callsign; sort a column and browse the paginated results."
            title="Aircraft directory"
          />
          <div className="aircraft-directory__search">
            <SearchInput
              label="Search aircraft"
              onChange={(event) => {
                setSearch(event.currentTarget.value);
                setPageNumber(1);
              }}
              placeholder="ICAO, registration, type or callsign"
              value={search}
            />
            <p aria-live="polite">
              {query.data ? `${formatNumber(filteredRecords.length)} matching aircraft records` : 'Aircraft records unavailable'}
            </p>
          </div>
          {query.data ? (
            <>
              <DataTable
                caption="Paginated aircraft directory and latest observed records"
                columns={columns}
                emptyMessage="No aircraft records match this search."
                getRowKey={(record) => record.icao24}
                rows={pageItems.items}
              />
              <Pagination
                label="Aircraft directory pages"
                onPageChange={setPageNumber}
                page={pageItems.page || 1}
                pageSize={PAGE_SIZE}
                totalItems={sortedRecords.length}
              />
            </>
          ) : (
            <DataUnavailable title="Aircraft directory unavailable" />
          )}
        </section>
        <AnalyticalGrid columns={2}>
          <ChartCard
            description="Catalog aircraft counts by type. Unlisted values are not inferred from position records."
            state={isSnapshotLoading(query) ? 'loading' : data?.aircraft.types.length ? 'ready' : 'empty'}
            title="Aircraft type distribution"
          >
            {data ? (
              <CategoryBarChart label="Aircraft catalog type distribution" unit="aircraft"
                rows={distribution.map((row) => ({ ...row, label: row.type, fullLabel: row.type }))}
                series={[{ key: 'count', name: 'Aircraft' }]} />
            ) : (
              <DataUnavailable title="Type distribution unavailable" />
            )}
          </ChartCard>
          <section className="dashboard-panel card aircraft-type-catalog">
            <SectionHeader
              description="Aircraft type categories from the published catalog. These labels do not imply a flight route."
              title="Aircraft type catalog"
            />
            {query.data ? (
              <DataTable
                caption="Aircraft type catalog categories"
                columns={typeColumns}
                emptyMessage="No aircraft type catalog records were published."
                getRowKey={(record) => record.aircraft_type}
                rows={catalogTypes}
              />
            ) : (
              <DataUnavailable title="Type catalog unavailable" />
            )}
          </section>
        </AnalyticalGrid>
        {selectedRecord?.trajectories.length ? (
          <ObservationHistory points={selectedRecord.trajectories} />
        ) : selectedRecord ? (
          <section className="dashboard-panel card">
            <SectionHeader description="Historical trajectory samples are separate from the latest position." title="Observation history" />
            <DataUnavailable description="No sampled trajectory points are available for this aircraft." title="History unavailable" />
          </section>
        ) : null}
        <ProfilePanel record={selectedRecord} />
      </div>
    </PageFrame>
  );
}

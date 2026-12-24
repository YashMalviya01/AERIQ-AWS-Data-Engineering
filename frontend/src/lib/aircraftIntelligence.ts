import type {
  AircraftDirectoryRecord,
  AircraftPosition,
  AircraftTypeCatalogRecord,
  TrajectoryPoint,
} from '../types/api';

export type AircraftStatusFilter = 'all' | 'airborne' | 'grounded' | 'unknown';

export interface AircraftFilters {
  search: string;
  status: AircraftStatusFilter;
  regionId: string;
  minAltitude: number | null;
  maxAltitude: number | null;
  minSpeed: number | null;
  maxSpeed: number | null;
}

export interface AircraftRecord {
  icao24: string;
  catalog: AircraftDirectoryRecord | null;
  position: AircraftPosition | null;
  trajectories: readonly TrajectoryPoint[];
  typeCategory: string | null;
}

export type AircraftSortKey =
  | 'icao24'
  | 'registration'
  | 'aircraft_type'
  | 'callsign'
  | 'last_observed_at'
  | 'source_observations'
  | 'provider_count'
  | 'altitude_ft'
  | 'ground_speed_knots';

export type SortDirection = 'ascending' | 'descending';

export function normalizeIcao24(value: string | null | undefined): string {
  return value?.trim().toUpperCase() ?? '';
}

function normalizedText(value: string | null | undefined): string {
  return value?.trim().toLocaleLowerCase() ?? '';
}

function latestPosition(
  current: AircraftPosition | null,
  candidate: AircraftPosition,
): AircraftPosition {
  if (!current || Date.parse(candidate.observed_at) > Date.parse(current.observed_at)) {
    return candidate;
  }
  return current;
}

export function buildAircraftRecords(
  directory: readonly AircraftDirectoryRecord[],
  positions: readonly AircraftPosition[],
  trajectories: readonly TrajectoryPoint[],
  typeCatalog: readonly AircraftTypeCatalogRecord[],
): AircraftRecord[] {
  const records = new Map<string, AircraftRecord>();
  const categories = new Map(
    typeCatalog.map((item) => [normalizedText(item.aircraft_type), item.type_category]),
  );

  for (const catalog of directory) {
    const icao24 = normalizeIcao24(catalog.icao24);
    if (!icao24) continue;
    const existing = records.get(icao24);
    records.set(icao24, {
      icao24,
      catalog: existing?.catalog ?? catalog,
      position: existing?.position ?? null,
      trajectories: existing?.trajectories ?? [],
      typeCategory: categories.get(normalizedText(catalog.aircraft_type)) ?? null,
    });
  }

  for (const position of positions) {
    const icao24 = normalizeIcao24(position.icao24);
    if (!icao24) continue;
    const existing = records.get(icao24);
    records.set(icao24, {
      icao24,
      catalog: existing?.catalog ?? null,
      position: latestPosition(existing?.position ?? null, position),
      trajectories: existing?.trajectories ?? [],
      typeCategory:
        existing?.typeCategory ??
        categories.get(normalizedText(position.aircraft_type)) ??
        null,
    });
  }

  const historyByIcao = new Map<string, TrajectoryPoint[]>();
  for (const point of trajectories) {
    const icao24 = normalizeIcao24(point.icao24);
    if (!icao24) continue;
    const history = historyByIcao.get(icao24) ?? [];
    history.push(point);
    historyByIcao.set(icao24, history);
  }

  for (const [icao24, history] of historyByIcao) {
    const existing = records.get(icao24);
    if (!existing) continue;
    existing.trajectories = [...history].sort(
      (left, right) => Date.parse(left.observed_at) - Date.parse(right.observed_at),
    );
  }

  return [...records.values()];
}

export function searchAircraftRecords(
  records: readonly AircraftRecord[],
  search: string,
): AircraftRecord[] {
  const query = normalizedText(search);
  if (!query) return [...records];
  return records.filter((record) =>
    [
      record.icao24,
      record.catalog?.registration,
      record.catalog?.aircraft_type,
      record.position?.registration,
      record.position?.aircraft_type,
      record.position?.callsign,
    ].some((value) => normalizedText(value).includes(query)),
  );
}

function withinRange(
  value: number | null,
  min: number | null,
  max: number | null,
): boolean {
  if (min === null && max === null) return true;
  if (value === null || !Number.isFinite(value)) return false;
  return (min === null || value >= min) && (max === null || value <= max);
}

export function filterAircraftPositions(
  positions: readonly AircraftPosition[],
  filters: AircraftFilters,
): AircraftPosition[] {
  const query = normalizedText(filters.search);
  return positions.filter((position) => {
    if (filters.status === 'airborne' && position.on_ground !== false) return false;
    if (filters.status === 'grounded' && position.on_ground !== true) return false;
    if (filters.status === 'unknown' && position.on_ground !== null) return false;
    if (filters.regionId !== 'all' && position.region_id !== filters.regionId) return false;
    if (!withinRange(position.altitude_ft, filters.minAltitude, filters.maxAltitude)) {
      return false;
    }
    if (!withinRange(position.ground_speed_knots, filters.minSpeed, filters.maxSpeed)) {
      return false;
    }
    if (!query) return true;
    return [
      position.icao24,
      position.registration,
      position.aircraft_type,
      position.callsign,
    ].some((value) => normalizedText(value).includes(query));
  });
}

function sortValue(record: AircraftRecord, key: AircraftSortKey): string | number | null {
  switch (key) {
    case 'icao24':
      return record.icao24;
    case 'registration':
      return record.catalog?.registration ?? record.position?.registration ?? null;
    case 'aircraft_type':
      return record.catalog?.aircraft_type ?? record.position?.aircraft_type ?? null;
    case 'callsign':
      return record.position?.callsign ?? null;
    case 'last_observed_at':
      return record.position?.observed_at ?? record.catalog?.last_observed_at ?? null;
    case 'source_observations':
      return record.catalog?.source_observations ?? null;
    case 'provider_count':
      return record.catalog?.provider_count ?? null;
    case 'altitude_ft':
      return record.position?.altitude_ft ?? null;
    case 'ground_speed_knots':
      return record.position?.ground_speed_knots ?? null;
  }
}

export function sortAircraftRecords(
  records: readonly AircraftRecord[],
  key: AircraftSortKey,
  direction: SortDirection,
): AircraftRecord[] {
  const sign = direction === 'ascending' ? 1 : -1;
  return [...records].sort((left, right) => {
    const leftValue = sortValue(left, key);
    const rightValue = sortValue(right, key);
    if (leftValue === null) return rightValue === null ? 0 : 1;
    if (rightValue === null) return -1;
    if (typeof leftValue === 'number' && typeof rightValue === 'number') {
      return (leftValue - rightValue) * sign;
    }
    return String(leftValue).localeCompare(String(rightValue), undefined, {
      numeric: true,
      sensitivity: 'base',
    }) * sign;
  });
}

export function paginateItems<T>(
  items: readonly T[],
  requestedPage: number,
  pageSize: number,
): { items: T[]; page: number; pageCount: number; start: number; end: number } {
  const safePageSize = Number.isInteger(pageSize) && pageSize > 0 ? pageSize : 1;
  const pageCount = Math.ceil(items.length / safePageSize);
  const page =
    pageCount === 0
      ? 0
      : Math.min(Math.max(Number.isInteger(requestedPage) ? requestedPage : 1, 1), pageCount);
  const start = page === 0 ? 0 : (page - 1) * safePageSize;
  const end = Math.min(start + safePageSize, items.length);
  return { items: items.slice(start, end), page, pageCount, start, end };
}

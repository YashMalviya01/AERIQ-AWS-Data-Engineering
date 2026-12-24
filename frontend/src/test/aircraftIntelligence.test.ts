import { describe, expect, it } from 'vitest';
import {
  buildAircraftRecords,
  filterAircraftPositions,
  paginateItems,
  searchAircraftRecords,
  sortAircraftRecords,
} from '../lib/aircraftIntelligence';
import type {
  AircraftDirectoryRecord,
  AircraftPosition,
  AircraftTypeCatalogRecord,
  TrajectoryPoint,
} from '../types/api';

const position = (overrides: Partial<AircraftPosition> = {}): AircraftPosition => ({
  icao24: 'abc123',
  callsign: 'UAL123',
  registration: 'N123AA',
  aircraft_type: 'A320',
  region_id: 'west',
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
});

const catalog = (overrides: Partial<AircraftDirectoryRecord> = {}): AircraftDirectoryRecord => ({
  icao24: 'ABC123',
  registration: 'N123AA',
  aircraft_type: 'A320',
  first_observed_at: '2026-12-20T10:00:00Z',
  last_observed_at: '2026-12-21T09:00:00Z',
  source_observations: 12,
  provider_count: 2,
  ...overrides,
});

describe('shared aircraft intelligence', () => {
  it('joins catalog, latest positions and trajectory samples by ICAO without making records from unmatched samples', () => {
    const records = buildAircraftRecords(
      [catalog(), catalog({ icao24: 'CAT001', registration: null, aircraft_type: null })],
      [position(), position({ icao24: 'OBS001', callsign: null, registration: null, aircraft_type: null })],
      [
        { icao24: 'abc123', observed_at: '2026-12-21T09:00:00Z', latitude: 36, longitude: -122, altitude_ft: 30_000 },
        { icao24: 'MISSING', observed_at: '2026-12-21T09:00:00Z', latitude: 36, longitude: -122, altitude_ft: null },
      ] satisfies TrajectoryPoint[],
      [{ aircraft_type: 'A320', type_category: 'Narrow body' }] satisfies AircraftTypeCatalogRecord[],
    );

    expect(records).toHaveLength(3);
    expect(records.find((record) => record.icao24 === 'ABC123')).toMatchObject({
      catalog: { icao24: 'ABC123' },
      position: { icao24: 'abc123' },
      typeCategory: 'Narrow body',
      trajectories: [{ icao24: 'abc123' }],
    });
    expect(records.find((record) => record.icao24 === 'CAT001')?.position).toBeNull();
    expect(records.find((record) => record.icao24 === 'OBS001')?.catalog).toBeNull();
    expect(records.some((record) => record.icao24 === 'MISSING')).toBe(false);
  });

  it('searches supported identifiers and filters status, region, and nullable telemetry without coercing null', () => {
    const records = buildAircraftRecords(
      [catalog()],
      [
        position(),
        position({
          icao24: 'GRD001',
          callsign: null,
          registration: null,
          aircraft_type: null,
          on_ground: true,
          altitude_ft: 0,
          ground_speed_knots: 0,
          region_id: 'east',
        }),
        position({
          icao24: 'UNK001',
          callsign: null,
          registration: null,
          aircraft_type: null,
          on_ground: null,
          altitude_ft: null,
          ground_speed_knots: null,
          region_id: null,
        }),
      ],
      [],
      [],
    );

    expect(searchAircraftRecords(records, 'n123aa').map((record) => record.icao24)).toEqual(['ABC123']);
    expect(searchAircraftRecords(records, 'UAL123').map((record) => record.icao24)).toEqual(['ABC123']);
    expect(
      filterAircraftPositions(
        [position(), position({ icao24: 'UNK001', altitude_ft: null, ground_speed_knots: null, on_ground: null })],
        {
          search: '',
          status: 'airborne',
          regionId: 'west',
          minAltitude: 30_000,
          maxAltitude: null,
          minSpeed: 400,
          maxSpeed: null,
        },
      ).map((item) => item.icao24),
    ).toEqual(['abc123']);
    expect(
      filterAircraftPositions(
        [position({ icao24: 'UNK001', altitude_ft: null, ground_speed_knots: null, on_ground: null })],
        {
          search: '',
          status: 'all',
          regionId: 'all',
          minAltitude: 1,
          maxAltitude: null,
          minSpeed: null,
          maxSpeed: null,
        },
      ),
    ).toEqual([]);
  });

  it('sorts nullable values consistently and paginates without returning out-of-range items', () => {
    const records = buildAircraftRecords(
      [],
      [
        position({ icao24: 'ABC123', altitude_ft: null }),
        position({ icao24: 'DEF456', altitude_ft: 12_000 }),
        position({ icao24: 'GHI789', altitude_ft: 8_000 }),
      ],
      [],
      [],
    );

    expect(sortAircraftRecords(records, 'altitude_ft', 'ascending').map((item) => item.icao24))
      .toEqual(['GHI789', 'DEF456', 'ABC123']);
    expect(paginateItems([1, 2, 3], 8, 2)).toEqual({
      items: [3],
      page: 2,
      pageCount: 2,
      start: 2,
      end: 3,
    });
    expect(paginateItems([], 1, 20).items).toEqual([]);
  });
});

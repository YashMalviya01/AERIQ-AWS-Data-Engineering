export interface ApiSuccess<T> {
  success: true;
  data: T;
}

export interface ApiFailure {
  success: false;
  error: {
    code: string;
    message: string;
  };
}

export type ApiResponse<T> = ApiSuccess<T> | ApiFailure;

export interface HealthStatus {
  service: 'AERIQ API';
  status: 'healthy';
  environment: string;
  version: string;
}

export type SnapshotScalar = string | number | boolean | null;
export type SnapshotRow = Record<string, SnapshotScalar>;

export interface AircraftPosition extends SnapshotRow {
  icao24: string;
  callsign: string | null;
  registration: string | null;
  aircraft_type: string | null;
  region_id: string | null;
  observed_at: string;
  latitude: number;
  longitude: number;
  altitude_ft: number | null;
  on_ground: boolean | null;
  ground_speed_knots: number | null;
  track_degrees: number | null;
  vertical_rate_fpm: number | null;
  emergency: string | null;
}

export interface OverviewMetrics extends SnapshotRow {
  aircraft_observed: number | null;
  airborne: number | null;
  grounded: number | null;
  unknown_status: number | null;
  avg_airborne_altitude_ft: number | null;
  avg_ground_speed_knots: number | null;
  earliest_observation: string | null;
  latest_observation: string | null;
}

export interface DashboardCoverage extends SnapshotRow {
  aircraft_directory_total: number | null;
  airport_catalog_total: number | null;
  route_total: number | null;
  resolved_route_total: number | null;
  trajectory_point_total: number | null;
  aircraft_observation_total: number | null;
  monitored_regions: number | null;
  published_positions: number | null;
  published_trajectory_points: number | null;
  published_routes: number | null;
  published_airports: number | null;
  published_aircraft_directory: number | null;
}

export interface TrajectoryPoint extends SnapshotRow {
  icao24: string;
  observed_at: string;
  latitude: number;
  longitude: number;
  altitude_ft: number | null;
}

export interface AirportRoute extends SnapshotRow {
  departure_code: string;
  arrival_code: string;
  code_system: string | null;
  departure_airport_name: string | null;
  arrival_airport_name: string | null;
  departure_latitude: number;
  departure_longitude: number;
  arrival_latitude: number;
  arrival_longitude: number;
  sampled_flight_observations: number;
  unique_aircraft: number;
}

export interface AirportRecord extends SnapshotRow {
  airport_id: number;
  airport_name: string;
  airport_type: string;
  iata_code: string | null;
  icao_code: string | null;
  country_code: string | null;
  continent: string | null;
  municipality: string | null;
  latitude: number;
  longitude: number;
  elevation_ft: number | null;
}

export interface AircraftDirectoryRecord extends SnapshotRow {
  icao24: string;
  registration: string | null;
  aircraft_type: string | null;
  first_observed_at: string | null;
  last_observed_at: string | null;
  source_observations: number;
  provider_count: number;
}

export interface AircraftTypeCount extends SnapshotRow {
  aircraft_type: string;
  aircraft_count: number;
}

export interface AircraftTypeCatalogRecord extends SnapshotRow {
  aircraft_type: string;
  type_category: string | null;
}

export interface NetworkStatisticsRecord extends SnapshotRow {
  snapshot_at: string;
  aircraft_count: number;
  beast_count: number;
  mlat_count: number;
  provider: string;
}

export interface RegionDirectoryRecord extends SnapshotRow {
  region_id: string;
  region_name: string;
  city: string | null;
  country_code: string | null;
  continent: string | null;
  center_latitude: number;
  center_longitude: number;
  is_monitored: boolean;
}

export interface RegionalTrafficRecord extends SnapshotRow {
  region_id: string;
  snapshot_at: string;
  total_observations: number;
  unique_aircraft: number;
  aircraft_observations: number;
  airborne_observations: number;
  ground_aircraft_observations: number;
  ground_vehicle_observations: number;
  ground_obstacle_observations: number;
  unknown_entity_observations: number;
  avg_airborne_altitude_ft: number | null;
  avg_ground_speed_knots: number | null;
}

export interface DailyTrafficRecord extends SnapshotRow {
  traffic_date: string;
  region_id: string;
  snapshots_collected: number;
  total_observations: number;
  aircraft_observations: number;
  unique_aircraft_observed: number;
  airborne_observations: number;
  ground_aircraft_observations: number;
}

export interface HourlyTrafficRecord extends SnapshotRow {
  traffic_hour: string;
  region_id: string;
  aircraft_observations: number;
  unique_aircraft: number;
}

export interface DistributionRecord extends SnapshotRow {
  altitude_band: string;
  observation_count: number;
}

export interface SpeedDistributionRecord extends SnapshotRow {
  speed_band: string;
  observation_count: number;
}

export interface AtmosphericConditionsRecord extends SnapshotRow {
  region_id: string;
  observation_count: number;
  avg_wind_speed_knots: number | null;
  avg_outside_air_temperature: number | null;
  avg_total_air_temperature: number | null;
}

export interface VerticalMovementRecord extends SnapshotRow {
  movement: 'ground' | 'unknown' | 'climbing' | 'descending' | 'level';
  aircraft_count: number;
}

export interface DashboardData {
  overview: {
    metrics: OverviewMetrics;
    coverage: DashboardCoverage;
    network: NetworkStatisticsRecord[];
  };
  radar: {
    positions: AircraftPosition[];
    trajectories: TrajectoryPoint[];
    routes: AirportRoute[];
    airports: AirportRecord[];
    position_scope: 'latest_observed';
    trajectory_scope: 'historical_sample';
    route_scope: 'airport_connections';
  };
  aircraft: {
    directory: AircraftDirectoryRecord[];
    types: AircraftTypeCount[];
    type_catalog: AircraftTypeCatalogRecord[];
  };
  traffic: {
    regional: RegionalTrafficRecord[];
    daily: DailyTrafficRecord[];
    hourly: HourlyTrafficRecord[];
  };
  regions: {
    directory: RegionDirectoryRecord[];
  };
  operations: {
    altitude_distribution: DistributionRecord[];
    speed_distribution: SpeedDistributionRecord[];
    atmospheric_conditions: AtmosphericConditionsRecord[];
    vertical_movement: VerticalMovementRecord[];
    vertical_rate_threshold_fpm: number;
  };
  pipeline: {
    execution_id: string;
    status_at_publication: string | null;
    stage_at_publication: string | null;
    started_at: string;
    gold_status: string;
    checks_passed: number;
    checks_failed: number;
    tables_validated: number;
    table_counts: Record<string, number | null>;
    route_resolution: SnapshotRow;
    publisher_queries: number;
    publisher_bytes_scanned: number;
  };
  documentation: {
    project: 'AERIQ';
    processing_engine: 'Athena Engine 3';
    architecture: 'medallion';
    dimensions: number;
    facts: number;
    availability?: Record<string, string>;
    public_scope?: string;
  };
}

export interface DashboardSnapshot {
  schema_version: '1.0';
  execution_id: string;
  gold_processing_run_id: string;
  generated_at: string;
  measurement_scope: 'sampled_regional_traffic';
  data: DashboardData;
}

export type PipelineExecutionStatus =
  | 'RUNNING'
  | 'SUCCEEDED'
  | 'FAILED'
  | 'TIMED_OUT'
  | 'ABORTED'
  | 'PENDING_REDRIVE'
  | 'NOT_STARTED';

export interface PipelineExecution {
  execution_id: string | null;
  status: PipelineExecutionStatus;
  started_at: string | null;
  completed_at: string | null;
  duration_seconds: number | null;
}

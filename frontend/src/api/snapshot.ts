import { ApiClientError } from './client';
import type { DashboardSnapshot, HealthStatus, PipelineExecution, PipelineExecutionStatus } from '../types/api';
import { matchesSnapshotContract } from './contract';

const PIPELINE_STATUSES = new Set<PipelineExecutionStatus>([
  'RUNNING',
  'SUCCEEDED',
  'FAILED',
  'TIMED_OUT',
  'ABORTED',
  'PENDING_REDRIVE',
  'NOT_STARTED',
]);

function invalidSnapshot(): never {
  throw new ApiClientError(
    'The API returned a dashboard snapshot that does not match the published snapshot contract.',
    'invalid_snapshot',
    null,
    'INVALID_DASHBOARD_SNAPSHOT',
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

export function parseDashboardSnapshot(value: unknown): DashboardSnapshot {
  if (!matchesSnapshotContract(value)) invalidSnapshot();
  const snapshot = value as DashboardSnapshot;
  const { metrics } = snapshot.data.overview;
  const counts = [metrics.aircraft_observed, metrics.airborne, metrics.grounded, metrics.unknown_status];
  const positions = snapshot.data.radar.positions;
  if (snapshot.data.pipeline.execution_id !== snapshot.execution_id ||
      (counts.some((count) => count === null)
        ? !counts.every((count) => count === null)
        : counts.slice(1).reduce<number>((total, count) => total + count!, 0) !== counts[0]) ||
      new Set(positions.map((position) => position.icao24)).size !== positions.length ||
      positions.some((position) => !position.icao24) ||
      (metrics.aircraft_observed === null ? positions.length > 0 : positions.length > metrics.aircraft_observed) ||
      new TextEncoder().encode(JSON.stringify(value)).length > 4 * 1024 * 1024) {
    invalidSnapshot();
  }
  return snapshot;
}

export function parseHealthStatus(value: unknown): HealthStatus {
  if (
    !isRecord(value) ||
    value.service !== 'AERIQ API' ||
    value.status !== 'healthy' ||
    typeof value.environment !== 'string' ||
    typeof value.version !== 'string'
  ) {
    throw new ApiClientError(
      'The API returned an invalid health response.',
      'invalid_response',
      null,
      'INVALID_HEALTH_RESPONSE',
    );
  }
  return value as unknown as HealthStatus;
}

export function parsePipelineExecution(value: unknown): PipelineExecution {
  if (
    !isRecord(value) ||
    !(typeof value.execution_id === 'string' || value.execution_id === null) ||
    typeof value.status !== 'string' ||
    !PIPELINE_STATUSES.has(value.status as PipelineExecutionStatus) ||
    !('started_at' in value || value.started_at === undefined) ||
    !(typeof value.started_at === 'string' || value.started_at === null || value.started_at === undefined) ||
    !(typeof value.completed_at === 'string' || value.completed_at === null || value.completed_at === undefined) ||
    !(isFiniteNumber(value.duration_seconds) || value.duration_seconds === null || value.duration_seconds === undefined)
  ) {
    throw new ApiClientError(
      'The API returned an invalid latest pipeline response.',
      'invalid_response',
      null,
      'INVALID_PIPELINE_RESPONSE',
    );
  }
  return value as unknown as PipelineExecution;
}

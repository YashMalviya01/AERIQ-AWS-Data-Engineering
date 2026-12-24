import { useQuery } from '@tanstack/react-query';
import { apiClient, ApiClientError } from './client';
import {
  parseDashboardSnapshot,
  parseHealthStatus,
  parsePipelineExecution,
} from './snapshot';

// Up to 4 MiB: budget for API execution plus body transfer, without slowing small status reads.
export const DASHBOARD_REQUEST_TIMEOUT_MS = 45_000;

export const DASHBOARD_STALE_TIME = 5 * 60 * 1000;

export const apiQueryKeys = {
  all: ['aeriq-api'] as const,
  health: () => [...apiQueryKeys.all, 'health'] as const,
  dashboard: () => [...apiQueryKeys.all, 'dashboard', 'latest'] as const,
  pipeline: () => [...apiQueryKeys.all, 'pipeline', 'latest'] as const,
};

export function shouldRetryApiRequest(
  failureCount: number,
  error: unknown,
): boolean {
  if (failureCount >= 2 || !(error instanceof ApiClientError)) return false;
  if (error.code === 'DASHBOARD_NOT_READY' || error.code === 'DASHBOARD_UNAVAILABLE') return false;
  return (
    error.kind === 'network' ||
    error.kind === 'timeout' ||
    (error.kind === 'http' &&
      error.status !== null &&
      error.status >= 500 &&
      error.status <= 599)
  );
}

export function useApiHealth() {
  return useQuery({
    queryKey: apiQueryKeys.health(),
    queryFn: async ({ signal }) =>
      parseHealthStatus(await apiClient.get<unknown>('/api/v1/health', { signal })),
    staleTime: 60_000,
    refetchInterval: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    retry: shouldRetryApiRequest,
  });
}

export function useDashboardSnapshot() {
  return useQuery({
    queryKey: apiQueryKeys.dashboard(),
    queryFn: async ({ signal }) =>
      parseDashboardSnapshot(
        await apiClient.get<unknown>('/api/v1/dashboard', { signal, timeoutMs: DASHBOARD_REQUEST_TIMEOUT_MS }),
      ),
    staleTime: DASHBOARD_STALE_TIME,
    gcTime: 30 * 60 * 1000,
    refetchOnMount: false,
    refetchInterval: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    retry: shouldRetryApiRequest,
  });
}

export function useLatestPipelineExecution() {
  return useQuery({
    queryKey: apiQueryKeys.pipeline(),
    queryFn: async ({ signal }) =>
      parsePipelineExecution(
        await apiClient.get<unknown>('/api/v1/pipeline/latest', { signal }),
      ),
    staleTime: 60_000,
    refetchInterval: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    retry: shouldRetryApiRequest,
  });
}

/** A paused request needs an explanation, not an indefinite loading skeleton. */
export function isSnapshotLoading(query: { isPending: boolean; fetchStatus?: string }) {
  return query.isPending && query.fetchStatus !== 'paused';
}

export function publicDatasetCount(snapshot: import('../types/api').DashboardSnapshot | undefined, dataset: string, count: number) {
  if (!snapshot) return null;
  const availability = snapshot.data.documentation.availability?.[dataset];
  return availability && availability !== 'available' ? null : count;
}

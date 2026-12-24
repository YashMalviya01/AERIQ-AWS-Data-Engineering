import { QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ApiClientError, apiClient } from '../api/client';
import {
  apiQueryKeys,
  shouldRetryApiRequest,
  useDashboardSnapshot,
  useLatestPipelineExecution,
} from '../api/queries';
import { createQueryClient } from '../api/queryClient';
import { dashboardSnapshot } from './fixtures';

function mockApiGet(
  implementation: (path: string) => Promise<unknown>,
) {
  vi.spyOn(apiClient, 'get').mockImplementation(
    async <T,>(path: string) => (await implementation(path)) as T,
  );
}

function SnapshotConsumer() {
  const query = useDashboardSnapshot();
  return (
    <div>
      <output data-testid="snapshot">
        {query.data?.execution_id ?? (query.error ? 'unavailable' : 'loading')}
      </output>
      {query.isRefetchError && <span>previous snapshot retained</span>}
      <button onClick={() => void query.refetch()} type="button">
        Refresh snapshot
      </button>
    </div>
  );
}

function PipelineAndSnapshotConsumer() {
  const snapshot = useDashboardSnapshot();
  const pipeline = useLatestPipelineExecution();
  return (
    <output data-testid="pipeline-and-snapshot">
      {pipeline.data?.status ?? 'pipeline pending'} /
      {snapshot.data ? 'snapshot available' : snapshot.error ? 'NO SNAPSHOT' : 'snapshot pending'}
    </output>
  );
}

describe('shared dashboard queries', () => {
  it('retries only bounded transient failures', () => {
    const networkError = new ApiClientError('offline', 'network');
    const serviceError = new ApiClientError('temporary', 'http', 503, 'SERVICE_UNAVAILABLE');
    const clientError = new ApiClientError('bad request', 'http', 400, 'INVALID_REQUEST');
    const notReady = new ApiClientError(
      'not published',
      'http',
      503,
      'DASHBOARD_NOT_READY',
    );

    expect(shouldRetryApiRequest(0, networkError)).toBe(true);
    expect(shouldRetryApiRequest(1, serviceError)).toBe(true);
    expect(shouldRetryApiRequest(2, networkError)).toBe(false);
    expect(shouldRetryApiRequest(0, clientError)).toBe(false);
    expect(shouldRetryApiRequest(0, notReady)).toBe(false);
    expect(shouldRetryApiRequest(0, new ApiClientError('Invalid published snapshot', 'http', 503, 'DASHBOARD_UNAVAILABLE'))).toBe(false);
  });

  it('shares one successful snapshot request across consumers and disables polling', async () => {
    mockApiGet(async () => dashboardSnapshot);
    const client = createQueryClient();

    render(
      <QueryClientProvider client={client}>
        <SnapshotConsumer />
        <SnapshotConsumer />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getAllByTestId('snapshot').every(
        (element) => element.textContent === dashboardSnapshot.execution_id,
      )).toBe(true);
    });

    expect(apiClient.get).toHaveBeenCalledTimes(1);
    const cachedQuery = client.getQueryCache().find({
      queryKey: apiQueryKeys.dashboard(),
    });
    expect(cachedQuery?.observers[0]?.options.refetchInterval).toBe(false);
    expect(cachedQuery?.observers[0]?.options.refetchOnWindowFocus).toBe(false);
  });

  it('treats DASHBOARD_NOT_READY as expected unavailable data without retrying', async () => {
    mockApiGet(async () => {
      throw new ApiClientError(
        'Dashboard data has not been published yet.',
        'http',
        503,
        'DASHBOARD_NOT_READY',
      );
    });
    const client = createQueryClient();

    render(
      <QueryClientProvider client={client}>
        <SnapshotConsumer />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('snapshot').textContent).toContain('unavailable');
    });
    expect(apiClient.get).toHaveBeenCalledTimes(1);
  });

  it('retains the last successful snapshot when a manual refresh fails', async () => {
    let requestCount = 0;
    mockApiGet(async () => {
      requestCount += 1;
      if (requestCount === 1) return dashboardSnapshot;
      throw new ApiClientError(
        'Snapshot is not ready.',
        'http',
        503,
        'DASHBOARD_NOT_READY',
      );
    });
    const client = createQueryClient();

    render(
      <QueryClientProvider client={client}>
        <SnapshotConsumer />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('snapshot').textContent).toContain(
        dashboardSnapshot.execution_id,
      );
    });
    fireEvent.click(screen.getByRole('button', { name: 'Refresh snapshot' }));
    await waitFor(() => {
      expect(screen.getByText('previous snapshot retained')).toBeTruthy();
    });
    expect(screen.getByTestId('snapshot').textContent).toContain(
      dashboardSnapshot.execution_id,
    );
    expect(apiClient.get).toHaveBeenCalledTimes(2);
  });

  it('keeps pipeline success separate from unavailable snapshot publication', async () => {
    mockApiGet(async (path) => {
      if (path === '/api/v1/pipeline/latest') {
        return {
          execution_id: 'aeriq-run-123',
          status: 'SUCCEEDED',
          started_at: '2026-12-21T09:00:00+00:00',
          completed_at: '2026-12-21T09:05:00+00:00',
          duration_seconds: 300,
        };
      }
      throw new ApiClientError(
        'Dashboard data has not been published yet.',
        'http',
        503,
        'DASHBOARD_NOT_READY',
      );
    });
    const client = createQueryClient();

    render(
      <QueryClientProvider client={client}>
        <PipelineAndSnapshotConsumer />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      const state = screen.getByTestId('pipeline-and-snapshot').textContent;
      expect(state).toContain('SUCCEEDED');
      expect(state).toContain('NO SNAPSHOT');
    });
  });
});

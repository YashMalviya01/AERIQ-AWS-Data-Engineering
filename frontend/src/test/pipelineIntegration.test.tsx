import type { ReactElement } from 'react';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../app/App';
import { ApiClientError } from '../api/client';
import { dashboardSnapshot } from './fixtures';

const harness = vi.hoisted(() => ({
  auth: {
    isConfigured: true,
    isLoading: false,
    user: null as { access_token: string } | null,
    accessToken: null as string | null,
    isAdministrator: true,
    signIn: vi.fn(),
    signOut: vi.fn(),
    clearSession: vi.fn(),
  },
  latestPipelineStatus: 'NOT_STARTED',
  post: vi.fn(),
  get: vi.fn(),
  invalidate: vi.fn(),
  refetchSnapshot: vi.fn(),
}));

vi.mock('../auth/AuthProvider', () => ({
  useAuth: () => harness.auth,
}));

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api/client')>();
  return {
    ...actual,
    apiClient: {
      post: harness.post,
      get: harness.get,
    },
  };
});

vi.mock('../api/queryClient', () => ({
  queryClient: {
    invalidateQueries: harness.invalidate,
    getQueryData: () => ({ execution_id: 'old-snapshot' }),
  },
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
    useDashboardSnapshot: () => ({
      isPending: false,
      isFetching: false,
      isRefetchError: false,
      data: {
        ...dashboardSnapshot,
        execution_id: 'old-snapshot',
        generated_at: '2026-12-21T09:00:00+00:00',
      },
      error: null,
      refetch: harness.refetchSnapshot,
    }),
    useLatestPipelineExecution: () => ({
      isPending: false,
      data: { status: harness.latestPipelineStatus },
    }),
  };
});

vi.mock('motion/react', async (importOriginal) => {
  const actual = await importOriginal<typeof import('motion/react')>();
  return {
    ...actual,
    useReducedMotion: () => true,
  };
});

function renderApp(): ReactElement {
  return (
    <MemoryRouter initialEntries={['/']}>
      <App />
    </MemoryRouter>
  );
}

describe('authenticated pipeline integration', () => {
  beforeEach(() => {
    harness.latestPipelineStatus = 'NOT_STARTED';
    harness.auth.isAdministrator = true;
    harness.auth.user = { access_token: 'test-access-token' };
    harness.auth.accessToken = 'test-access-token';
    harness.post.mockReset();
    harness.get.mockReset();
    harness.invalidate.mockReset();
    harness.refetchSnapshot.mockReset();
    harness.refetchSnapshot.mockResolvedValue({
      data: { execution_id: 'old-snapshot' },
    });
  });

  it('shows Update Data only to administrators and public visitors need no sign-in', () => {
    const { unmount } = render(renderApp());
    expect(screen.getByRole('button', { name: 'Update data' })).toBeTruthy();
    unmount();

    harness.auth.isAdministrator = false;
    harness.auth.user = null;
    harness.auth.accessToken = null;
    render(renderApp());
    expect(screen.queryByRole('button', { name: 'Update data' })).toBeNull();
    expect(screen.getByText('PUBLIC VIEWER')).toBeTruthy();
  });

  it.each(['RUNNING', 'PENDING_REDRIVE'])(
    'disables Update Data when the latest pipeline execution is %s',
    (status) => {
    harness.latestPipelineStatus = status;
    render(renderApp());

    const updateButton = screen.getByRole('button', { name: 'Update data' });
    expect(updateButton.hasAttribute('disabled')).toBe(true);
    fireEvent.click(updateButton);
    expect(screen.queryByRole('dialog', { name: 'Confirm data update' })).toBeNull();
    expect(harness.post).not.toHaveBeenCalled();
    },
  );

  it('requires confirmation and prevents duplicate submissions', async () => {
    let resolvePost!: (value: unknown) => void;
    harness.post.mockImplementation(
      () => new Promise((resolve) => {
        resolvePost = resolve;
      }),
    );

    render(renderApp());
    fireEvent.click(screen.getByRole('button', { name: 'Update data' }));
    expect(screen.getByRole('dialog', { name: 'Confirm data update' })).toBeTruthy();

    const confirm = screen.getByRole('button', { name: 'CONFIRM UPDATE' });
    fireEvent.click(confirm);
    fireEvent.click(confirm);
    expect(harness.post).toHaveBeenCalledTimes(1);
    expect(harness.post).toHaveBeenCalledWith(
      '/api/v1/pipeline/run',
      {},
      { authenticated: true },
    );

    resolvePost({
      execution_id: 'aeriq-run-123',
      status: 'RUNNING',
      started_at: '2026-12-21T09:00:00+00:00',
      completed_at: null,
      duration_seconds: null,
    });
  });

  it('handles PIPELINE_BUSY without starting again', async () => {
    harness.post.mockRejectedValue(
      new ApiClientError('A pipeline execution is active.', 'http', 409, 'PIPELINE_BUSY'),
    );
    render(renderApp());
    fireEvent.click(screen.getByRole('button', { name: 'Update data' }));
    fireEvent.click(screen.getByRole('button', { name: 'CONFIRM UPDATE' }));

    expect((await screen.findAllByText(/pipeline is already busy/i)).length).toBeGreaterThan(0);
  });

  it('polls to success, invalidates shared queries once, and handles unchanged snapshots', async () => {
    harness.post.mockResolvedValue({
      execution_id: 'aeriq-run-123',
      status: 'RUNNING',
      started_at: '2026-12-21T09:00:00+00:00',
      completed_at: null,
      duration_seconds: null,
    });
    harness.get.mockResolvedValue({
      execution_id: 'aeriq-run-123',
      status: 'SUCCEEDED',
      started_at: '2026-12-21T09:00:00+00:00',
      completed_at: '2026-12-21T09:05:00+00:00',
      duration_seconds: 300,
    });

    const view = render(renderApp());
    fireEvent.click(screen.getByRole('button', { name: 'Update data' }));
    fireEvent.click(screen.getByRole('button', { name: 'CONFIRM UPDATE' }));

    await waitFor(() => {
      expect(harness.get).toHaveBeenCalledWith(
        '/api/v1/pipeline/status/aeriq-run-123',
        expect.objectContaining({ authenticated: true, signal: expect.any(AbortSignal) }),
      );
    });
    await waitFor(() => {
      expect(harness.invalidate).toHaveBeenCalledTimes(2);
      expect(harness.refetchSnapshot).not.toHaveBeenCalled();
      expect(screen.getByText(/displayed snapshot does not match that execution/i)).toBeTruthy();
    });

    view.unmount();
    await waitFor(() => {
      expect(harness.get.mock.calls.length).toBe(1);
    });
  });
  it('prevents overlapping status requests and aborts them on unmount', async () => {
    harness.post.mockResolvedValue({ execution_id: 'pending-request', status: 'RUNNING', started_at: '2026-12-23T00:00:00Z' });
    harness.get.mockImplementation(() => new Promise(() => undefined));
    const view = render(renderApp());
    fireEvent.click(screen.getByRole('button', { name: 'Update data' }));
    fireEvent.click(screen.getByRole('button', { name: 'CONFIRM UPDATE' }));
    await waitFor(() => expect(harness.get).toHaveBeenCalledTimes(1));
    const signal = harness.get.mock.calls[0][1].signal as AbortSignal;
    vi.useFakeTimers();
    try {
      await act(async () => { vi.advanceTimersByTime(45_000); });
      expect(harness.get).toHaveBeenCalledTimes(1);
      view.unmount();
      expect(signal.aborted).toBe(true);
    } finally { vi.useRealTimers(); }
  });

  it('bounds a hanging status request with a thirty-minute watchdog', async () => {
    harness.post.mockResolvedValue({ execution_id: 'hanging-request', status: 'RUNNING', started_at: '2026-12-23T00:00:00Z' });
    harness.get.mockImplementation(() => new Promise(() => undefined));
    vi.useFakeTimers();
    const view = render(renderApp());
    try {
      await act(async () => {
        fireEvent.click(screen.getByRole('button', { name: 'Update data' }));
      });
      await act(async () => {
        fireEvent.click(screen.getByRole('button', { name: 'CONFIRM UPDATE' }));
      });
      expect(harness.get).toHaveBeenCalledTimes(1);
      const signal = harness.get.mock.calls[0][1].signal as AbortSignal;
      await act(async () => { vi.advanceTimersByTime(30 * 60 * 1000); });
      expect(signal.aborted).toBe(true);
      expect(screen.getByText(/Pipeline status monitoring timed out/)).toBeTruthy();
      const requests = harness.get.mock.calls.length;
      await act(async () => { vi.advanceTimersByTime(60_000); });
      expect(harness.get).toHaveBeenCalledTimes(requests);
    } finally { view.unmount(); vi.useRealTimers(); }
  });

});

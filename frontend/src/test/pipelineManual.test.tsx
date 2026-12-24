import { fireEvent, render, screen } from '@testing-library/react';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createQueryClient } from '../api/queryClient';
import { ApiClientError } from '../api/client';
import { dashboardSnapshot } from './fixtures';
import { App } from '../app/App';

const harness = vi.hoisted(() => ({
  administrator: false,
  latest: {
    execution_id: 'aeriq-run-latest',
    status: 'RUNNING',
    started_at: '2026-12-21T10:00:00+00:00',
    completed_at: null,
    duration_seconds: 95,
  },
  snapshot: true,
}));

vi.mock('../auth/AuthProvider', () => ({
  useAuth: () => ({
    isConfigured: true,
    isLoading: false,
    user: harness.administrator ? { access_token: 'test-token' } : null,
    accessToken: harness.administrator ? 'test-token' : null,
    isAdministrator: harness.administrator,
    signIn: vi.fn(),
    signOut: vi.fn(),
    clearSession: vi.fn(),
  }),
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
      data: harness.snapshot ? dashboardSnapshot : undefined,
      error: harness.snapshot ? null : new ApiClientError(
        'Dashboard has not been published.',
        'http',
        503,
        'DASHBOARD_NOT_READY',
      ),
      refetch: vi.fn(),
    }),
    useLatestPipelineExecution: () => ({
      isPending: false,
      data: harness.latest,
      error: null,
    }),
  };
});

vi.mock('motion/react', async (importOriginal) => {
  const actual = await importOriginal<typeof import('motion/react')>();
  return { ...actual, useReducedMotion: () => true };
});

async function renderRoute(path: string) {
  const view = render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await screen.findByRole('heading', { level: 1 });
  return view;
}

describe('Batch 3 routes', () => {
  beforeEach(() => {
    harness.administrator = false;
    harness.latest = {
      execution_id: 'aeriq-run-latest',
      status: 'RUNNING',
      started_at: '2026-12-21T10:00:00+00:00',
      completed_at: null,
      duration_seconds: 95,
    };
    harness.snapshot = true;
  });

  it('renders latest execution metadata separately from a different snapshot execution', async () => {
    await renderRoute('/pipeline');

    expect(screen.getByRole('heading', { name: 'Pipeline Monitoring' })).toBeTruthy();
    expect(screen.getAllByText('aeriq-run-latest').length).toBeGreaterThan(0);
    expect(screen.getAllByText('1m 35s').length).toBeGreaterThan(0);
    expect(screen.getAllByText(dashboardSnapshot.execution_id).length).toBeGreaterThan(0);
    expect(screen.getByText(/execution and published snapshot IDs differ/i)).toBeTruthy();
    expect(screen.getByText(/stage-level progress is not exposed/i)).toBeTruthy();
    expect(screen.queryByText(/processing \d+%/i)).toBeNull();
  });

  it('keeps latest execution data useful when the dashboard snapshot is not ready', async () => {
    harness.snapshot = false;
    await renderRoute('/pipeline');

    expect(screen.getAllByText('aeriq-run-latest').length).toBeGreaterThan(0);
    expect(screen.getByText('No dashboard snapshot published')).toBeTruthy();
    expect(screen.getByText('Execution status')).toBeTruthy();
  });

  it('selects architecture nodes and exposes their technical details', async () => {
    await renderRoute('/pipeline');
    fireEvent.click(screen.getByRole('button', { name: /Amazon SQS/i }));

    expect(screen.getByRole('button', { name: /Amazon SQS/i }).getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByRole('heading', { name: 'Amazon SQS' })).toBeTruthy();
    expect(screen.getByText(/dead-letter queue and retries/i)).toBeTruthy();
    expect(screen.getByText(/Latest API execution/)).toBeTruthy();
  });

  it('keeps update controls exclusive to administrators', async () => {
    const publicView = await renderRoute('/pipeline');
    expect(screen.queryByRole('button', { name: 'Update data' })).toBeNull();
    publicView.unmount();

    harness.administrator = true;
    await renderRoute('/pipeline');
    expect(screen.getByRole('button', { name: 'Update data' })).toBeTruthy();
  });

  it('renders the manual without relying on dashboard snapshot availability', async () => {
    harness.snapshot = false;
    await renderRoute('/manual');

    expect(screen.getByRole('heading', { name: 'How the aviation data journey works.' })).toBeTruthy();
    expect(screen.getByRole('heading', { name: 'Project Repository' })).toBeTruthy();
    expect(screen.getByText(/redistribution rights have been approved/i)).toBeTruthy();
  });

  it('navigates the manual chapters with accessible in-page links', async () => {
    await renderRoute('/manual');
    const chapter = screen.getByRole('link', { name: /10 CI\/CD and Deployment/i });

    expect(chapter.getAttribute('href')).toBe('#flight-manual-10');
    fireEvent.click(chapter);

    expect(chapter.getAttribute('aria-current')).toBe('location');
    expect(screen.getByRole('heading', { name: 'CI/CD and Deployment' })).toBeTruthy();
    expect(screen.getByText(/Vercel hosting and the final GitHub Actions deployment workflow are planned/i)).toBeTruthy();
  });
});

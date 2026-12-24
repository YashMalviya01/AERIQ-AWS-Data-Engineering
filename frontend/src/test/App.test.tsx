import { render, screen } from '@testing-library/react';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { createQueryClient } from '../api/queryClient';
import { App } from '../app/App';

vi.mock('../api/queries', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api/queries')>();
  const { ApiClientError: ClientError } =
    await vi.importActual<typeof import('../api/client')>('../api/client');
  return {
    ...actual,
    useApiHealth: () => ({
      isPending: false,
      data: undefined,
      error: new ClientError('API base URL is not configured.', 'configuration'),
    }),
    useDashboardSnapshot: () => ({
      isPending: false,
      isFetching: false,
      isRefetchError: false,
      data: undefined,
      error: new ClientError(
        'Dashboard has not been published.',
        'http',
        503,
        'DASHBOARD_NOT_READY',
      ),
      refetch: vi.fn(),
    }),
    useLatestPipelineExecution: () => ({
      isPending: false,
      data: undefined,
      error: new ClientError('Pipeline is unavailable.', 'configuration'),
    }),
  };
});

describe('application entry point', () => {
  it('renders the overview structure when live data is unavailable', async () => {
    render(
      <QueryClientProvider client={createQueryClient()}>
        <MemoryRouter initialEntries={['/']}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(
      await screen.findByRole('heading', { name: 'Global Overview' }),
    ).toBeTruthy();
    expect(screen.getByRole('heading', { name: 'Aircraft status' })).toBeTruthy();
    expect(screen.getByRole('heading', { name: 'Geographic overview' })).toBeTruthy();
    expect(
      screen.getByText(/Loading the shared dashboard snapshot|No public snapshot is available/),
    ).toBeTruthy();
  });
});

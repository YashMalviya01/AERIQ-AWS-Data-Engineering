import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { onlineManager, QueryClientProvider } from '@tanstack/react-query';
import { apiClient, ApiClientError } from '../api/client';
import { createQueryClient } from '../api/queryClient';
import { isSnapshotLoading, useDashboardSnapshot } from '../api/queries';
import { parseDashboardSnapshot } from '../api/snapshot';
import { SnapshotQueryStatus } from '../components/ui/SnapshotQueryStatus';
import { KPICard } from '../components/analytics/KPICard';
import { getSnapshotAge, getSnapshotFreshness } from '../lib/snapshotFormat';
import { useSnapshotClock } from '../lib/snapshotClock';
import { dashboardSnapshot } from './fixtures';

function Consumer() {
  const query = useDashboardSnapshot();
  return <>
    <SnapshotQueryStatus query={query} />
    <KPICard loading={isSnapshotLoading(query)} title="Observed aircraft" value={query.data?.data.overview.metrics.aircraft_observed} />
    <button onClick={() => void query.refetch()}>Retry</button>
  </>;
}
afterEach(() => { onlineManager.setOnline(true); vi.useRealTimers(); });

describe('Batch 5A reliability', () => {
  it('uses the same valid contract fixture as the Python publisher and API', () => {
    expect(parseDashboardSnapshot(dashboardSnapshot)).toEqual(dashboardSnapshot);
    const nulls = structuredClone(dashboardSnapshot);
    Object.assign(nulls.data.overview.metrics, { aircraft_observed: null, airborne: null, grounded: null, unknown_status: null });
    nulls.data.radar.positions = [];
    expect(parseDashboardSnapshot(nulls).data.overview.metrics.aircraft_observed).toBeNull();
  });

  it.each([
    (s: typeof dashboardSnapshot) => { s.data.radar.positions[0].latitude = 91; },
    (s: typeof dashboardSnapshot) => { s.data.pipeline.execution_id = 'different'; },
    (s: typeof dashboardSnapshot) => { s.data.overview.metrics.airborne = 9; },
    (s: typeof dashboardSnapshot) => { s.data.traffic.daily = [{}] as never; },
  ])('rejects invalid shared-contract fields and semantic invariants', (mutate) => {
    const snapshot = structuredClone(dashboardSnapshot);
    mutate(snapshot);
    expect(() => parseDashboardSnapshot(snapshot)).toThrow(ApiClientError);
  });

  it('replaces delayed skeletons and reuses a stale cached snapshot on remount', async () => {
    let resolve!: (value: typeof dashboardSnapshot) => void;
    const get = vi.spyOn(apiClient, 'get').mockImplementation(() => new Promise((done) => { resolve = done as typeof resolve; }));
    const client = createQueryClient();
    const view = render(<QueryClientProvider client={client}><Consumer /></QueryClientProvider>);
    expect(screen.getByRole('status', { name: 'Loading Observed aircraft' })).toBeTruthy();
    await act(async () => resolve(dashboardSnapshot));
    await waitFor(() => expect(screen.queryByRole('status', { name: 'Loading Observed aircraft' })).toBeNull());
    expect(screen.getByLabelText('Observed aircraft: 1')).toBeTruthy();
    view.unmount();
    client.setQueryData(['aeriq-api', 'dashboard', 'latest'], dashboardSnapshot, { updatedAt: Date.now() - 600_000 });
    render(<QueryClientProvider client={client}><Consumer /></QueryClientProvider>);
    expect(screen.getByLabelText('Observed aircraft: 1')).toBeTruthy();
    expect(get).toHaveBeenCalledTimes(1);
  });

  it('explains paused initial requests without an indefinite skeleton', async () => {
    onlineManager.setOnline(false);
    const get = vi.spyOn(apiClient, 'get').mockResolvedValue(dashboardSnapshot);
    const client = createQueryClient();
    const view = render(<QueryClientProvider client={client}><Consumer /></QueryClientProvider>);
    expect(screen.getByText('Snapshot request paused')).toBeTruthy();
    expect(screen.queryByRole('status', { name: 'Loading Observed aircraft' })).toBeNull();
    expect(get).not.toHaveBeenCalled();
    view.unmount(); client.clear();
  });

  it('shows invalid responses as validation errors, then recovers on explicit retry', async () => {
    const get = vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ schema_version: 'invalid' }).mockResolvedValue(dashboardSnapshot);
    render(<QueryClientProvider client={createQueryClient()}><Consumer /></QueryClientProvider>);
    expect(await screen.findByText('Snapshot validation failed')).toBeTruthy();
    expect(screen.queryByRole('status', { name: 'Loading Observed aircraft' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    await waitFor(() => expect(screen.getByLabelText('Observed aircraft: 1')).toBeTruthy());
    expect(get).toHaveBeenCalledTimes(2);
  });

  it('retains validated values when a manual refresh is invalid', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce(dashboardSnapshot).mockResolvedValue({ bad: true });
    render(<QueryClientProvider client={createQueryClient()}><Consumer /></QueryClientProvider>);
    await screen.findByLabelText('Observed aircraft: 1');
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    await screen.findByText('Snapshot validation failed');
    expect(screen.getByText(/previously validated snapshot remains visible/)).toBeTruthy();
    expect(screen.getByLabelText('Observed aircraft: 1')).toBeTruthy();
  });

  it('updates freshness and age with a shared clock and cleans up its timer', () => {
    vi.useFakeTimers();
    const generated = '2026-12-23T00:00:00Z';
    vi.setSystemTime(new Date(generated).getTime() + 295_000);
    function Clock() {
      const now = useSnapshotClock();
      return <output>{getSnapshotFreshness(generated, now)} {getSnapshotAge(generated, now)}</output>;
    }
    const get = vi.spyOn(apiClient, 'get');
    const view = render(<><Clock /><Clock /></>);
    expect(screen.getAllByText('FRESH 4m old')).toHaveLength(2);
    expect(vi.getTimerCount()).toBe(1);
    act(() => { vi.advanceTimersByTime(15_000); });
    expect(screen.getAllByText('AGING 5m old')).toHaveLength(2);
    expect(get).not.toHaveBeenCalled();
    view.unmount();
    expect(vi.getTimerCount()).toBe(0);
  });
});

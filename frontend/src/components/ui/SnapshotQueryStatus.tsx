import { ApiClientError } from '../../api/client';
import type { DashboardSnapshot } from '../../types/api';
import { StatusNotice } from './StatusNotice';

export function SnapshotQueryStatus({ query }: { query: {
  data?: DashboardSnapshot; fetchStatus?: string; error?: unknown;
} }) {
  if (query.fetchStatus === 'paused') return (
    <StatusNotice title="Snapshot request paused">
      {`The request is paused while the connection is unavailable. ${query.data
        ? 'The previously validated snapshot remains visible.'
        : 'No snapshot has loaded yet.'} Reconnect and select Refresh to retry.`}
    </StatusNotice>
  );
  if (query.error instanceof ApiClientError) {
    const invalid = query.error.kind === 'invalid_snapshot' || query.error.code === 'DASHBOARD_UNAVAILABLE';
    return <StatusNotice title={invalid ? 'Snapshot validation failed' : 'Snapshot request failed'}>
      {`${invalid ? 'The response did not satisfy the dashboard contract.' : query.error.message} ${query.data ? 'The previously validated snapshot remains visible.' : 'Snapshot data is unavailable.'}`}
    </StatusNotice>;
  }
  const unavailable = Object.entries(query.data?.data.documentation.availability ?? {})
    .filter(([, value]) => value !== 'available').map(([key]) => key);
  return unavailable.length ? <StatusNotice title="Public data availability">
    {`Unavailable under the recorded publication permissions: ${unavailable.join(', ')}. Unavailable metrics are not zero activity.`}
  </StatusNotice> : null;
}

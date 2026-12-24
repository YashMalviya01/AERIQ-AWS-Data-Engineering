const FRESHNESS_WINDOW_MS = 5 * 60 * 1000;

export function formatSnapshotTimestamp(timestamp: string | null): string {
  if (!timestamp || !Number.isFinite(Date.parse(timestamp))) {
    return 'Unavailable';
  }

  const formatted = new Intl.DateTimeFormat('en-US', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'UTC',
  }).format(new Date(timestamp));

  return `${formatted} UTC`;
}

export function getSnapshotFreshness(
  timestamp: string | null,
  now = Date.now(),
): 'FRESH' | 'AGING' | 'UNAVAILABLE' {
  if (!timestamp || !Number.isFinite(Date.parse(timestamp))) {
    return 'UNAVAILABLE';
  }

  if (Date.parse(timestamp) > now) return 'UNAVAILABLE';

  return now - Date.parse(timestamp) <= FRESHNESS_WINDOW_MS
    ? 'FRESH'
    : 'AGING';
}

export function getSnapshotAge(timestamp: string | null, now = Date.now()): string {
  if (!timestamp || !Number.isFinite(Date.parse(timestamp))) return 'Unavailable';
  const seconds = Math.floor((now - Date.parse(timestamp)) / 1000);
  if (seconds < 0) return 'Future timestamp — check clock';
  if (seconds < 60) return `${seconds}s old`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m old`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h old`;
  return `${Math.floor(seconds / 86400)}d old`;
}

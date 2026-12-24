import type { OverviewMetrics } from '../types/api';

export const AIRCRAFT_STATUS_COLORS = {
  airborne: '#4B9876',
  grounded: '#FFAD00',
  unknown: '#667580',
} as const;

/** Use the published, reconciled total; never infer unavailable counts as zero. */
export function aircraftStatusData(metrics: OverviewMetrics | undefined) {
  if (!metrics) return null;
  const counts = [metrics.aircraft_observed, metrics.airborne, metrics.grounded, metrics.unknown_status];
  if (!counts.every((value): value is number => typeof value === 'number' && Number.isFinite(value) && Number.isInteger(value) && value >= 0)) return null;
  const [total, airborne, grounded, unknown] = counts;
  if (airborne + grounded + unknown !== total) return null;
  return {
    total,
    rows: [
      { name: 'Airborne', count: airborne, color: AIRCRAFT_STATUS_COLORS.airborne },
      { name: 'Grounded', count: grounded, color: AIRCRAFT_STATUS_COLORS.grounded },
      { name: 'Unknown status', count: unknown, color: AIRCRAFT_STATUS_COLORS.unknown },
    ].map(row => ({ ...row, percentage: total > 0 ? row.count / total * 100 : null })),
  };
}

import type { TrajectoryPoint } from '../types/api';
import { normalizeIcao24 } from './aircraftIntelligence';
import { validCoordinates } from './radarGeometry';

// Conservative display continuity guards, not inferred flight routes or speeds.
export const MAX_TRAIL_GAP_MS = 120_000;
export const MAX_TRAIL_JUMP_KM = 100;
export interface HistoricalTrail {
  icao24: string;
  selected: boolean;
  points: Array<{ lat: number; lng: number; alt: number }>;
  colors: string[];
  color: string;
  observations: TrajectoryPoint[];
}
function distanceKm(a: TrajectoryPoint, b: TrajectoryPoint) {
  const rad = Math.PI / 180;
  const h = Math.sin((b.latitude - a.latitude) * rad / 2) ** 2 +
    Math.cos(a.latitude * rad) * Math.cos(b.latitude * rad) * Math.sin((b.longitude - a.longitude) * rad / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(Math.min(1, h)));
}
/** Connect only consecutive valid observations of the same ICAO, within continuity guards. */
export function buildHistoricalTrails(points: readonly TrajectoryPoint[], selectedIcao24: string | null): HistoricalTrail[] {
  const groups = new Map<string, TrajectoryPoint[]>();
  for (const point of points) {
    const id = normalizeIcao24(point.icao24);
    if (!id) continue;
    const group = groups.get(id) ?? [];
    group.push(point); groups.set(id, group);
  }
  const trails: HistoricalTrail[] = [];
  for (const [icao24, observations] of groups) {
    // Invalid timestamps cannot be ordered safely: withhold this aircraft's line.
    if (observations.some(point => !Number.isFinite(Date.parse(point.observed_at)))) continue;
    const ordered = [...observations].sort((a, b) => Date.parse(a.observed_at) - Date.parse(b.observed_at));
    // Conflicting coordinates at one instant cannot define a reliable track.
    const conflicts = ordered.some((point, index) => index > 0 && Date.parse(point.observed_at) === Date.parse(ordered[index - 1].observed_at) &&
      (point.latitude !== ordered[index - 1].latitude || point.longitude !== ordered[index - 1].longitude));
    if (conflicts) continue;
    const first = Date.parse(ordered[0].observed_at), last = Date.parse(ordered.at(-1)!.observed_at);
    const selected = icao24 === normalizeIcao24(selectedIcao24);
    let chunk: TrajectoryPoint[] = [];
    const flush = () => {
      const colorAt = (time: number) => {
        const recency = last === first ? 1 : (time - first) / (last - first);
        return `rgba(${selected ? '190,239,214' : '139,194,166'},${((selected ? 0.35 : 0.16) + recency * 0.62).toFixed(3)})`;
      };
      // Fat-line vertex gradients discard alpha in the installed renderer.
      // At most six continuous opacity bands preserve fading and thin pixel strokes
      // without creating one geometry/material for every observation pair.
      const bands = Math.min(6, chunk.length - 1);
      for (let band = 0; band < bands; band++) {
        const start = Math.floor(band * (chunk.length - 1) / bands);
        const end = Math.floor((band + 1) * (chunk.length - 1) / bands);
        const section = chunk.slice(start, end + 1);
        trails.push({
          icao24, selected, observations: section,
          points: section.map(p => ({ lat: p.latitude, lng: p.longitude, alt: selected ? 0.027 : 0.023 })),
          colors: section.map(p => colorAt(Date.parse(p.observed_at))),
          color: colorAt((Date.parse(section[0].observed_at) + Date.parse(section.at(-1)!.observed_at)) / 2),
        });
      }
      chunk = [];
    };
    for (const point of ordered) {
      if (!validCoordinates(point)) { flush(); continue; }
      const previous = chunk.at(-1);
      if (previous) {
        const gap = Date.parse(point.observed_at) - Date.parse(previous.observed_at);
        if (gap === 0 && point.latitude === previous.latitude && point.longitude === previous.longitude) continue;
        if (gap <= 0 || gap > MAX_TRAIL_GAP_MS || distanceKm(previous, point) > MAX_TRAIL_JUMP_KM) flush();
      }
      chunk.push(point);
    }
    flush();
  }
  return trails;
}

/** Historical aircraft need not exist in the latest-position sample. */
export function filterHistoricalPoints(points: readonly TrajectoryPoint[], matchingIcaos: ReadonlySet<string>, filtersActive: boolean) {
  return filtersActive ? points.filter(p => matchingIcaos.has(normalizeIcao24(p.icao24))) : [...points];
}

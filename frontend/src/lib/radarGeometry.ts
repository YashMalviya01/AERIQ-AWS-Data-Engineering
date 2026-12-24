import type { AircraftPosition } from '../types/api';
import type { RadarCameraPreset } from '../types/radarVisualization';
import { normalizeIcao24 } from './aircraftIntelligence';

export const CAMERA_POSITIONS: Record<RadarCameraPreset, { lat: number; lng: number; altitude: number }> = {
  global: { lat: 18, lng: 10, altitude: 1.65 },
  asia: { lat: 25, lng: 105, altitude: 1.25 },
  europe: { lat: 50, lng: 16, altitude: 1.2 },
  'north-america': { lat: 38, lng: -98, altitude: 1.35 },
  'south-america': { lat: -22, lng: -58, altitude: 1.35 },
  africa: { lat: 2, lng: 20, altitude: 1.35 },
  'middle-east': { lat: 28, lng: 44, altitude: 1.25 },
  oceania: { lat: -25, lng: 145, altitude: 1.35 },
};
export function fitGlobeAltitude(width: number, height: number) {
  return Math.max(1.65, 1.12 / (Math.sin(25 * Math.PI / 180) * Math.min(1, Math.max(0.25, width / height))) - 1);
}
export function validHeading(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 360;
}
export function validCoordinates(position: { latitude: number; longitude: number }) {
  return Number.isFinite(position.latitude) && Number.isFinite(position.longitude) &&
    Math.abs(position.latitude) <= 90 && Math.abs(position.longitude) <= 180;
}
/** Spatial sampling affects rendering only. Published counts and lists stay intact. */
export function declutterAircraft(positions: readonly AircraftPosition[], zoom: number, selected: string | null) {
  const cells = new Map<string, AircraftPosition>();
  const degrees = zoom === 0 ? 4 : zoom === 1 ? 1 : 0.2;
  const chosen = normalizeIcao24(selected);
  const valid = positions.filter(validCoordinates);
  for (const point of valid) {
    const key = `${Math.floor(point.latitude / degrees)}:${Math.floor(point.longitude / degrees)}`;
    if (!cells.has(key) || normalizeIcao24(point.icao24) === chosen) cells.set(key, point);
  }
  const candidates = [...cells.values()];
  const budget = zoom === 0 ? 240 : zoom === 1 ? 500 : 900;
  const stride = Math.max(1, candidates.length / budget);
  const result = candidates.filter((_, index) => Math.floor(index / stride) !== Math.floor((index - 1) / stride)).slice(0, budget);
  const selection = valid.find((point) => normalizeIcao24(point.icao24) === chosen);
  if (selection && !result.includes(selection)) {
    if (result.length >= budget) result.pop();
    result.push(selection);
  }
  return result;
}

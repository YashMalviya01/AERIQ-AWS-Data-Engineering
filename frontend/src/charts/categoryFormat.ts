import type { AirportRecord, RegionDirectoryRecord } from '../types/api';

/** Codes are used only when published airport metadata verifies the relationship. */
export function regionCategory(regionId: string, regions: readonly RegionDirectoryRecord[], airports: readonly AirportRecord[] = []) {
  const region = regions.find((row) => row.region_id === regionId);
  const airport = airports.find((row) => row.iata_code === regionId || row.icao_code === regionId);
  const city = region?.city || airport?.municipality;
  const iata = airport?.iata_code;
  const fullName = region?.region_name || airport?.airport_name || regionId;
  return {
    label: city ? (iata ? `${city} (${iata})` : city) : (iata || regionId || 'Unspecified region'),
    fullLabel: [fullName, city, iata].filter(Boolean).join(' · '),
  };
}

export function categoryChartHeight(count: number) {
  return Math.max(176, count * 34 + 44);
}

export function categoryAxisWidth(width: number) {
  return width < 400 ? 108 : width < 600 ? 138 : 170;
}

/** Shorten only the displayed tick, preserving the verified code and full title. */
export function categoryTickLabel(label: string, width: number) {
  const limit = Math.max(8, Math.floor((width - 14) / 6));
  if (label.length <= limit) return label;
  const suffix = label.match(/ (\([A-Z0-9]{3}\))$/)?.[0] ?? '';
  return `${label.slice(0, Math.max(2, limit - suffix.length - 1)).trimEnd()}…${suffix}`;
}

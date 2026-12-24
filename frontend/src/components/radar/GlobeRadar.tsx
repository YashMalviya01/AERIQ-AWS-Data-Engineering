import { buildHistoricalTrails, type HistoricalTrail } from '../../lib/historicalTrails';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import Globe from 'react-globe.gl';
import { useElementSize } from '../../hooks/useElementSize';
import { useVisibleAnimation } from '../../hooks/useVisibleAnimation';
import { CAMERA_POSITIONS, declutterAircraft, fitGlobeAltitude, validCoordinates, validHeading } from '../../lib/radarGeometry';
import { feature } from 'topojson-client';
import worldTopology from 'world-atlas/countries-110m.json';
import type {
  AircraftPosition,
  AirportRecord,
  AirportRoute,
  TrajectoryPoint,
} from '../../types/api';
import type { RadarCameraPreset, RadarLayerVisibility } from '../../types/radarVisualization';
import { normalizeIcao24 } from '../../lib/aircraftIntelligence';

interface GlobeMethods {
  pointOfView: {
    (): { lat: number; lng: number; altitude: number };
    (position: { lat: number; lng: number; altitude: number }, duration?: number): void;
  };
  controls: () => {
    autoRotate: boolean;
    autoRotateSpeed: number;
    enableZoom: boolean;
    enableRotate: boolean;
    enablePan: boolean;
    enableDamping: boolean;
    minDistance: number;
    maxDistance: number;
  };
  pauseAnimation: () => void;
  resumeAnimation: () => void;
  renderer: () => { domElement: HTMLCanvasElement; setPixelRatio: (ratio: number) => void };
}

type GlobeFeature = {
  type: 'Feature';
  geometry: {
    type: string;
    coordinates: unknown;
  };
  properties: Record<string, unknown>;
};

interface MarkerData {
  kind: 'aircraft' | 'airport';
  lat: number;
  lng: number;
  altitude: number;
  radius: number;
  color: string;
  label: string;
  selected?: boolean;
  showLabel?: boolean;
  heading?: number;
  position?: AircraftPosition;
  airport?: AirportRecord;
}

interface GlobeRadarProps {
  cameraPreset: RadarCameraPreset;
  resetRequest?: number;
  layers: RadarLayerVisibility;
  positions: readonly AircraftPosition[];
  routes: readonly AirportRoute[];
  airports: readonly AirportRecord[];
  trajectories: readonly TrajectoryPoint[];
  selectedIcao24: string | null;
  onSelectAircraft: (icao24: string) => void;
  onSelectAirport: (airport: AirportRecord) => void;
  reducedMotion: boolean;
}

export default function GlobeRadar({
  cameraPreset,
  resetRequest = 0,
  layers,
  positions,
  routes,
  airports,
  trajectories,
  selectedIcao24,
  onSelectAircraft,
  onSelectAirport,
  reducedMotion,
}: GlobeRadarProps) {
  const globeRef = useRef<GlobeMethods | null>(null);
  const cameraReadoutRef = useRef<HTMLOutputElement>(null);
  const fittedSizeRef = useRef({ width: 0, height: 0 });
  const { ref: containerRef, width, height } = useElementSize<HTMLDivElement>();
  const visibility = useVisibleAnimation<HTMLElement>();
  const [ready, setReady] = useState(false);
  const [zoom, setZoom] = useState(0);
  const moveCamera = useCallback(() => {
    const position = CAMERA_POSITIONS[cameraPreset];
    globeRef.current?.pointOfView({ ...position, altitude: cameraPreset === 'global' ? fitGlobeAltitude(width, height) : position.altitude }, reducedMotion ? 0 : 700);
  }, [cameraPreset, height, reducedMotion, width]);

  const countryFeatures = useMemo(() => {
    const topology = worldTopology as unknown as {
      objects: { countries: Parameters<typeof feature>[1] };
    };
    const collection = feature(
      worldTopology as unknown as Parameters<typeof feature>[0],
      topology.objects.countries,
    );
    return 'features' in collection ? collection.features as GlobeFeature[] : [collection as GlobeFeature];
  }, []);

  const renderedPositions = useMemo(
    () => declutterAircraft(positions, zoom, selectedIcao24),
    [positions, zoom, selectedIcao24],
  );

  const markers = useMemo<MarkerData[]>(() => {
    const result: MarkerData[] = [];
    {
      for (const position of renderedPositions) {
        const selected =
          normalizeIcao24(position.icao24) === normalizeIcao24(selectedIcao24);
        if (!layers.markers && !selected) continue;
        result.push({
          kind: 'aircraft',
          selected,
          heading: validHeading(position.track_degrees) ? position.track_degrees : undefined,
          lat: position.latitude,
          lng: position.longitude,
          altitude: selected ? 0.055 : 0.035,
          radius: selected ? 0.32 : 0.16,
          color: selected ? '#FF6329' : '#4B9876',
          label: position.callsign ?? position.icao24,
          position,
        });
      }
    }
    if (layers.airports) {
      const cells = new Set<string>();
      const spacing = zoom === 0 ? 6 : zoom === 1 ? 2 : 0.3;
      for (const airport of airports.filter(validCoordinates)) {
        const cell = `${Math.floor(airport.latitude / spacing)}:${Math.floor(airport.longitude / spacing)}`;
        if (cells.has(cell)) continue;
        cells.add(cell);
        if (cells.size > (zoom === 0 ? 120 : zoom === 1 ? 240 : 480)) break;
        result.push({
          kind: 'airport',
          lat: airport.latitude,
          lng: airport.longitude,
          altitude: 0.025,
          radius: 0.12,
          color: '#B9A17B',
          label: airport.iata_code ?? airport.icao_code ?? airport.airport_name,
          airport,
        });
      }
    }
    const labelCells = new Set<string>();
    // Labels use a coarser grid than symbols; selected labels always take priority.
    for (const marker of [...result].sort((a, b) => Number(b.selected) - Number(a.selected))) {
      const spacing = zoom === 2 ? 3 : 9;
      const cell = `${Math.floor(marker.lat / spacing)}:${Math.floor(marker.lng / spacing)}`;
      marker.showLabel = Boolean(marker.selected) || zoom > 0 && !labelCells.has(cell);
      if (marker.showLabel) labelCells.add(cell);
    }
    return result;
  }, [airports, layers.airports, layers.markers, renderedPositions, selectedIcao24, zoom]);

  const routeArcs = useMemo(
    () =>
      layers.routes
        ? routes
            .filter(
              (route) =>
                Number.isFinite(route.departure_latitude) &&
                Number.isFinite(route.departure_longitude) &&
                Number.isFinite(route.arrival_latitude) &&
                Number.isFinite(route.arrival_longitude),
            )
            .map((route) => ({
              startLat: route.departure_latitude,
              startLng: route.departure_longitude,
              endLat: route.arrival_latitude,
              endLng: route.arrival_longitude,
              label: `${route.departure_airport_name ?? route.departure_code} (${route.departure_code}) to ${route.arrival_airport_name ?? route.arrival_code} (${route.arrival_code}): ${route.sampled_flight_observations} sampled observations, ${route.unique_aircraft} unique observed aircraft; airport connection, not an aircraft track`,
              color: '#B9A17B',
            }))
        : [],
    [layers.routes, routes],
  );

  const trailPaths = useMemo(
    () => layers.trails ? buildHistoricalTrails(trajectories, selectedIcao24) : [],
    [layers.trails, trajectories, selectedIcao24],
  );

  const densityPositions = useMemo(() => layers.density ? positions.filter(validCoordinates) : [], [layers.density, positions]);
  useEffect(() => { if (ready) moveCamera(); }, [ready, cameraPreset, resetRequest, reducedMotion]);
  useEffect(() => {
    // A preset/reset transition owns its target. Only an actual size change may
    // refit altitude; otherwise an immediate refit would cancel that transition.
    if (fittedSizeRef.current.width === width && fittedSizeRef.current.height === height) return;
    fittedSizeRef.current = { width, height };
    if (!ready || cameraPreset !== 'global' || selectedIcao24) return;
    const camera = globeRef.current?.pointOfView();
    if (camera) globeRef.current?.pointOfView({ ...camera, altitude: fitGlobeAltitude(width, height) }, 0);
  }, [ready, width, height, cameraPreset, selectedIcao24]);
  useEffect(() => {
    if (!ready) return;
    if (visibility.active) globeRef.current?.resumeAnimation();
    else globeRef.current?.pauseAnimation();
    return () => globeRef.current?.pauseAnimation();
  }, [ready, visibility.active]);

  useEffect(() => {
    if (!globeRef.current) return;
    if (selectedIcao24) {
      const position = positions.find(
        (item) => normalizeIcao24(item.icao24) === normalizeIcao24(selectedIcao24),
      );
      if (position) {
        globeRef.current.pointOfView(
          { lat: position.latitude, lng: position.longitude, altitude: 1.05 },
          reducedMotion ? 0 : 900,
        );
      }
    }
  }, [ready, reducedMotion, selectedIcao24, positions]);

  const makeMarker = useCallback((marker: MarkerData) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = `globe-marker globe-marker--${marker.kind}${marker.selected ? ' globe-marker--selected' : ''}`;
    button.setAttribute('aria-label', `${marker.kind === 'aircraft' ? 'Select aircraft' : 'Inspect airport'} ${marker.label}`);
    button.title = marker.label;
    button.innerHTML = marker.kind === 'aircraft'
      ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10.5 9 2 14v2l8.5-2V20L8 22v1l4-1 4 1v-1l-2.5-2v-6l8.5 2v-2l-8.5-5V3a1.5 1.5 0 0 0-3 0Z"/></svg>'
      : '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>';
    if (marker.heading !== undefined) (button.firstChild as SVGElement).style.transform = `rotate(${marker.heading}deg)`;
    if (marker.selected || layers.labels && marker.showLabel) {
      const text = document.createElement('span');
      text.className = 'globe-marker__label';
      text.textContent = marker.label;
      button.append(text);
    }
    button.onclick = () => {
      if (marker.position) onSelectAircraft(marker.position.icao24);
      if (marker.airport) onSelectAirport(marker.airport);
    };
    return button;
  }, [layers.labels, onSelectAircraft, onSelectAirport, zoom]);
  const zoomCamera = (factor: number) => {
    const camera = globeRef.current?.pointOfView();
    if (camera) globeRef.current?.pointOfView({ ...camera, altitude: Math.max(0.35, Math.min(6, camera.altitude * factor)) }, reducedMotion ? 0 : 250);
  };

  return <figure className="radar-globe" ref={visibility.ref}>
    <div className="radar-globe__viewport" ref={containerRef} aria-label="Interactive Earth: drag to rotate, scroll or use controls to zoom">
    {width > 0 && height > 0 && <Globe
      ref={globeRef as never}
      width={width}
      height={height}
      globeImageUrl="/earth/blue-marble.jpg"
      backgroundColor="#14232e"
      atmosphereColor="#a8c4d0"
      atmosphereAltitude={0.11}
      animateIn={false}
      rendererConfig={{ antialias: true, alpha: false }}
      onGlobeReady={() => {
        const controls = globeRef.current?.controls();
        if (controls) {
          controls.autoRotate = false;
          controls.enableZoom = true;
          controls.enableRotate = true;
          controls.enablePan = false;
          controls.enableDamping = !reducedMotion;
          controls.minDistance = 125;
          controls.maxDistance = 700;
        }
        globeRef.current?.renderer().setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
        setReady(true);
      }}
      onZoom={({ lat, lng, altitude }: { lat: number; lng: number; altitude: number }) => {
        setZoom(altitude < 0.9 ? 2 : altitude < 1.8 ? 1 : 0);
        if (cameraReadoutRef.current) cameraReadoutRef.current.value = `Center ${lat.toFixed(1)}°, ${lng.toFixed(1)}°`;
      }}
      polygonsData={countryFeatures}
      polygonGeoJsonGeometry={(country: GlobeFeature) => country.geometry}
      polygonAltitude={0.001}
      polygonCapColor={() => 'rgba(0,0,0,0)'}
      polygonSideColor={() => 'rgba(0,0,0,0)'}
      polygonStrokeColor={() => 'rgba(205,221,219,0.24)'}
      polygonsTransitionDuration={0}
      htmlElementsData={markers}
      htmlLat={(marker: MarkerData) => marker.lat}
      htmlLng={(marker: MarkerData) => marker.lng}
      htmlAltitude={0.018}
      htmlElement={makeMarker}
      htmlTransitionDuration={0}
      arcsData={routeArcs}
      arcStartLat={(route: { startLat: number }) => route.startLat}
      arcStartLng={(route: { startLng: number }) => route.startLng}
      arcEndLat={(route: { endLat: number }) => route.endLat}
      arcEndLng={(route: { endLng: number }) => route.endLng}
      arcAltitude={0.12}
      arcColor={() => 'rgba(213,190,151,0.55)'}
      arcStroke={0.3}
      arcDashLength={0.25}
      arcDashGap={0.08}
      arcDashAnimateTime={0}
      arcsTransitionDuration={0}
      arcLabel={(route: { label: string }) => { const label = document.createElement('span'); label.textContent = route.label; return label.innerHTML; }}
      pathsData={trailPaths}
      pathPoints={(trail: { points: Array<{ lat: number; lng: number; alt: number }> }) => trail.points}
      pathPointLat={(point: { lat: number }) => point.lat}
      pathPointLng={(point: { lng: number }) => point.lng}
      pathPointAlt={(point: { alt: number }) => point.alt}
      pathColor={(trail: HistoricalTrail) => trail.color}
      pathStroke={(trail: HistoricalTrail) => trail.selected ? 1.6 : 1.0}
      pathDashLength={1}
      pathDashGap={0}
      pathTransitionDuration={0}
      pathResolution={0.2}
      pathDashAnimateTime={0}
      hexBinPointsData={densityPositions}
      hexBinPointLat="latitude"
      hexBinPointLng="longitude"
      hexBinResolution={3}
      hexAltitude={({ points }: { points: unknown[] }) => Math.min(0.08, 0.006 + Math.sqrt(points.length) * 0.006)}
      hexTopColor={() => 'rgba(255,173,0,0.72)'}
      hexSideColor={() => 'rgba(185,161,123,0.35)'}
      hexLabel={({ points }: { points: unknown[] }) => `${points.length} sampled observed positions (not unique flights)`}
      hexTransitionDuration={0}
    />}
    <div className="radar-globe__zoom" role="group" aria-label="Globe zoom controls">
      <button onClick={() => zoomCamera(0.75)} aria-label="Zoom in on globe" type="button">+</button>
      <button onClick={() => zoomCamera(1.3)} aria-label="Zoom out of globe" type="button">−</button>
    </div>
    </div>
    <figcaption>
      <output aria-label="Globe camera center, latitude and longitude" ref={cameraReadoutRef} />
      <span>Earth: NASA GSFC · Reto Stöckli / Robert Simmon · <a href="/earth/ATTRIBUTION.txt">asset credits</a></span>
      <span>{renderedPositions.length} of {positions.length} positions after spatial decluttering and display limits. Zoom in for detail; full records remain in the aircraft list.</span>
    </figcaption>
  </figure>;
}

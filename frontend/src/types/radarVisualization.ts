export type RadarVisualizationMode =
  | 'all-aircraft'
  | 'flight-trails'
  | 'route-network'
  | 'airports'
  | 'traffic-density';

export type RadarCameraPreset =
  | 'global'
  | 'asia'
  | 'europe'
  | 'north-america'
  | 'south-america'
  | 'africa'
  | 'middle-east'
  | 'oceania';

export interface RadarLayerVisibility {
  markers: boolean;
  trails: boolean;
  routes: boolean;
  airports: boolean;
  labels: boolean;
  density: boolean;
}

export interface RadarVisualizationState {
  renderer: 'coordinate-map' | 'globe-3d';
  mode: RadarVisualizationMode;
  cameraPreset: RadarCameraPreset;
  layers: RadarLayerVisibility;
  selectedAircraftIcao24: string | null;
}

export const RADAR_MODE_OPTIONS: ReadonlyArray<{
  value: RadarVisualizationMode;
  label: string;
}> = [
  { value: 'all-aircraft', label: 'All Aircraft' },
  { value: 'flight-trails', label: 'Flight Trails' },
  { value: 'route-network', label: 'Route Network' },
  { value: 'airports', label: 'Airports' },
  { value: 'traffic-density', label: 'Traffic Density' },
];

export const RADAR_CAMERA_OPTIONS: ReadonlyArray<{
  value: RadarCameraPreset;
  label: string;
}> = [
  { value: 'global', label: 'Global' },
  { value: 'asia', label: 'Asia' },
  { value: 'europe', label: 'Europe' },
  { value: 'north-america', label: 'North America' },
  { value: 'south-america', label: 'South America' },
  { value: 'africa', label: 'Africa' },
  { value: 'middle-east', label: 'Middle East' },
  { value: 'oceania', label: 'Oceania' },
];

import {
  Activity,
  BookOpen,
  ChartNoAxesCombined,
  Globe,
  MapPinned,
  Plane,
  Radar,
  Workflow,
  type LucideIcon,
} from 'lucide-react';

export type AccentToken =
  | 'global-overview'
  | 'flight-radar'
  | 'aircraft-explorer'
  | 'traffic-analytics'
  | 'regional-intelligence'
  | 'operational-intelligence'
  | 'pipeline-monitoring'
  | 'flight-manual';

export interface PageRoute {
  path: string;
  name: string;
  description: string;
  icon: LucideIcon;
  accent: AccentToken;
}

export const PAGE_ROUTES = [
  {
    path: '/',
    name: 'Global Overview',
    description: 'A sampled regional view of observed aviation activity and network coverage.',
    icon: Globe,
    accent: 'global-overview',
  },
  {
    path: '/radar',
    name: 'Flight Radar',
    description: 'Explore flight activity across the global airspace.',
    icon: Radar,
    accent: 'flight-radar',
  },
  {
    path: '/aircraft',
    name: 'Aircraft Explorer',
    description: 'Browse aircraft and their recorded operating history.',
    icon: Plane,
    accent: 'aircraft-explorer',
  },
  {
    path: '/traffic',
    name: 'Traffic Analytics',
    description: 'Analyze observed traffic patterns across available regions and time periods.',
    icon: ChartNoAxesCombined,
    accent: 'traffic-analytics',
  },
  {
    path: '/regions',
    name: 'Regional Intelligence',
    description: 'Compare airport-centered monitored areas and their published traffic observations.',
    icon: MapPinned,
    accent: 'regional-intelligence',
  },
  {
    path: '/operations',
    name: 'Operational Intelligence',
    description: 'Review published aircraft, movement, and atmospheric observation metrics.',
    icon: Activity,
    accent: 'operational-intelligence',
  },
  {
    path: '/pipeline',
    name: 'Pipeline Monitoring',
    description: 'Monitor the availability of aviation data pipelines.',
    icon: Workflow,
    accent: 'pipeline-monitoring',
  },
  {
    path: '/manual',
    name: 'Flight Manual',
    description: 'Learn how to navigate the AERIQ intelligence platform.',
    icon: BookOpen,
    accent: 'flight-manual',
  },
] as const satisfies readonly PageRoute[];

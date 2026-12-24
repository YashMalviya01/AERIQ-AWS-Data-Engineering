import {
  getChartAnimation,
  chartAnimationVariants,
  chartEntranceTransition,
} from '../components/motion/AnimationPrimitives';

export {
  chartAnimationVariants,
  chartEntranceTransition,
  getChartAnimation,
};

export type ChartAnimationKind =
  | 'area'
  | 'bar'
  | 'donut'
  | 'line'
  | 'radar'
  | 'scatter';

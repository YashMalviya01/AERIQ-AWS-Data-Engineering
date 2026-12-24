import { motion, useReducedMotion } from 'motion/react';
import { Children, createContext, useContext, type ReactNode } from 'react';

const StaggerIndex = createContext(0);

export const motionDurations = {
  backdrop: 0.18,
  chartEntrance: 0.55,
  countUp: 0.8,
  gauge: 0.8,
  modal: 0.2,
  sparklineReveal: 0.8,
  staggerItem: 0.35,
} as const;

const listVariants = {
  hidden: {},
  visible: {
    transition: {
      delayChildren: 0.04,
      staggerChildren: 0.07,
    },
  },
};

const itemVariants = {
  hidden: { opacity: 0, y: 8 },
  visible: (index: number) => ({
    opacity: 1,
    y: 0,
    transition: {
      delay: 0.04 + index * 0.07,
      duration: motionDurations.staggerItem,
      ease: 'easeOut' as const,
    },
  }),
};

export const chartEntranceTransition = {
  duration: motionDurations.chartEntrance,
  ease: [0.22, 1, 0.36, 1] as const,
};

export const chartAnimationVariants = {
  hidden: { opacity: 0, y: 8 },
  visible: { opacity: 1, y: 0, transition: chartEntranceTransition },
};

interface StaggeredGridProps {
  children: ReactNode;
  className?: string;
  label?: string;
}

export function StaggeredGrid({
  children,
  className = '',
  label,
}: StaggeredGridProps) {
  const reducedMotion = useReducedMotion();

  return (
    <motion.div
      animate="visible"
      aria-label={label}
      className={`staggered-grid ${className}`.trim()}
      initial={reducedMotion ? false : 'hidden'}
      role={label ? 'group' : undefined}
      variants={listVariants}
    >
      {Children.map(children, (child, index) => (
        <StaggerIndex.Provider value={index}>{child}</StaggerIndex.Provider>
      ))}
    </motion.div>
  );
}

interface StaggerItemProps {
  children: ReactNode;
  className?: string;
}

export function StaggerItem({ children, className = '' }: StaggerItemProps) {
  const reducedMotion = useReducedMotion();
  const index = useContext(StaggerIndex);

  return (
    <motion.div
      animate="visible"
      className={className}
      initial={reducedMotion ? false : 'hidden'}
      variants={itemVariants}
      custom={index}
    >
      {children}
    </motion.div>
  );
}

export function getChartAnimation(
  kind: keyof typeof chartAnimationSettings,
  reducedMotion: boolean,
) {
  const settings = chartAnimationSettings[kind];

  return {
    animationBegin: reducedMotion ? 0 : settings.begin,
    animationDuration: reducedMotion ? 0 : settings.duration,
    animationEasing: 'ease-out' as const,
  };
}

const chartAnimationSettings = {
  area: { begin: 80, duration: 700 },
  bar: { begin: 0, duration: 650 },
  donut: { begin: 60, duration: 700 },
  line: { begin: 80, duration: 750 },
  radar: { begin: 80, duration: 700 },
  scatter: { begin: 0, duration: 650 },
} as const;

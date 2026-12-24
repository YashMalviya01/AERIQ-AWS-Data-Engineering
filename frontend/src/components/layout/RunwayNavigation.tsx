import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type MouseEvent,
} from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { motion, useAnimate, useReducedMotion } from 'motion/react';
import type { AnimationPlaybackControls } from 'motion';
import { PAGE_ROUTES } from '../../config/routes';
import {
  getTravelDirection,
  runRunwayTransition,
  type AircraftPhase,
  type RunwayAnimationDriver,
} from './runwayNavigationModel';

interface RunwayNavigationProps {
  isOpen: boolean;
  onClose: () => void;
}

type RunwayEasing = 'easeInOut' | 'easeOut' | [number, number, number, number];

const phaseLabels: Record<AircraftPhase, string> = {
  idle: 'ARRIVED AT DESTINATION',
  rotating: 'ROTATING FOR DEPARTURE',
  taxiing: 'TAXIING TO DESTINATION',
  'taking-off': 'DEPARTING RUNWAY',
  'aircraft-absent': 'AIRCRAFT IN TRANSIT',
  arriving: 'ARRIVING AT DESTINATION',
};

function CommercialAircraft() {
  return (
    <motion.svg
      aria-hidden="true"
      className="runway-aircraft"
      fill="none"
      height="52"
      initial={{ rotate: 0 }}
      viewBox="0 0 64 84"
      width="40"
      xmlns="http://www.w3.org/2000/svg"
    >
      <path
        d="M27 67 15 77l17-5 17 5-12-10v-8l21-13v-8L37 53V17c0-7-2-12-5-12s-5 5-5 12v36L6 38v8l21 13v8Z"
        fill="#f1efe7"
        stroke="#101516"
        strokeLinejoin="round"
        strokeWidth="2"
      />
      <path
        d="m27 28-21 10v8l21 13m10-31 21-10v8L37 53"
        opacity=".5"
        stroke="#667174"
        strokeWidth="1.5"
      />
      <path
        d="M18 45c-5 1-7 4-7 9 0 4 2 6 6 5l10-6V43l-9 2Zm28 0c5 1 7 4 7 9 0 4-2 6-6 5l-10-6V43l9 2Z"
        fill="#c4c9cd"
        stroke="#101516"
        strokeWidth="1.5"
      />
      <path
        d="m25 69-8 7 15-4 15 4-8-7v-8l-7 4-7-4v8Z"
        fill="#c4c9cd"
        stroke="#101516"
        strokeLinejoin="round"
        strokeWidth="1.5"
      />
      <path d="M32 9v43" stroke="#667174" strokeWidth="1" />
    </motion.svg>
  );
}

export function RunwayNavigation({ isOpen, onClose }: RunwayNavigationProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const reducedMotion = Boolean(useReducedMotion());
  const [scope, animate] = useAnimate();
  const [phase, setPhase] = useState<AircraftPhase>('idle');
  const [positionIndex, setPositionIndex] = useState(() =>
    Math.max(
      0,
      PAGE_ROUTES.findIndex((page) => page.path === location.pathname),
    ),
  );
  const [positions, setPositions] = useState<number[]>([]);
  const itemRefs = useRef<Array<HTMLLIElement | null>>([]);
  const trackRef = useRef<HTMLDivElement | null>(null);
  const currentPathRef = useRef(location.pathname);
  const pendingPathRef = useRef<string | null>(null);
  const lockedRef = useRef(false);
  const generationRef = useRef(0);
  const controlsRef = useRef<AnimationPlaybackControls[]>([]);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const timerResolveRef = useRef<(() => void) | null>(null);
  const mountedRef = useRef(true);
  const phaseRef = useRef<AircraftPhase>('idle');
  const positionRef = useRef(0);

  const updatePhase = useCallback((nextPhase: AircraftPhase) => {
    phaseRef.current = nextPhase;
    setPhase(nextPhase);
  }, []);

  const animateValue = useCallback(
    async (
      selector: string,
      values: {
        opacity?: number;
        rotate?: number;
        scale?: number;
        y?: number;
      },
      duration: number,
      ease: RunwayEasing = 'easeInOut',
    ) => {
      const target = scope.current?.querySelector(selector);
      if (!target) {
        throw new Error(`Unable to find runway animation target: ${selector}`);
      }

      const controls = animate(target, values, {
        duration: duration / 1000,
        ease,
      });
      controlsRef.current.push(controls);
      await controls;
      controlsRef.current = controlsRef.current.filter(
        (active) => active !== controls,
      );
    },
    [animate, scope],
  );

  const synchronizeAircraft = useCallback(
    async (y: number) => {
      positionRef.current = y;
      await Promise.all([
        animateValue(
          '.runway-aircraft-position',
          { y, opacity: 1, scale: 1 },
          0,
        ),
        animateValue('.runway-aircraft', { rotate: 0 }, 0),
      ]);
    },
    [animateValue],
  );

  const cancelFlight = useCallback((updateUi = true) => {
    generationRef.current += 1;
    lockedRef.current = false;
    pendingPathRef.current = null;
    controlsRef.current.forEach((controls) => controls.stop());
    controlsRef.current = [];
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
      timerResolveRef.current?.();
      timerResolveRef.current = null;
    }
    if (updateUi) updatePhase('idle');
    else phaseRef.current = 'idle';
  }, [updatePhase]);

  const refreshPositions = useCallback(() => {
    const trackBounds = trackRef.current?.getBoundingClientRect();
    if (!trackBounds) return;

    const nextPositions = itemRefs.current.map((item) => {
      if (!item) return 0;
      const bounds = item.getBoundingClientRect();
      return bounds.top + bounds.height / 2 - trackBounds.top;
    });
    setPositions(nextPositions);

    if (!lockedRef.current) {
      const activeIndex = PAGE_ROUTES.findIndex(
        (page) => page.path === currentPathRef.current,
      );
      const nextIndex = Math.max(0, activeIndex);
      const y = nextPositions[nextIndex];
      if (Number.isFinite(y)) {
        positionRef.current = y;
        setPositionIndex(nextIndex);
        void synchronizeAircraft(y);
      }
    } else {
      const currentIndex = PAGE_ROUTES.findIndex(
        (page) => page.path === currentPathRef.current,
      );
      const nextIndex = Math.max(0, currentIndex);
      const targetY = nextPositions[nextIndex];
      if (Number.isFinite(targetY)) {
        cancelFlight();
        positionRef.current = targetY;
        setPositionIndex(nextIndex);
        void synchronizeAircraft(targetY);
      }
    }
  }, [cancelFlight, synchronizeAircraft]);

  useLayoutEffect(() => {
    refreshPositions();
    const observer =
      typeof ResizeObserver === 'undefined'
        ? null
        : new ResizeObserver(refreshPositions);
    if (observer && trackRef.current) observer.observe(trackRef.current);
    if (observer) {
      itemRefs.current.forEach((item) => {
        if (item) observer.observe(item);
      });
    }
    window.addEventListener('resize', refreshPositions);

    return () => {
      observer?.disconnect();
      window.removeEventListener('resize', refreshPositions);
    };
  }, [refreshPositions]);

  useEffect(() => {
    if (pendingPathRef.current === location.pathname) {
      currentPathRef.current = location.pathname;
      pendingPathRef.current = null;
      return;
    }

    if (currentPathRef.current !== location.pathname) {
      cancelFlight();
      currentPathRef.current = location.pathname;
      const nextIndex = PAGE_ROUTES.findIndex(
        (page) => page.path === location.pathname,
      );
      if (nextIndex >= 0) {
        setPositionIndex(nextIndex);
        const y = positions[nextIndex];
        if (Number.isFinite(y)) {
          positionRef.current = y;
          void synchronizeAircraft(y);
        }
      }
    }
  }, [cancelFlight, location.pathname, positions, synchronizeAircraft]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      cancelFlight(false);
    };
  }, [cancelFlight]);

  const makeDriver = useCallback(
    (takeoffHeight: number): RunwayAnimationDriver => ({
      rotate: (degrees, duration) =>
        animateValue('.runway-aircraft', { rotate: degrees }, duration),
      taxi: async (y, duration) => {
        await animateValue(
          '.runway-aircraft-position',
          { y, opacity: 1, scale: 1 },
          duration,
          'easeInOut',
        );
        positionRef.current = y;
      },
      takeoff: async (duration) => {
        // Captured before a mobile menu closes and removes its layout box.
        const aircraftHeight = takeoffHeight;
        if (!(aircraftHeight > 0)) return;

        await animateValue(
          '.runway-aircraft-position',
          { y: -(aircraftHeight / 2) - 1, opacity: 0, scale: 0.88 },
          duration,
          [0.4, 0, 1, 1],
        );
      },
      arrive: async (y, duration) => {
        positionRef.current = y;
        setPositionIndex(0);
        await animateValue(
          '.runway-aircraft-position',
          { y, opacity: 1, scale: 1 },
          duration,
          'easeOut',
        );
      },
      wait: (duration) =>
        new Promise((resolve) => {
          timerResolveRef.current = resolve;
          timerRef.current = setTimeout(() => {
            timerRef.current = null;
            timerResolveRef.current = null;
            resolve();
          }, duration);
        }),
      synchronize: synchronizeAircraft,
    }),
    [animateValue, synchronizeAircraft],
  );

  const handleNavigation = useCallback(
    (
      event: MouseEvent<HTMLAnchorElement>,
      path: string,
      destinationIndex: number,
    ) => {
      if (
        event.defaultPrevented ||
        event.button !== 0 ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey
      ) {
        return;
      }

      event.preventDefault();
      const aircraft = scope.current?.querySelector('.runway-aircraft');
      const measuredHeight = aircraft?.getBoundingClientRect().height ?? 0;
      const takeoffHeight = measuredHeight > 0 ? measuredHeight : Number(aircraft?.getAttribute('height'));
      onClose();
      if (lockedRef.current || path === location.pathname) return;

      const sourceIndex = PAGE_ROUTES.findIndex(
        (page) => page.path === currentPathRef.current,
      );
      const fromIndex = Math.max(0, sourceIndex);
      const fromPath = currentPathRef.current;
      const fromY = positions[fromIndex];
      const toY = positions[destinationIndex];

      if (
        reducedMotion ||
        !Number.isFinite(fromY) ||
        !Number.isFinite(toY) ||
        getTravelDirection(fromIndex, destinationIndex) === 'stationary'
      ) {
        lockedRef.current = true;
        pendingPathRef.current = path;
        currentPathRef.current = path;
        navigate(path);
        positionRef.current = Number.isFinite(toY) ? toY : 0;
        setPositionIndex(destinationIndex);
        updatePhase('idle');
        void synchronizeAircraft(positionRef.current);
        lockedRef.current = false;
        return;
      }

      lockedRef.current = true;
      const token = ++generationRef.current;
      pendingPathRef.current = path;
      currentPathRef.current = path;
      navigate(path);

      void runRunwayTransition({
        driver: makeDriver(takeoffHeight),
        fromIndex,
        fromPath,
        isCurrent: () => mountedRef.current && generationRef.current === token,
        reducedMotion,
        setPhase: updatePhase,
        toIndex: destinationIndex,
        toPath: path,
        toY,
      }).then(() => {
        if (!mountedRef.current || generationRef.current !== token) return;
        lockedRef.current = false;
        setPositionIndex(destinationIndex);
      });
    },
    [
      location.pathname,
      makeDriver,
      scope,
      navigate,
      onClose,
      positions,
      reducedMotion,
      synchronizeAircraft,
      updatePhase,
    ],
  );

  const activeIndex = PAGE_ROUTES.findIndex(
    (page) => page.path === location.pathname,
  );

  return (
    <aside
      aria-label="AERIQ application navigation"
      className={`app-sidebar${isOpen ? ' app-sidebar--open' : ''}`}
      id="aeriq-navigation"
      ref={scope}
    >
      <div className="runway-brand">
        <span aria-hidden="true" className="runway-brand__mark">
          A
        </span>
        <span className="runway-brand__wordmark">AERIQ</span>
        <span className="runway-brand__descriptor">AIR INTELLIGENCE</span>
      </div>

      <nav aria-label="Runway destinations" className="runway-nav">
        <div className="runway-destinations" ref={trackRef}>
          <div aria-hidden="true" className="runway-track" />
          <ol className="runway-destination-list">
            {PAGE_ROUTES.map((page, index) => {
              const PageIcon = page.icon;
              const isActive = index === activeIndex;

              return (
                <li
                  className={`runway-destination${isActive ? ' runway-destination--active' : ''}`}
                  key={page.path}
                  ref={(element) => {
                    itemRefs.current[index] = element;
                  }}
                >
                  <Link
                    aria-current={isActive ? 'page' : undefined}
                    aria-disabled={lockedRef.current || undefined}
                    className="runway-destination__link"
                    onClick={(event) =>
                      handleNavigation(event, page.path, index)
                    }
                    tabIndex={lockedRef.current ? -1 : undefined}
                    title={page.name}
                    to={page.path}
                  >
                    <span aria-hidden="true" className="runway-destination__number">
                      {String(index + 1).padStart(2, '0')}
                    </span>
                    <PageIcon
                      aria-hidden="true"
                      className="runway-destination__icon"
                      size={17}
                      strokeWidth={1.8}
                    />
                    <span className="runway-destination__label">{page.name}</span>
                    <span aria-hidden="true" className="runway-destination__marker" />
                  </Link>
                </li>
              );
            })}
          </ol>
          <motion.div
            aria-hidden="true"
            className="runway-aircraft-position"
            data-destination-index={positionIndex}
            data-phase={phase}
            initial={{ opacity: 1, scale: 1, y: 0 }}
          >
            <CommercialAircraft />
          </motion.div>
        </div>
      </nav>

      <p aria-live="polite" className="runway-status" role="status">
        <span aria-hidden="true" className="runway-status__light" />
        {phaseLabels[phase]}
      </p>
    </aside>
  );
}

import { describe, expect, it, vi } from 'vitest';
import {
  getTaxiDuration,
  getTravelDirection,
  runRunwayTransition,
  runwayTiming,
  type RunwayAnimationDriver,
} from '../components/layout/runwayNavigationModel';

function createDriver(events: string[]) {
  const driver: RunwayAnimationDriver = {
    arrive: async (y, duration) => {
      events.push(`arrive:${y}:${duration}`);
    },
    rotate: async (degrees, duration) => {
      events.push(`rotate:${degrees}:${duration}`);
    },
    synchronize: async (y) => {
      events.push(`synchronize:${y}`);
    },
    takeoff: async (duration) => {
      events.push(`takeoff:${duration}`);
    },
    taxi: async (y, duration) => {
      events.push(`taxi:${y}:${duration}`);
    },
    wait: async (duration) => {
      events.push(`wait:${duration}`);
    },
  };

  return driver;
}

describe('runway navigation choreography', () => {
  it('detects direction by route order', () => {
    expect(getTravelDirection(0, 7)).toBe('down');
    expect(getTravelDirection(7, 0)).toBe('up');
    expect(getTravelDirection(3, 3)).toBe('stationary');
  });

  it('scales taxi duration with distance and clamps to the timing limits', () => {
    expect(getTaxiDuration(1)).toBe(runwayTiming.taxiMinimum);
    expect(getTaxiDuration(7)).toBe(runwayTiming.taxiMaximum);
    expect(getTaxiDuration(20)).toBe(runwayTiming.taxiMaximum);
    expect(getTaxiDuration(4)).toBeGreaterThan(getTaxiDuration(2));
  });

  it('finishes rotation before starting taxi translation', async () => {
    const events: string[] = [];

    await runRunwayTransition({
      driver: createDriver(events),
      fromIndex: 0,
      fromPath: '/',
      isCurrent: () => true,
      reducedMotion: false,
      setPhase: (phase) => events.push(`phase:${phase}`),
      toIndex: 2,
      toPath: '/aircraft',
      toY: 130,
    });

    expect(events).toEqual([
      'phase:rotating',
      `rotate:180:${runwayTiming.rotation}`,
      'phase:taxiing',
      `taxi:130:${getTaxiDuration(2)}`,
      'phase:idle',
    ]);
  });

  it('uses ordinary taxi movement for upward navigation outside the special route pair', async () => {
    const events: string[] = [];

    await runRunwayTransition({
      driver: createDriver(events),
      fromIndex: 2,
      fromPath: '/aircraft',
      isCurrent: () => true,
      reducedMotion: false,
      setPhase: (phase) => events.push(`phase:${phase}`),
      toIndex: 1,
      toPath: '/radar',
      toY: 72,
    });

    expect(events).toEqual([
      'phase:rotating',
      `rotate:0:${runwayTiming.rotation}`,
      'phase:taxiing',
      `taxi:72:${getTaxiDuration(1)}`,
      'phase:idle',
    ]);
  });

  it('runs the manual-to-overview takeoff and waits after departure before arrival', async () => {
    const events: string[] = [];

    await runRunwayTransition({
      driver: createDriver(events),
      fromIndex: 7,
      fromPath: '/manual',
      isCurrent: () => true,
      reducedMotion: false,
      setPhase: (phase) => events.push(`phase:${phase}`),
      toIndex: 0,
      toPath: '/',
      toY: 24,
    });

    expect(events).toEqual([
      'phase:rotating',
      `rotate:0:${runwayTiming.rotation}`,
      'phase:taking-off',
      `takeoff:${runwayTiming.takeoff}`,
      'phase:aircraft-absent',
      `wait:${runwayTiming.replacementDelay}`,
      'phase:arriving',
      `arrive:24:${runwayTiming.arrival}`,
      'phase:idle',
    ]);
  });

  it('synchronizes immediately and skips all animation steps for reduced motion', async () => {
    const events: string[] = [];
    const setPhase = vi.fn();

    await runRunwayTransition({
      driver: createDriver(events),
      fromIndex: 7,
      fromPath: '/manual',
      isCurrent: () => true,
      reducedMotion: true,
      setPhase,
      toIndex: 0,
      toPath: '/',
      toY: 24,
    });

    expect(events).toEqual(['synchronize:24']);
    expect(setPhase).toHaveBeenCalledOnce();
    expect(setPhase).toHaveBeenCalledWith('idle');
  });

  it('stops a transition after interruption', async () => {
    let finishRotation: (() => void) | undefined;
    const events: string[] = [];
    const driver = createDriver(events);
    driver.rotate = () =>
      new Promise<void>((resolve) => {
        finishRotation = resolve;
      });
    let current = true;

    const transition = runRunwayTransition({
      driver,
      fromIndex: 0,
      fromPath: '/',
      isCurrent: () => current,
      reducedMotion: false,
      setPhase: (phase) => events.push(`phase:${phase}`),
      toIndex: 1,
      toPath: '/radar',
      toY: 50,
    });

    current = false;
    finishRotation?.();
    await transition;

    expect(events).toEqual(['phase:rotating']);
  });
});

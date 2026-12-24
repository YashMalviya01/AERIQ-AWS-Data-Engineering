export type AircraftPhase =
  | 'idle'
  | 'rotating'
  | 'taxiing'
  | 'taking-off'
  | 'aircraft-absent'
  | 'arriving';

export type TravelDirection = 'up' | 'down' | 'stationary';

export const runwayTiming = {
  rotation: 160,
  taxiMinimum: 345,
  taxiMaximum: 700,
  takeoff: 950,
  replacementDelay: 2000,
  arrival: 200,
} as const;

const MAX_DESTINATION_DISTANCE = 7;

export function getTravelDirection(
  fromIndex: number,
  toIndex: number,
): TravelDirection {
  if (toIndex < fromIndex) return 'up';
  if (toIndex > fromIndex) return 'down';
  return 'stationary';
}

export function getTaxiDuration(distance: number): number {
  const clampedDistance = Math.max(
    1,
    Math.min(distance, MAX_DESTINATION_DISTANCE),
  );
  const progress = (clampedDistance - 1) / (MAX_DESTINATION_DISTANCE - 1);

  return (
    runwayTiming.taxiMinimum +
    progress * (runwayTiming.taxiMaximum - runwayTiming.taxiMinimum)
  );
}

export function isSpecialTakeoff(fromPath: string, toPath: string): boolean {
  return fromPath === '/manual' && toPath === '/';
}

export interface RunwayAnimationDriver {
  rotate(degrees: number, duration: number): Promise<void>;
  taxi(y: number, duration: number): Promise<void>;
  takeoff(duration: number): Promise<void>;
  arrive(y: number, duration: number): Promise<void>;
  wait(duration: number): Promise<void>;
  synchronize(y: number): Promise<void>;
}

interface RunwayTransitionOptions {
  fromIndex: number;
  toIndex: number;
  fromPath: string;
  toPath: string;
  toY: number;
  reducedMotion: boolean;
  isCurrent: () => boolean;
  setPhase: (phase: AircraftPhase) => void;
  driver: RunwayAnimationDriver;
}

export async function runRunwayTransition({
  driver,
  fromIndex,
  fromPath,
  isCurrent,
  reducedMotion,
  setPhase,
  toIndex,
  toPath,
  toY,
}: RunwayTransitionOptions): Promise<void> {
  if (reducedMotion) {
    await driver.synchronize(toY);
    if (isCurrent()) setPhase('idle');
    return;
  }

  const direction = getTravelDirection(fromIndex, toIndex);
  if (direction === 'stationary') {
    await driver.synchronize(toY);
    if (isCurrent()) setPhase('idle');
    return;
  }

  setPhase('rotating');
  await driver.rotate(direction === 'up' ? 0 : 180, runwayTiming.rotation);
  if (!isCurrent()) return;

  if (isSpecialTakeoff(fromPath, toPath)) {
    setPhase('taking-off');
    await driver.takeoff(runwayTiming.takeoff);
    if (!isCurrent()) return;

    setPhase('aircraft-absent');
    await driver.wait(runwayTiming.replacementDelay);
    if (!isCurrent()) return;

    setPhase('arriving');
    await driver.arrive(toY, runwayTiming.arrival);
    if (!isCurrent()) return;
  } else {
    setPhase('taxiing');
    await driver.taxi(
      toY,
      getTaxiDuration(Math.abs(toIndex - fromIndex)),
    );
    if (!isCurrent()) return;
  }

  setPhase('idle');
}

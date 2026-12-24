interface SkeletonProps {
  width?: string;
  height?: string;
  variant?: 'text' | 'rectangular' | 'circular';
  className?: string;
}

export function Skeleton({
  className = '',
  height,
  variant = 'text',
  width,
}: SkeletonProps) {
  return (
    <span
      aria-hidden="true"
      className={`skeleton skeleton--${variant} ${className}`.trim()}
      style={{ height, width }}
    />
  );
}

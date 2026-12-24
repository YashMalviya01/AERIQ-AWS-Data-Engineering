import { useId, type ReactNode } from 'react';

interface TooltipProps {
  content: string;
  children: ReactNode;
  focusable?: boolean;
}

export function Tooltip({
  children,
  content,
  focusable = true,
}: TooltipProps) {
  const tooltipId = useId();

  return (
    <span
      aria-describedby={tooltipId}
      className="tooltip"
      tabIndex={focusable ? 0 : undefined}
    >
      {children}
      <span className="tooltip__content" id={tooltipId} role="tooltip">
        {content}
      </span>
    </span>
  );
}

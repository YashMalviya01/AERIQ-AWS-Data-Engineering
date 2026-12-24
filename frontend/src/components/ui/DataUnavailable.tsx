import { CircleHelp } from 'lucide-react';

interface DataUnavailableProps {
  title?: string;
  description?: string;
}

export function DataUnavailable({
  description = 'This metric is not available for the selected period.',
  title = 'Data unavailable',
}: DataUnavailableProps) {
  return (
    <div className="data-unavailable" role="status">
      <CircleHelp aria-hidden="true" size={18} />
      <span>
        <strong>{title}</strong>
        <span>{description}</span>
      </span>
    </div>
  );
}

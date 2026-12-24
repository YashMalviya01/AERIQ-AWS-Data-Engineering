import { Info } from 'lucide-react';
import { useId } from 'react';

interface StatusNoticeProps {
  title: string;
  children: string;
}

export function StatusNotice({ title, children }: StatusNoticeProps) {
  const titleId = useId();

  return (
    <section aria-labelledby={titleId} className="status-notice">
      <Info aria-hidden="true" className="status-notice__icon" size={20} />
      <div>
        <h2 id={titleId}>{title}</h2>
        <p>{children}</p>
      </div>
    </section>
  );
}

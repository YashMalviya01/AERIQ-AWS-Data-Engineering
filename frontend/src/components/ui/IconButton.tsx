import type { ButtonHTMLAttributes } from 'react';
import type { LucideIcon } from 'lucide-react';
import { Button } from './Button';

interface IconButtonProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children'> {
  icon: LucideIcon;
  label: string;
  className?: string;
  variant?: 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger';
}

export function IconButton({
  className = '',
  icon: Icon,
  label,
  variant = 'ghost',
  ...props
}: IconButtonProps) {
  return (
    <Button
      aria-label={label}
      className={`icon-button ${className}`.trim()}
      title={label}
      variant={variant}
      {...props}
    >
      <Icon aria-hidden="true" size={18} />
    </Button>
  );
}

import { forwardRef, type ButtonHTMLAttributes } from 'react';

export type ButtonVariant =
  | 'primary'
  | 'secondary'
  | 'outline'
  | 'ghost'
  | 'danger';

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: 'small' | 'medium' | 'large';
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className = '',
      size = 'medium',
      type = 'button',
      variant = 'primary',
      ...props
    },
    ref,
  ) => (
    <button
      className={`button button--${variant} button--${size} ${className}`.trim()}
      ref={ref}
      type={type}
      {...props}
    />
  ),
);

Button.displayName = 'Button';

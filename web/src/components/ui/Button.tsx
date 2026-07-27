'use client';

import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { cn } from '@/lib/cn';
import { Spinner } from './Spinner';

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'accent' | 'ghost' | 'danger';
  size?: 'sm' | 'md' | 'lg';
  isLoading?: boolean;
  children: ReactNode;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      variant = 'primary',
      size = 'md',
      isLoading = false,
      disabled,
      children,
      ...props
    },
    ref
  ) => {
    const baseStyles =
      'inline-flex cursor-pointer items-center justify-center gap-2 whitespace-nowrap rounded-xl font-semibold transition-colors focus:outline-none focus-visible:ring-[3px] focus-visible:ring-[var(--indigo-tint)] disabled:cursor-not-allowed disabled:opacity-50';

    const variants = {
      primary: 'bg-[var(--fg)] text-[var(--fg-inverse)] hover:bg-[#33302B]',
      secondary:
        'border border-[var(--border-strong)] bg-[var(--bg-raised)] text-[var(--fg)] hover:bg-[var(--bg)]',
      accent: 'bg-[var(--indigo)] text-white hover:bg-[var(--indigo-deep)]',
      ghost:
        'text-[var(--fg-muted)] hover:bg-[var(--bg)] hover:text-[var(--fg)]',
      danger:
        'border border-[rgba(176,92,69,.3)] bg-[var(--clay)] text-[var(--clay-deep)] hover:bg-[#F4E0DA]',
    };

    const sizes = {
      sm: 'px-3 py-1.5 text-[12.5px]',
      md: 'px-4 py-2.5 text-[13px]',
      lg: 'px-5 py-3 text-[14px]',
    };

    return (
      <button
        ref={ref}
        className={cn(baseStyles, variants[variant], sizes[size], className)}
        disabled={disabled || isLoading}
        {...props}
      >
        {isLoading ? (
          <>
            <Spinner size="sm" />
            {children}
          </>
        ) : (
          children
        )}
      </button>
    );
  }
);

Button.displayName = 'Button';

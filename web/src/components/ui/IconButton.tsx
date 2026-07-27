'use client';

import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { cn } from '@/lib/cn';

export interface IconButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement> {
  icon: ReactNode;
  label: string;
  size?: 'sm' | 'md' | 'lg';
  variant?: 'default' | 'ghost' | 'accent' | 'outline' | 'danger';
}

export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(
  (
    { className, icon, label, size = 'md', variant = 'default', ...props },
    ref
  ) => {
    const sizes = {
      sm: 'h-7 w-7',
      md: 'h-[30px] w-[30px]',
      lg: 'h-[38px] w-[38px]',
    };

    const variants = {
      default:
        'text-[var(--fg-subtle)] hover:bg-[var(--bg)] hover:text-[var(--fg)]',
      ghost: 'text-[var(--fg-subtle)] hover:text-[var(--fg)]',
      accent:
        'bg-[var(--indigo)] text-white hover:bg-[var(--indigo-deep)] rounded-xl',
      outline:
        'border border-[var(--border-strong)] bg-[var(--bg-raised)] text-[var(--fg-muted)] hover:bg-[var(--bg)] hover:text-[var(--fg)]',
      danger:
        'text-[var(--fg-faint)] hover:bg-[var(--clay)] hover:text-[var(--clay-deep)]',
    };

    return (
      <button
        ref={ref}
        className={cn(
          'inline-grid cursor-pointer place-items-center rounded-[9px] transition-colors focus:outline-none focus-visible:ring-[3px] focus-visible:ring-[var(--indigo-tint)] disabled:cursor-not-allowed disabled:opacity-50',
          sizes[size],
          variants[variant],
          className
        )}
        aria-label={label}
        title={label}
        {...props}
      >
        {icon}
      </button>
    );
  }
);

IconButton.displayName = 'IconButton';

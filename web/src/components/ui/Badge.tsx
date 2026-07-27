'use client';

import { type ReactNode } from 'react';
import { cn } from '@/lib/cn';

export interface BadgeProps {
  variant?:
    | 'neutral'
    | 'indigo'
    | 'sage'
    | 'amber'
    | 'clay'
    | 'dark'
    | 'outline';
  size?: 'sm' | 'md';
  mono?: boolean;
  children: ReactNode;
  className?: string;
}

export function Badge({
  variant = 'neutral',
  size = 'md',
  mono = false,
  children,
  className,
}: BadgeProps) {
  const variants = {
    neutral: 'bg-[var(--grey)] text-[var(--grey-deep)]',
    indigo: 'bg-[var(--indigo-tint)] text-[var(--indigo-deep)]',
    sage: 'bg-[var(--sage)] text-[var(--sage-deep)]',
    amber: 'bg-[var(--amber)] text-[var(--amber-deep)]',
    clay: 'bg-[var(--clay)] text-[var(--clay-deep)]',
    dark: 'bg-[var(--fg)] text-[var(--fg-inverse)]',
    outline:
      'border border-[var(--border-strong)] bg-[var(--bg-raised)] text-[var(--fg-muted)]',
  };

  const sizes = {
    sm: 'px-2 py-0.5 text-[10.5px]',
    md: 'px-2.5 py-[3px] text-[11px]',
  };

  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full font-semibold whitespace-nowrap',
        variants[variant],
        sizes[size],
        mono && 'font-mono font-medium tracking-[0.08em] uppercase',
        className
      )}
    >
      {children}
    </span>
  );
}

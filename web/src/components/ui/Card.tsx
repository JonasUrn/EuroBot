'use client';

import { type ReactNode } from 'react';
import { cn } from '@/lib/cn';

export interface CardProps {
  children: ReactNode;
  className?: string;
  /** `flush` removes the default padding — for lists and tables that bleed. */
  padding?: 'none' | 'sm' | 'md';
}

export function Card({ children, className, padding = 'none' }: CardProps) {
  return (
    <div
      className={cn(
        'overflow-hidden rounded-[18px] border border-[var(--border)] bg-[var(--bg-raised)] shadow-[var(--shadow-card)]',
        padding === 'sm' && 'p-4',
        padding === 'md' && 'p-5',
        className
      )}
    >
      {children}
    </div>
  );
}

export interface CardHeaderProps {
  title: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  className?: string;
}

export function CardHeader({
  title,
  subtitle,
  actions,
  className,
}: CardHeaderProps) {
  return (
    <div
      className={cn(
        'flex items-center justify-between gap-4 border-b border-[var(--border-soft)] px-5 py-4',
        className
      )}
    >
      <div className="min-w-0">
        <h2 className="text-[15px] font-semibold text-[var(--fg)]">{title}</h2>
        {subtitle && (
          <p className="mt-1 text-[12.5px] text-[var(--fg-subtle)]">
            {subtitle}
          </p>
        )}
      </div>
      {actions && <div className="flex shrink-0 gap-2">{actions}</div>}
    </div>
  );
}

export function CardBody({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={cn('p-5', className)}>{children}</div>;
}

/** Small uppercase mono label used above sections and table columns. */
export function Eyebrow({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <p
      className={cn(
        'font-mono text-[9.5px] tracking-[0.12em] text-[var(--fg-faint)] uppercase',
        className
      )}
    >
      {children}
    </p>
  );
}

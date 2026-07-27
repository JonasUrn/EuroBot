'use client';

import { useEffect } from 'react';
import { cn } from '@/lib/cn';

export interface ToastProps {
  message: string;
  type?: 'error' | 'info';
  onDismiss: () => void;
  duration?: number;
}

export function Toast({
  message,
  type = 'error',
  onDismiss,
  duration = 4000,
}: ToastProps) {
  useEffect(() => {
    const timer = setTimeout(onDismiss, duration);
    return () => clearTimeout(timer);
  }, [onDismiss, duration]);

  return (
    <div
      className={cn(
        'animate-eb-fade fixed bottom-6 left-1/2 z-50 flex max-w-sm -translate-x-1/2 items-center gap-3 rounded-2xl px-4 py-3 text-[13px] font-medium shadow-[var(--shadow-overlay)]',
        type === 'error'
          ? 'bg-[var(--clay)] text-[var(--clay-deep)]'
          : 'bg-[var(--fg)] text-[var(--fg-inverse)]'
      )}
      role="status"
    >
      <span>{message}</span>
      <button
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss"
        className="ml-auto cursor-pointer text-current opacity-60 transition-opacity hover:opacity-100"
      >
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          className="h-3.5 w-3.5"
        >
          <path d="M6 6l12 12M18 6 6 18" />
        </svg>
      </button>
    </div>
  );
}

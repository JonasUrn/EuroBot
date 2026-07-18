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
        'fixed bottom-6 left-1/2 -translate-x-1/2 z-50 px-4 py-3 rounded-lg shadow-lg text-sm text-white flex items-center gap-3 max-w-sm',
        type === 'error' ? 'bg-red-600' : 'bg-gray-800'
      )}
    >
      <span>{message}</span>
      <button
        onClick={onDismiss}
        className="ml-auto text-white/70 hover:text-white text-base leading-none"
      >
        ×
      </button>
    </div>
  );
}

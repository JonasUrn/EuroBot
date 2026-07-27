'use client';

import { forwardRef, type InputHTMLAttributes, type ReactNode } from 'react';
import { cn } from '@/lib/cn';

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  error?: string;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
}

/** Shared field chrome — also used by <select> and <textarea> across the app. */
export const fieldClass =
  'w-full rounded-xl border border-[var(--border-strong)] bg-[var(--bg-raised)] px-3 py-2.5 text-[13px] text-[var(--fg)] outline-none transition-[border-color,box-shadow] placeholder:text-[var(--fg-faint)] focus:border-[var(--indigo)] focus:ring-[3px] focus:ring-[var(--indigo-tint)]';

export const labelClass =
  'mb-1.5 block text-[12.5px] font-semibold text-[var(--fg)]';

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ className, error, leftIcon, rightIcon, ...props }, ref) => {
    return (
      <div className="relative">
        {leftIcon && (
          <div className="pointer-events-none absolute inset-y-0 left-3 flex items-center leading-none text-[var(--fg-faint)]">
            {leftIcon}
          </div>
        )}
        <input
          ref={ref}
          className={cn(
            fieldClass,
            leftIcon && 'pl-9',
            rightIcon && 'pr-10',
            error &&
              'border-[var(--clay-deep)] focus:border-[var(--clay-deep)] focus:ring-[var(--clay)]',
            className
          )}
          {...props}
        />
        {rightIcon && (
          <div className="absolute inset-y-0 right-3 flex items-center leading-none text-[var(--fg-faint)]">
            {rightIcon}
          </div>
        )}
        {error && (
          <p className="mt-1.5 text-[12px] text-[var(--clay-deep)]">{error}</p>
        )}
      </div>
    );
  }
);

Input.displayName = 'Input';

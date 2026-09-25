'use client';

import { forwardRef, type InputHTMLAttributes } from 'react';
import { cn } from '@/lib/cn';

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  error?: string;
}

// Field chrome mirrors `fieldClass` in web/src/components/ui/Input.tsx.
export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ className, error, ...props }, ref) => {
    return (
      <div className="relative">
        <input
          ref={ref}
          className={cn(
            'w-full rounded-xl border border-[var(--border-strong)] bg-[var(--bg-raised)] px-3 py-2.5 text-[13px] text-[var(--fg)] transition-[border-color,box-shadow] outline-none placeholder:text-[var(--fg-faint)] focus:border-[var(--indigo)] focus:ring-[3px] focus:ring-[var(--indigo-tint)]',
            error &&
              'border-[var(--clay-deep)] focus:border-[var(--clay-deep)] focus:ring-[var(--clay)]',
            className
          )}
          {...props}
        />
        {error && (
          <p className="mt-1.5 text-[12px] text-[var(--clay-deep)]">{error}</p>
        )}
      </div>
    );
  }
);

Input.displayName = 'Input';

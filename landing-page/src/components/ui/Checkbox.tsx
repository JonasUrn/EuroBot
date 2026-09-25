'use client';

import { forwardRef, type InputHTMLAttributes } from 'react';
import { cn } from '@/lib/cn';

export interface CheckboxProps extends Omit<
  InputHTMLAttributes<HTMLInputElement>,
  'type'
> {
  label: string;
}

export const Checkbox = forwardRef<HTMLInputElement, CheckboxProps>(
  ({ className, label, id, ...props }, ref) => {
    return (
      <label
        htmlFor={id}
        className="flex cursor-pointer items-start gap-2 text-[12.5px] leading-[1.5] text-[var(--fg-muted)]"
      >
        <input
          ref={ref}
          id={id}
          type="checkbox"
          className={cn(
            'mt-px h-4 w-4 shrink-0 cursor-pointer rounded accent-[var(--fg)]',
            className
          )}
          {...props}
        />
        <span>{label}</span>
      </label>
    );
  }
);

Checkbox.displayName = 'Checkbox';

'use client';

import { cn } from '@/lib/cn';
import type { MessageRole } from '@/types';

export interface AvatarProps {
  role?: MessageRole;
  size?: 'sm' | 'md' | 'lg';
  className?: string;
  variant?: 'default' | 'admin-light';
}

export function Avatar({
  role = 'user',
  size = 'md',
  className,
  variant = 'default',
}: AvatarProps) {
  const sizes = {
    sm: 'w-6 h-6 text-xs',
    md: 'w-8 h-8 text-sm',
    lg: 'w-10 h-10 text-base',
  };

  const roleStyles = {
    user: 'bg-primary text-white',
    assistant:
      variant === 'admin-light'
        ? 'bg-[#e8efff] text-[#2563eb] border border-[#dbe3f4]'
        : 'bg-background-tertiary text-foreground',
    employee: 'bg-employee-bubble text-white',
  };

  const roleLabels = {
    user: 'U',
    assistant: 'AI',
    employee: 'E',
  };

  return (
    <div
      className={cn(
        'flex items-center justify-center rounded-full font-medium',
        sizes[size],
        roleStyles[role],
        className
      )}
    >
      {roleLabels[role]}
    </div>
  );
}

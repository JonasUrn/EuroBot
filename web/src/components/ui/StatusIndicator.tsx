'use client';

import { cn } from '@/lib/cn';

export interface StatusIndicatorProps {
  status: 'online' | 'offline' | 'busy' | 'away';
  size?: 'sm' | 'md' | 'lg';
  className?: string;
  showLabel?: boolean;
  label?: string;
}

const statusConfig = {
  online: { color: 'bg-[var(--sage-dot)]', label: 'Online' },
  offline: { color: 'bg-[#B0A99F]', label: 'Offline' },
  busy: { color: 'bg-[var(--clay-deep)]', label: 'Busy' },
  away: { color: 'bg-[var(--amber-dot)]', label: 'Away' },
};

export function StatusIndicator({
  status,
  size = 'md',
  className,
  showLabel = false,
  label,
}: StatusIndicatorProps) {
  const sizes = {
    sm: 'h-1.5 w-1.5',
    md: 'h-[7px] w-[7px]',
    lg: 'h-2 w-2',
  };

  const { color, label: defaultLabel } = statusConfig[status];
  const text = label ?? defaultLabel;

  return (
    <span className={cn('inline-flex items-center gap-2', className)}>
      <span
        className={cn('shrink-0 rounded-full', color, sizes[size])}
        aria-label={text}
      />
      {showLabel && (
        <span className="text-[11.5px] text-[var(--fg-subtle)]">{text}</span>
      )}
    </span>
  );
}

'use client';

import { cn } from '@/lib/cn';

export interface StatusIndicatorProps {
  status: 'online' | 'offline' | 'busy' | 'away';
  size?: 'sm' | 'md' | 'lg';
  className?: string;
  showLabel?: boolean;
}

const statusConfig = {
  online: { color: 'bg-green-500', label: 'Online' },
  offline: { color: 'bg-gray-400', label: 'Offline' },
  busy: { color: 'bg-red-500', label: 'Busy' },
  away: { color: 'bg-yellow-500', label: 'Away' },
};

export function StatusIndicator({
  status,
  size = 'md',
  className,
  showLabel = false,
}: StatusIndicatorProps) {
  const sizes = {
    sm: 'w-2 h-2',
    md: 'w-2.5 h-2.5',
    lg: 'w-3 h-3',
  };

  const { color, label } = statusConfig[status];

  return (
    <span className={cn('inline-flex items-center gap-1.5', className)}>
      <span
        className={cn('rounded-full flex-shrink-0', color, sizes[size])}
        aria-label={label}
      />
      {showLabel && (
        <span className="text-xs text-foreground-muted">{label}</span>
      )}
    </span>
  );
}

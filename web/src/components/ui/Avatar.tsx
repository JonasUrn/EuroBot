'use client';

import { cn } from '@/lib/cn';
import type { MessageRole } from '@/types';

export interface AvatarProps {
  /** Message role — picks the colour pair and the default initials. */
  role?: MessageRole;
  /** Overrides the role's default initials (e.g. a customer's first letter). */
  initials?: string;
  size?: 'xs' | 'sm' | 'md' | 'lg';
  /** `round` for people, `tile` for organisations and documents. */
  shape?: 'round' | 'tile';
  /** `dark` renders an ink tile — used for the workspace/org mark. */
  tone?: 'role' | 'dark' | 'muted';
  className?: string;
}

const SIZES = {
  xs: 'h-[26px] w-[26px] text-[10.5px]',
  sm: 'h-[30px] w-[30px] text-[11.5px]',
  md: 'h-[34px] w-[34px] text-[12.5px]',
  lg: 'h-[38px] w-[38px] text-[14px]',
} as const;

const ROLE_TONES: Record<MessageRole, string> = {
  user: 'bg-[var(--grey)] text-[var(--grey-deep)]',
  assistant: 'bg-[var(--indigo-tint)] text-[var(--indigo-deep)]',
  employee: 'bg-[var(--fg)] text-[var(--fg-inverse)]',
};

const ROLE_INITIALS: Record<MessageRole, string> = {
  user: '?',
  assistant: 'EB',
  employee: 'E',
};

export function Avatar({
  role = 'user',
  initials,
  size = 'md',
  shape = 'round',
  tone = 'role',
  className,
}: AvatarProps) {
  const toneClass =
    tone === 'dark'
      ? 'bg-[var(--fg)] text-[var(--fg-inverse)]'
      : tone === 'muted'
        ? 'bg-[var(--grey)] text-[var(--grey-deep)]'
        : ROLE_TONES[role];

  return (
    <div
      className={cn(
        'grid shrink-0 place-items-center font-bold',
        shape === 'round' ? 'rounded-full' : 'rounded-[10px]',
        SIZES[size],
        toneClass,
        className
      )}
    >
      {(initials ?? ROLE_INITIALS[role]).toUpperCase()}
    </div>
  );
}

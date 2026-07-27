'use client';

import { Badge, type BadgeProps } from './Badge';
import type { ConversationStatus } from '@/types';

interface StatusMeta {
  /** Plain-language label — the design deliberately avoids jargon. */
  label: string;
  variant: NonNullable<BadgeProps['variant']>;
  /** Dot colour for filter rails and rows. */
  dot: string;
  /** Left rail / accent colour for list rows. */
  accent: string;
}

export const CONVERSATION_STATUS: Record<ConversationStatus, StatusMeta> = {
  bot: {
    label: 'Bot handled it',
    variant: 'indigo',
    dot: 'var(--indigo)',
    accent: 'var(--indigo)',
  },
  open: {
    label: 'Needs a human',
    variant: 'amber',
    dot: 'var(--amber-dot)',
    accent: 'var(--amber-dot)',
  },
  employee: {
    label: 'With an agent',
    variant: 'sage',
    dot: 'var(--sage-dot)',
    accent: 'var(--sage-dot)',
  },
  closed: {
    label: 'Resolved',
    variant: 'neutral',
    dot: '#B0A99F',
    accent: '#B0A99F',
  },
};

export function StatusPill({
  status,
  size = 'md',
  className,
}: {
  status: ConversationStatus;
  size?: BadgeProps['size'];
  className?: string;
}) {
  const meta = CONVERSATION_STATUS[status];
  return (
    <Badge variant={meta.variant} size={size} className={className}>
      {meta.label}
    </Badge>
  );
}

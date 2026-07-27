'use client';

import { useState } from 'react';
import { cn } from '@/lib/cn';
import { StatusPill } from '@/components/ui';
import type { Conversation } from '@/types';

interface ConversationItemProps {
  conversation: Conversation;
  isActive: boolean;
  companyName?: string;
  onClick: () => void;
  onDelete: () => void;
}

export function ConversationItem({
  conversation,
  isActive,
  companyName,
  onClick,
  onDelete,
}: ConversationItemProps) {
  const [isHovered, setIsHovered] = useState(false);

  const title = conversation.title || 'New conversation';
  const when = new Date(conversation.created_at).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
  });

  return (
    <div
      role="button"
      tabIndex={0}
      onClick={onClick}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') onClick();
      }}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      className={cn(
        'group mb-0.5 flex cursor-pointer flex-col gap-1 rounded-xl px-3 py-2.5 transition-colors',
        isActive
          ? 'bg-[var(--indigo-tint)]'
          : 'hover:bg-[var(--bg-sunken)]'
      )}
    >
      <div className="flex items-center gap-2">
        <p
          className={cn(
            'min-w-0 flex-1 truncate text-[13px] font-semibold',
            isActive ? 'text-[var(--indigo-deep)]' : 'text-[var(--fg)]'
          )}
        >
          {title}
        </p>
        {(isActive || isHovered) && (
          <button
            type="button"
            aria-label="Delete conversation"
            onClick={(e) => {
              e.stopPropagation();
              onDelete();
            }}
            className="grid h-5 w-5 shrink-0 cursor-pointer place-items-center rounded-md text-[var(--fg-faint)] transition-colors hover:bg-[var(--clay)] hover:text-[var(--clay-deep)]"
          >
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              className="h-3.5 w-3.5"
            >
              <path d="M3 6h18M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2" />
            </svg>
          </button>
        )}
      </div>
      <div className="flex items-center gap-2">
        <span className="text-[11px] text-[var(--fg-faint)]">{when}</span>
        <StatusPill status={conversation.status} size="sm" />
      </div>
      {companyName && (
        <p className="truncate text-[11px] text-[var(--fg-faint)]">
          {companyName}
        </p>
      )}
    </div>
  );
}

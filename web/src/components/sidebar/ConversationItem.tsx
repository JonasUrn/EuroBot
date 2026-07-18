'use client';

import { useState, useEffect, useRef } from 'react';
import { cn } from '@/lib/cn';
import type { Conversation } from '@/types';

interface ConversationItemProps {
  conversation: Conversation & { _titleUpdated?: boolean };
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
  const [isAnimating, setIsAnimating] = useState(false);
  const prevTitleRef = useRef<string | null>(null);

  const title = conversation.title || 'New Conversation';
  const formattedDate = new Date(conversation.created_at).toLocaleDateString(
    'en-US',
    {
      month: 'short',
      day: 'numeric',
    }
  );

  // Detect title change and trigger animation
  useEffect(() => {
    if (
      prevTitleRef.current !== null &&
      prevTitleRef.current !== title &&
      conversation._titleUpdated
    ) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setIsAnimating(true);
      const timer = setTimeout(() => setIsAnimating(false), 1000);
      return () => clearTimeout(timer);
    }
    prevTitleRef.current = title;
  }, [title, conversation._titleUpdated]);

  return (
    <div
      className={cn(
        'group relative flex cursor-pointer items-center gap-2 rounded-xl px-3 py-2.5 transition-colors',
        isActive
          ? 'bg-[#eef1ff] text-[#1e293b]'
          : 'text-[#475569] hover:bg-[#f5f7fc] hover:text-[#1e293b]'
      )}
      onClick={onClick}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      <svg
        xmlns="http://www.w3.org/2000/svg"
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="shrink-0"
      >
        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
      </svg>

      <div className="flex-1 min-w-0">
        <p
          className={cn(
            'truncate text-sm',
            isAnimating && 'animate-typewriter'
          )}
        >
          {title}
        </p>
        {companyName && (
          <p className="truncate text-xs text-[#94a3b8]">{companyName}</p>
        )}
      </div>

      {(isActive || isHovered) && (
        <div className="flex items-center gap-1 text-[#64748b]">
          <button
            type="button"
            aria-label="Delete conversation"
            className="flex h-5 w-5 items-center justify-center rounded hover:bg-[#ffe8ef] hover:text-[#ff4c7a]"
            onClick={(e) => {
              e.stopPropagation();
              onDelete();
            }}
          >
            <svg
              viewBox="0 0 24 24"
              className="h-3.5 w-3.5"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M3 6h18M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2" />
            </svg>
          </button>
          {isActive && (
            <span className="ml-1 inline-block h-2 w-2 rounded-full bg-[#5f66f8]" />
          )}
        </div>
      )}

      {!isActive && !isHovered && (
        <span className="text-xs text-foreground-muted">{formattedDate}</span>
      )}
    </div>
  );
}

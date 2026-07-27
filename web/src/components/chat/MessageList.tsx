'use client';

import { useEffect, useRef } from 'react';
import { MessageBubble } from './MessageBubble';
import { Spinner } from '@/components/ui';
import type { ChatMessage } from '@/types';

interface MessageListProps {
  messages: ChatMessage[];
  isLoading: boolean;
  isStreaming: boolean;
  /** Tighter spacing and type for the embedded widget. */
  compact?: boolean;
}

function WelcomePlaceholder() {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-3.5 px-6 text-center">
      <div className="grid h-14 w-14 place-items-center rounded-2xl bg-[var(--indigo-tint)] text-[var(--indigo)]">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          className="h-6 w-6"
        >
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
        </svg>
      </div>
      <div>
        <h2 className="text-[17px] font-semibold tracking-[-0.01em]">
          Ask your question
        </h2>
        <p className="mt-1.5 max-w-sm text-[13px] leading-[1.6] text-[var(--fg-muted)] text-pretty">
          The assistant answers straight away, and passes you to a person when
          it cannot.
        </p>
      </div>
    </div>
  );
}

export function MessageList({
  messages,
  isLoading,
  isStreaming,
  compact = false,
}: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isStreaming]);

  if (isLoading) {
    return (
      <div className="grid flex-1 place-items-center">
        <Spinner size="lg" className="text-[var(--fg-faint)]" />
      </div>
    );
  }

  if (messages.length === 0) {
    return <WelcomePlaceholder />;
  }

  return (
    <div className="min-h-0 flex-1 overflow-y-auto py-5">
      <div
        className={compact ? 'px-4' : 'mx-auto max-w-[720px] px-5 md:px-6'}
      >
        {messages.map((message, index) => (
          <MessageBubble
            key={message.id}
            message={message}
            compact={compact}
            isStreaming={
              isStreaming &&
              index === messages.length - 1 &&
              message.role === 'assistant'
            }
          />
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}

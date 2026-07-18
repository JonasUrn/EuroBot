'use client';

import { useEffect, useRef } from 'react';
import { MessageBubble } from './MessageBubble';
import { Spinner } from '@/components/ui';
import type { ChatMessage } from '@/types';

interface MessageListProps {
  messages: ChatMessage[];
  isLoading: boolean;
  isStreaming: boolean;
}

function WelcomePlaceholder() {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-4 px-4 text-center">
      {/* Robot Icon */}
      <div className="flex h-16 w-16 items-center justify-center rounded-full border border-[#d9e0f2] bg-white">
        <svg
          xmlns="http://www.w3.org/2000/svg"
          width="32"
          height="32"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="text-[#5f66f8]"
        >
          <rect width="18" height="10" x="3" y="11" rx="2" />
          <circle cx="12" cy="5" r="2" />
          <path d="M12 7v4" />
          <line x1="8" x2="8" y1="16" y2="16" />
          <line x1="16" x2="16" y1="16" y2="16" />
        </svg>
      </div>

      <div className="space-y-2">
        <h2 className="text-lg font-medium text-[#1e293b]">
          Start a new conversation
        </h2>
        <p className="max-w-md text-sm text-[#64748b]">
          What do you need help with?
        </p>
      </div>
    </div>
  );
}

export function MessageList({
  messages,
  isLoading,
  isStreaming,
}: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isStreaming]);

  if (isLoading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <Spinner size="lg" />
      </div>
    );
  }

  // Show welcome placeholder if no messages yet
  if (messages.length === 0) {
    return <WelcomePlaceholder />;
  }

  return (
    <div className="flex-1 overflow-y-auto px-2 md:px-6">
      <div className="flex flex-col gap-3 py-4">
        {messages.map((message, index) => (
          <MessageBubble
            key={message.id}
            message={message}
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

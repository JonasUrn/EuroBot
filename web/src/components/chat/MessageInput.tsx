'use client';

import {
  useState,
  useRef,
  useEffect,
  type FormEvent,
  type KeyboardEvent,
} from 'react';
import { cn } from '@/lib/cn';
import { IconButton } from '@/components/ui';

interface MessageInputProps {
  onSend: (content: string) => void;
  disabled?: boolean;
  placeholder?: string;
}

export function MessageInput({
  onSend,
  disabled,
  placeholder = 'Type a message...',
}: MessageInputProps) {
  const [value, setValue] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-resize textarea
  useEffect(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      textarea.style.height = 'auto';
      textarea.style.height = `${Math.min(textarea.scrollHeight, 200)}px`;
    }
  }, [value]);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (value.trim() && !disabled) {
      onSend(value.trim());
      setValue('');
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="border-t border-[#e5e9f2] bg-white/70 p-3 md:p-4"
    >
      <div className="mx-auto flex max-w-4xl items-end gap-2">
        <div className="relative flex-1">
          <textarea
            ref={textareaRef}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={placeholder}
            disabled={disabled}
            rows={1}
            className={cn(
              'w-full resize-none overflow-hidden rounded-full border border-[#dce3f3] bg-white px-5 py-3 pr-12 text-[#1e293b] placeholder:text-[#94a3b8] focus:border-[#5f66f8] focus:outline-none focus:ring-1 focus:ring-[#5f66f8]',
              disabled && 'opacity-50 cursor-not-allowed'
            )}
          />
          <div className="absolute inset-y-0 right-2 flex items-center">
            <IconButton
              type="submit"
              icon={
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  width="20"
                  height="20"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M22 2L11 13" />
                  <path d="M22 2l-7 20-4-9-9-4 20-7z" />
                </svg>
              }
              label="Send message"
              variant="primary"
              disabled={disabled || !value.trim()}
              className="rounded-full bg-[#5f66f8] text-white hover:bg-[#4f57ee] focus:ring-0 focus:ring-offset-0"
            />
          </div>
        </div>
      </div>
      <p className="mt-2 text-center text-xs text-[#94a3b8]">
        Press Enter to send, Shift+Enter for new line
      </p>
    </form>
  );
}

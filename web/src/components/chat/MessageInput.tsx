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
  /** Tighter chrome and no hint line — for the embedded widget. */
  compact?: boolean;
}

export function MessageInput({
  onSend,
  disabled,
  placeholder = 'Type your message…',
  compact = false,
}: MessageInputProps) {
  const [value, setValue] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-resize textarea
  useEffect(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      textarea.style.height = 'auto';
      textarea.style.height = `${Math.min(textarea.scrollHeight, 120)}px`;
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
      className={cn(
        'shrink-0 border-t border-[var(--border-soft)]',
        compact ? 'px-3.5 pt-3 pb-3.5' : 'px-5 pt-3.5 pb-5'
      )}
    >
      <div className={compact ? '' : 'mx-auto max-w-[720px]'}>
        <div
          className={cn(
            'flex items-end gap-2.5 border border-[var(--border-strong)] bg-[var(--bg-raised)] transition-[border-color,box-shadow] focus-within:border-[var(--indigo)] focus-within:ring-[3px] focus-within:ring-[var(--indigo-tint)]',
            compact
              ? 'rounded-2xl py-1.5 pr-1.5 pl-3.5'
              : 'rounded-[18px] py-2 pr-2 pl-4',
            disabled && 'opacity-60'
          )}
        >
          <textarea
            ref={textareaRef}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={placeholder}
            disabled={disabled}
            rows={1}
            className={cn(
              'max-h-[120px] flex-1 resize-none border-0 bg-transparent py-2 leading-[1.55] outline-none placeholder:text-[var(--fg-faint)]',
              compact
                ? 'min-h-[30px] text-[13px]'
                : 'min-h-[38px] text-[13.5px]'
            )}
          />
          <IconButton
            type="submit"
            label="Send message"
            variant="accent"
            size={compact ? 'md' : 'lg'}
            disabled={disabled || !value.trim()}
            icon={
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.9"
                className={compact ? 'h-[15px] w-[15px]' : 'h-[17px] w-[17px]'}
              >
                <path d="M22 2 11 13" />
                <path d="M22 2l-7 20-4-9-9-4 20-7z" />
              </svg>
            }
          />
        </div>
        {!compact && (
          <p className="mt-2.5 px-0.5 text-[11.5px] text-[var(--fg-faint)]">
            Enter sends · Shift + Enter starts a new line
          </p>
        )}
      </div>
    </form>
  );
}

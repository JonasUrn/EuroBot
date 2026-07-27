'use client';

import { Button } from '@/components/ui';

interface NewChatButtonProps {
  onClick: () => void;
  disabled?: boolean;
}

export function NewChatButton({ onClick, disabled }: NewChatButtonProps) {
  return (
    <Button
      onClick={onClick}
      disabled={disabled}
      size="lg"
      className="w-full rounded-xl text-[13.5px]"
    >
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.2"
        className="h-[15px] w-[15px]"
      >
        <path d="M12 5v14M5 12h14" />
      </svg>
      Ask something new
    </Button>
  );
}

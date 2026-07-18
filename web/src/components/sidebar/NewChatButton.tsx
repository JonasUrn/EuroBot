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
      className="h-10 w-full justify-center gap-2 rounded-full bg-[#5f66f8] text-white hover:bg-[#4f57ee]"
      variant="ghost"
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
      >
        <path d="M12 5v14M5 12h14" />
      </svg>
      New chat
    </Button>
  );
}

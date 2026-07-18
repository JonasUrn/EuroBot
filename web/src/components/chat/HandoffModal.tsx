'use client';

import { Button } from '@/components/ui';

interface HandoffModalProps {
  open: boolean;
  onYes: () => void;
  onNo: () => void;
  message?: string;
}

export function HandoffModal({
  open,
  onYes,
  onNo,
  message = "The bot couldn't answer your question. Would you like to connect to a support agent?",
}: HandoffModalProps) {
  if (!open) return null;

  return (
    <div
      className="border-t border-[#e5e9f2] bg-white/80 p-4"
      role="dialog"
      aria-modal="false"
      aria-labelledby="handoff-modal-title"
    >
      <div className="mx-auto w-full max-w-4xl rounded-xl border border-[#dce3f3] bg-white p-4 shadow-sm sm:p-5">
        <div className="flex items-start gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#edf2ff]">
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              stroke="#5864f2"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
              <circle cx="9" cy="7" r="4" />
              <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
              <path d="M16 3.13a4 4 0 0 1 0 7.75" />
            </svg>
          </div>
          <div className="flex-1 min-w-0">
            <h2
              id="handoff-modal-title"
              className="text-sm font-semibold text-[#1e293b]"
            >
              Connect to support
            </h2>
            <p className="mt-1 text-sm text-[#64748b]">{message}</p>
          </div>
        </div>
        <div className="mt-4 flex justify-end gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={onNo}
            className="bg-[#f1f5f9] text-[#475569] border-[#e2e8f0] hover:bg-[#e2e8f0]"
          >
            No, thanks
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={onYes}
            className="bg-[#5864f2] hover:bg-[#4a55e0]"
          >
            Connect now
          </Button>
        </div>
      </div>
    </div>
  );
}

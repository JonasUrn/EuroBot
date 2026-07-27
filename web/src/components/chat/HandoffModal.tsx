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
  message = 'The assistant could not answer that one. Would you like a person to take over?',
}: HandoffModalProps) {
  if (!open) return null;

  return (
    <div
      className="shrink-0 border-t border-[var(--border-soft)] px-5 py-4"
      role="dialog"
      aria-modal="false"
      aria-labelledby="handoff-modal-title"
    >
      <div className="animate-eb-fade mx-auto w-full max-w-[720px] rounded-2xl border border-[var(--border)] bg-[var(--bg-raised)] p-4.5 shadow-[var(--shadow-card)]">
        <div className="flex items-start gap-3">
          <div className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-[var(--indigo-tint)] text-[var(--indigo)]">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              className="h-[18px] w-[18px]"
            >
              <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
              <circle cx="9" cy="7" r="3.4" />
              <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
            </svg>
          </div>
          <div className="min-w-0 flex-1">
            <h2
              id="handoff-modal-title"
              className="text-[14px] font-semibold"
            >
              Bring in a person?
            </h2>
            <p className="mt-1.5 text-[13px] leading-[1.6] text-[var(--fg-muted)]">
              {message}
            </p>
          </div>
        </div>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="secondary" size="sm" onClick={onNo}>
            No, thanks
          </Button>
          <Button size="sm" onClick={onYes}>
            Yes, please
          </Button>
        </div>
      </div>
    </div>
  );
}

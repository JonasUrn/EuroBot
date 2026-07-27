'use client';

import { useState } from 'react';
import type { SignupCodeWithRaw } from '@/types';

interface SignupCodeRevealCardProps {
  code: SignupCodeWithRaw;
  onDismiss: () => void;
}

export function SignupCodeRevealCard({
  code,
  onDismiss,
}: SignupCodeRevealCardProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code.code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore clipboard errors
    }
  };

  return (
    <div className="animate-eb-fade flex flex-wrap items-center gap-5 rounded-[18px] bg-[var(--fg)] px-5 py-4.5 text-[var(--fg-inverse)]">
      <div className="min-w-0 flex-1">
        <p className="font-mono text-[10px] tracking-[0.14em] text-[var(--fg-faint)] uppercase">
          Copy it now — shown once
        </p>
        <p className="mt-2 font-mono text-[22px] tracking-[0.08em] break-all">
          {code.code}
        </p>
        <p className="mt-2 text-[11.5px] text-[var(--fg-faint)]">
          Expires {new Date(code.expires_at).toLocaleString()}
        </p>
      </div>
      <button
        type="button"
        onClick={handleCopy}
        className="shrink-0 cursor-pointer rounded-xl border border-[rgba(245,242,237,.24)] px-4 py-2.5 text-[13px] font-semibold transition-colors hover:bg-[rgba(245,242,237,.1)]"
      >
        {copied ? 'Copied' : 'Copy code'}
      </button>
      <button
        type="button"
        onClick={onDismiss}
        className="shrink-0 cursor-pointer rounded-xl px-2.5 py-2.5 text-[13px] font-semibold text-[var(--fg-faint)] transition-colors hover:text-[var(--fg-inverse)]"
      >
        Dismiss
      </button>
    </div>
  );
}

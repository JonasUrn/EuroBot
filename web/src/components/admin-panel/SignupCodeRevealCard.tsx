'use client';

import { useState } from 'react';
import { Button } from '@/components/ui';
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
    <div className="rounded-xl border border-indigo-500/40 bg-indigo-500/5 p-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h3 className="text-sm font-semibold uppercase tracking-wider text-indigo-300">
            New signup code — copy now
          </h3>
          <p className="mt-1 text-xs text-slate-400">
            This is the only time the raw value will be shown. After dismissing,
            only the prefix remains.
          </p>
        </div>
        <button
          type="button"
          onClick={onDismiss}
          className="text-xs text-slate-400 hover:text-slate-200"
        >
          Dismiss
        </button>
      </div>
      <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center">
        <code className="flex-1 break-all rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 font-mono text-sm text-slate-100">
          {code.code}
        </code>
        <Button
          type="button"
          onClick={handleCopy}
          className="bg-indigo-500 hover:bg-indigo-400"
        >
          {copied ? 'Copied!' : 'Copy'}
        </Button>
      </div>
      <p className="mt-3 text-xs text-slate-500">
        Expires {new Date(code.expires_at).toLocaleString()}
      </p>
    </div>
  );
}

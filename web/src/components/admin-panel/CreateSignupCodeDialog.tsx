'use client';

import { useState } from 'react';
import { Button, Input, labelClass } from '@/components/ui';
import { adminApi } from '@/api';
import type { SignupCodeWithRaw } from '@/types';

interface CreateSignupCodeDialogProps {
  open: boolean;
  onClose: () => void;
  onCreated: (code: SignupCodeWithRaw) => void;
}

export function CreateSignupCodeDialog({
  open,
  onClose,
  onCreated,
}: CreateSignupCodeDialogProps) {
  const [notes, setNotes] = useState('');
  const [bypassCap, setBypassCap] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const created = await adminApi.createSignupCode({
        notes: notes.trim() ? notes.trim() : null,
        max_active_companies_override: bypassCap,
      });
      onCreated(created);
      setNotes('');
      setBypassCap(true);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'That code could not be created.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-[rgba(31,29,26,.34)] px-4">
      <div className="animate-eb-fade w-full max-w-md rounded-[18px] border border-[var(--border)] bg-[var(--bg-raised)] p-5 shadow-[var(--shadow-overlay)]">
        <h3 className="text-[15px] font-semibold">New signup code</h3>
        <p className="mt-1 text-[12.5px] text-[var(--fg-subtle)]">
          The raw code is shown once. Copy it before dismissing.
        </p>

        <form onSubmit={handleSubmit} className="mt-5 flex flex-col gap-4">
          <div>
            <label htmlFor="code-notes" className={labelClass}>
              Notes (optional)
            </label>
            <Input
              id="code-notes"
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="For the Acme demo"
              disabled={submitting}
            />
          </div>

          <label className="flex cursor-pointer items-start gap-2.5">
            <input
              type="checkbox"
              checked={bypassCap}
              onChange={(e) => setBypassCap(e.target.checked)}
              disabled={submitting}
              className="mt-0.5 h-[15px] w-[15px] accent-[var(--indigo)]"
            />
            <span className="text-[12.5px] leading-[1.5] text-[var(--fg-muted)]">
              Bypass the active-companies cap
              <span className="mt-0.5 block text-[11.5px] text-[var(--fg-faint)]">
                Required when the platform is at capacity.
              </span>
            </span>
          </label>

          {error && (
            <p className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] text-[var(--clay-deep)]">
              {error}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-1">
            <Button
              type="button"
              variant="secondary"
              onClick={onClose}
              disabled={submitting}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={submitting} isLoading={submitting}>
              Generate
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}

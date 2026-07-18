'use client';

import { useState } from 'react';
import { Button, Input } from '@/components/ui';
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
      const msg =
        err instanceof Error ? err.message : 'Failed to create signup code.';
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 px-4">
      <div className="w-full max-w-md rounded-xl border border-slate-800 bg-slate-900 p-6 shadow-xl">
        <h3 className="text-lg font-semibold text-slate-100">
          Generate signup code
        </h3>
        <p className="mt-1 text-sm text-slate-400">
          The raw code is revealed only once. Copy it before closing.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label
              htmlFor="code-notes"
              className="block text-sm font-medium text-slate-200"
            >
              Notes (optional)
            </label>
            <Input
              id="code-notes"
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="For Acme demo"
              disabled={submitting}
              className="mt-2 border-slate-700 bg-slate-950 text-slate-100 placeholder:text-slate-500 focus:border-indigo-500 focus:ring-indigo-500"
            />
          </div>

          <label className="flex items-start gap-3 text-sm text-slate-300">
            <input
              type="checkbox"
              checked={bypassCap}
              onChange={(e) => setBypassCap(e.target.checked)}
              disabled={submitting}
              className="mt-1 h-4 w-4"
            />
            <span>
              Bypass active-companies cap
              <span className="mt-0.5 block text-xs text-slate-500">
                Required when platform is at capacity.
              </span>
            </span>
          </label>

          {error && (
            <div className="rounded-lg border border-red-900/50 bg-red-950/40 px-3 py-2 text-sm text-red-300">
              {error}
            </div>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <Button
              type="button"
              variant="secondary"
              onClick={onClose}
              disabled={submitting}
              className="border-slate-700 bg-slate-900 text-slate-200 hover:bg-slate-800"
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={submitting}
              isLoading={submitting}
              className="bg-indigo-500 hover:bg-indigo-400"
            >
              Generate
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}

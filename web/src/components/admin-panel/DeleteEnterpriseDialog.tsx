'use client';

import { useState } from 'react';
import { Button, Input } from '@/components/ui';
import { adminApi } from '@/api';
import type { CascadeDeleteResponse } from '@/types';

interface DeleteEnterpriseDialogProps {
  open: boolean;
  enterpriseId: string;
  enterpriseName: string;
  onClose: () => void;
  onDeleted: (result: CascadeDeleteResponse) => void;
}

export function DeleteEnterpriseDialog({
  open,
  enterpriseId,
  enterpriseName,
  onClose,
  onDeleted,
}: DeleteEnterpriseDialogProps) {
  const [confirmText, setConfirmText] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!open) return null;

  const canDelete = confirmText.trim() === enterpriseName;

  const handleDelete = async () => {
    if (!canDelete) return;
    setError(null);
    setSubmitting(true);
    try {
      const result = await adminApi.deleteEnterprise(enterpriseId);
      onDeleted(result);
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : 'Failed to delete enterprise.';
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 px-4">
      <div className="w-full max-w-md rounded-xl border border-red-900/40 bg-slate-900 p-6 shadow-xl">
        <h3 className="text-lg font-semibold text-red-300">
          Delete {enterpriseName}?
        </h3>
        <p className="mt-2 text-sm text-slate-300">
          This cascades through all enterprise data: users, conversations,
          documents (including vector embeddings), chat history, tokens, and
          settings. This cannot be undone.
        </p>

        <label
          htmlFor="confirm-name"
          className="mt-5 block text-sm font-medium text-slate-200"
        >
          Type the company name to confirm
        </label>
        <Input
          id="confirm-name"
          type="text"
          value={confirmText}
          onChange={(e) => setConfirmText(e.target.value)}
          disabled={submitting}
          placeholder={enterpriseName}
          className="mt-2 border-slate-700 bg-slate-950 text-slate-100 placeholder:text-slate-500 focus:border-red-500 focus:ring-red-500"
        />

        {error && (
          <div className="mt-4 rounded-lg border border-red-900/50 bg-red-950/40 px-3 py-2 text-sm text-red-300">
            {error}
          </div>
        )}

        <div className="mt-6 flex justify-end gap-3">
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
            type="button"
            variant="danger"
            onClick={handleDelete}
            disabled={!canDelete || submitting}
            isLoading={submitting}
          >
            {submitting ? 'Deleting…' : 'Delete permanently'}
          </Button>
        </div>
      </div>
    </div>
  );
}

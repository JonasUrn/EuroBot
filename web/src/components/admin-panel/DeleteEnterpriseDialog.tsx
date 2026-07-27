'use client';

import { useState } from 'react';
import { Button, Input, labelClass } from '@/components/ui';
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
      setError(
        err instanceof Error
          ? err.message
          : 'That workspace could not be deleted.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-[rgba(31,29,26,.34)] px-4">
      <div className="animate-eb-fade w-full max-w-md rounded-[18px] border border-[rgba(176,92,69,.3)] bg-[var(--bg-raised)] p-5 shadow-[var(--shadow-overlay)]">
        <h3 className="text-[15px] font-semibold text-[var(--clay-deep)]">
          Delete {enterpriseName}?
        </h3>
        <p className="mt-2 text-[12.5px] leading-[1.6] text-[var(--fg-muted)]">
          This cascades through every piece of workspace data: people,
          conversations, documents (including their embeddings), chat history,
          tokens and settings. It cannot be undone.
        </p>

        <label htmlFor="confirm-name" className={`mt-5 ${labelClass}`}>
          Type the company name to confirm
        </label>
        <Input
          id="confirm-name"
          type="text"
          value={confirmText}
          onChange={(e) => setConfirmText(e.target.value)}
          disabled={submitting}
          placeholder={enterpriseName}
        />

        {error && (
          <p className="mt-4 rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] text-[var(--clay-deep)]">
            {error}
          </p>
        )}

        <div className="mt-5 flex justify-end gap-2">
          <Button
            type="button"
            variant="secondary"
            onClick={onClose}
            disabled={submitting}
          >
            Cancel
          </Button>
          <Button
            type="button"
            variant="danger"
            onClick={() => void handleDelete()}
            disabled={!canDelete || submitting}
            isLoading={submitting}
          >
            Delete permanently
          </Button>
        </div>
      </div>
    </div>
  );
}

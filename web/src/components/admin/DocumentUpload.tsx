'use client';

import {
  useState,
  useRef,
  useCallback,
  useEffect,
  type ChangeEvent,
  type DragEvent,
} from 'react';
import { Button, Card, Spinner, Toast } from '@/components/ui';
import { useAuth } from '@/context';
import { documentsApi, orgSettingsApi, type UsageSummary } from '@/api';
import { cn } from '@/lib/cn';

const ACCEPTED_EXTENSIONS = ['.txt', '.pdf', '.docx'];
const MAX_FILE_SIZE = 10 * 1024 * 1024; // 10MB
const MIN_SPINNER_VISIBLE_MS = 700;

interface DocumentUploadProps {
  onUploadSuccess: () => void;
}

export function DocumentUpload({ onUploadSuccess }: DocumentUploadProps) {
  const { user } = useAuth();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [enterpriseLevel, setEnterpriseLevel] = useState(true);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [usage, setUsage] = useState<UsageSummary | null>(null);

  const loadUsage = useCallback(async () => {
    try {
      setUsage(await orgSettingsApi.getUsage());
    } catch {
      setUsage(null);
    }
  }, []);

  useEffect(() => {
    loadUsage();
  }, [loadUsage]);

  const validateFile = (file: File): string | null => {
    const extension = '.' + file.name.split('.').pop()?.toLowerCase();
    if (!ACCEPTED_EXTENSIONS.includes(extension)) {
      return `EuroBot can read ${ACCEPTED_EXTENSIONS.join(', ')} files only.`;
    }
    if (file.size > MAX_FILE_SIZE) {
      return 'That file is over the 10 MB limit.';
    }
    return null;
  };

  const limitReached =
    usage?.is_embedding_limit_reached || usage?.is_storage_limit_reached;

  const handleUpload = useCallback(
    async (file: File) => {
      if (!user) return;

      if (usage?.is_embedding_limit_reached) {
        setError(
          `Your reading credit has been used up. Email ${usage.contact_email} to continue.`
        );
        return;
      }

      if (usage?.is_storage_limit_reached) {
        setError('Your storage is full — remove a document to add a new one.');
        return;
      }

      const validationError = validateFile(file);
      if (validationError) {
        setError(validationError);
        return;
      }

      setIsUploading(true);
      setError(null);
      setSuccessMessage(null);
      const uploadStartTime = Date.now();

      try {
        await documentsApi.upload(file, enterpriseLevel);
        setSuccessMessage(`${file.name} is uploaded and indexed.`);
        await loadUsage();
        onUploadSuccess();
      } catch (err) {
        setError(
          err instanceof Error ? err.message : 'That upload did not go through.'
        );
      } finally {
        const elapsed = Date.now() - uploadStartTime;
        if (elapsed < MIN_SPINNER_VISIBLE_MS) {
          await new Promise((resolve) =>
            setTimeout(resolve, MIN_SPINNER_VISIBLE_MS - elapsed)
          );
        }
        setIsUploading(false);
      }
    },
    [user, usage, enterpriseLevel, loadUsage, onUploadSuccess]
  );

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      handleUpload(file);
    }
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleDragOver = useCallback((e: DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback((e: DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  }, []);

  const handleDrop = useCallback(
    (e: DragEvent) => {
      e.preventDefault();
      setIsDragging(false);
      const file = e.dataTransfer.files?.[0];
      if (file) {
        handleUpload(file);
      }
    },
    [handleUpload]
  );

  return (
    <Card padding="sm">
      {successMessage && (
        <Toast
          message={successMessage}
          type="info"
          onDismiss={() => setSuccessMessage(null)}
        />
      )}

      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={cn(
          'rounded-2xl border-[1.5px] border-dashed px-4.5 py-6.5 text-center transition-colors',
          isDragging
            ? 'border-[var(--indigo)] bg-[var(--indigo-tint)]'
            : 'border-[rgba(31,29,26,.16)] bg-[var(--bg-sunken)]',
          isUploading && 'pointer-events-none'
        )}
      >
        {isUploading ? (
          <div className="flex flex-col items-center gap-3 py-2">
            <Spinner size="lg" className="text-[var(--indigo)]" />
            <p className="text-[13px] font-medium text-[var(--fg-muted)]">
              Reading your document…
            </p>
          </div>
        ) : (
          <>
            <div className="mx-auto grid h-[38px] w-[38px] place-items-center rounded-xl bg-[var(--indigo-tint)] text-[var(--indigo)]">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                className="h-[18px] w-[18px]"
              >
                <path d="M12 16V4" />
                <path d="m7 9 5-5 5 5" />
                <path d="M20 16v3a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1v-3" />
              </svg>
            </div>
            <p className="mt-3 text-[14px] font-semibold">Drop a file here</p>
            <p className="mt-1 text-[12.5px] text-[var(--fg-subtle)]">
              PDF, Word or plain text · up to 10 MB
            </p>
            <Button
              className="mt-3.5"
              onClick={() => fileInputRef.current?.click()}
              disabled={limitReached}
            >
              Choose a file
            </Button>
          </>
        )}
      </div>

      <input
        ref={fileInputRef}
        type="file"
        accept={ACCEPTED_EXTENSIONS.join(',')}
        onChange={handleFileChange}
        className="hidden"
      />

      <label className="mt-3.5 flex cursor-pointer items-start gap-2.5">
        <input
          type="checkbox"
          checked={enterpriseLevel}
          onChange={(e) => setEnterpriseLevel(e.target.checked)}
          className="mt-0.5 h-[15px] w-[15px] accent-[var(--indigo)]"
        />
        <span className="text-[12.5px] leading-[1.5] text-[var(--fg-muted)]">
          Let everyone in the company use this document. Uncheck to keep it to
          yourself while you check it.
        </span>
      </label>

      {error && (
        <p className="mt-3.5 rounded-xl bg-[var(--clay)] px-3.5 py-2.5 text-[12.5px] leading-[1.5] text-[var(--clay-deep)]">
          {error}
        </p>
      )}
      {limitReached && !error && (
        <p className="mt-3.5 rounded-xl bg-[var(--amber)] px-3.5 py-2.5 text-[12.5px] leading-[1.5] text-[#7A5518]">
          {usage?.is_embedding_limit_reached
            ? `Your reading credit has been used up. Email ${usage.contact_email} to continue.`
            : 'Your storage is full — remove a document to add a new one.'}
        </p>
      )}
    </Card>
  );
}

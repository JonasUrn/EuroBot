'use client';

import {
  useState,
  useRef,
  useCallback,
  useEffect,
  type ChangeEvent,
  type DragEvent,
} from 'react';
import { Button, Spinner } from '@/components/ui';
import { useAuth } from '@/context';
import { documentsApi, orgSettingsApi, type UsageSummary } from '@/api';
import { cn } from '@/lib/cn';

const ACCEPTED_EXTENSIONS = ['.txt', '.pdf', '.docx'];
const MAX_FILE_SIZE = 10 * 1024 * 1024; // 10MB
const MIN_SPINNER_VISIBLE_MS = 700;
const MOCK_UPLOAD_SUCCESS_RESPONSE = true;
const MOCK_INDEXING_SUCCESS_RESPONSE = true;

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
  const [isDocumentLoadedSuccessfully, setIsDocumentLoadedSuccessfully] =
    useState<boolean | null>(null);
  const [isDocumentIndexedSuccessfully, setIsDocumentIndexedSuccessfully] =
    useState<boolean | null>(null);
  const [toastPhase, setToastPhase] = useState<'hidden' | 'visible' | 'exit'>(
    'hidden'
  );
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
      return `Invalid file type. Accepted: ${ACCEPTED_EXTENSIONS.join(', ')}`;
    }
    if (file.size > MAX_FILE_SIZE) {
      return 'File size exceeds 10MB limit';
    }
    return null;
  };

  const handleUpload = useCallback(
    async (file: File) => {
      if (!user) return;

      if (usage?.is_embedding_limit_reached) {
        setError(
          `The demo embedding credit has been used. Contact ${usage.contact_email} to continue.`
        );
        return;
      }

      if (usage?.is_storage_limit_reached) {
        setError('The 40MB demo storage limit has been reached.');
        return;
      }

      const validationError = validateFile(file);
      if (validationError) {
        setError(validationError);
        return;
      }

      setIsUploading(true);
      setError(null);
      setIsDocumentLoadedSuccessfully(null);
      setIsDocumentIndexedSuccessfully(null);
      const uploadStartTime = Date.now();

      try {
        await documentsApi.upload(file, enterpriseLevel);
        setIsDocumentLoadedSuccessfully(MOCK_UPLOAD_SUCCESS_RESPONSE);
        setIsDocumentIndexedSuccessfully(MOCK_INDEXING_SUCCESS_RESPONSE);
        await loadUsage();
        onUploadSuccess();
      } catch (err) {
        setIsDocumentLoadedSuccessfully(false);
        setIsDocumentIndexedSuccessfully(false);
        setError(err instanceof Error ? err.message : 'Upload failed');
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

  const handleButtonClick = () => {
    fileInputRef.current?.click();
  };

  useEffect(() => {
    if (
      isDocumentLoadedSuccessfully === null ||
      isDocumentIndexedSuccessfully === null
    ) {
      return;
    }

    setToastPhase('hidden');

    const enterFrame = requestAnimationFrame(() => {
      setToastPhase('visible');
    });

    const exitTimer = setTimeout(() => {
      setToastPhase('exit');
    }, 3000);

    const hideTimer = setTimeout(() => {
      setToastPhase('hidden');
      setIsDocumentLoadedSuccessfully(null);
      setIsDocumentIndexedSuccessfully(null);
    }, 3600);

    return () => {
      cancelAnimationFrame(enterFrame);
      clearTimeout(exitTimer);
      clearTimeout(hideTimer);
    };
  }, [isDocumentLoadedSuccessfully, isDocumentIndexedSuccessfully]);

  return (
    <div className="rounded-xl border border-[#dbe3f4] bg-white p-6 shadow-sm">
      {isDocumentLoadedSuccessfully !== null &&
        isDocumentIndexedSuccessfully !== null && (
          <div className="fixed top-4 left-1/2 z-50 w-800px -translate-x-1/2">
            <div
              className={cn(
                'rounded-2xl border px-5 py-4 shadow-lg transition-all duration-750 ease-in-out will-change-transform',
                toastPhase === 'visible' && 'translate-y-0 opacity-100',
                toastPhase === 'hidden' && '-translate-y-16 opacity-0',
                toastPhase === 'exit' && '-translate-y-16 opacity-0',
                isDocumentLoadedSuccessfully && isDocumentIndexedSuccessfully
                  ? 'border-green-400/70 bg-green-500 text-white'
                  : 'border-red-400/70 bg-red-500 text-white'
              )}
            >
              <p className="text-base font-semibold">
                Document Processing Status
              </p>
              <p className="mt-2 text-sm">
                Upload:{' '}
                {isDocumentLoadedSuccessfully ? 'Successful' : 'Unsuccessful'}
              </p>
              <p className="mt-1 text-sm">
                Indexing:{' '}
                {isDocumentIndexedSuccessfully ? 'Successful' : 'Unsuccessful'}
              </p>
            </div>
          </div>
        )}

      <h2 className="text-lg font-semibold text-[#1f2937] mb-4">
        Upload Document
      </h2>

      <div
        className={cn(
          'border-2 border-dashed rounded-lg p-8 text-center transition-colors bg-[#fcfdff]',
          isDragging
            ? 'border-[#5864f2] bg-[#eef2ff]'
            : 'border-[#d1d5db] hover:border-[#5864f2]',
          isUploading && 'pointer-events-none'
        )}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        {isUploading ? (
          <div className="flex flex-col items-center gap-3">
            <Spinner size="lg" className="text-[#5864f2]" />
            <p className="text-[#6b7280] font-medium">Uploading...</p>
          </div>
        ) : (
          <>
            <svg
              className="mx-auto h-12 w-12 text-foreground-muted"
              xmlns="http://www.w3.org/2000/svg"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={1.5}
                d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"
              />
            </svg>
            <p className="mt-4 text-[#374151] font-medium">
              Drag and drop a file here, or
            </p>
            <Button
              className="mt-3"
              onClick={handleButtonClick}
              disabled={
                isUploading ||
                usage?.is_embedding_limit_reached ||
                usage?.is_storage_limit_reached
              }
            >
              Browse Files
            </Button>
            <p className="mt-3 text-sm text-[#6b7280]">
              Supported: .txt, .pdf, .docx (max 10MB)
            </p>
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

      <div className="mt-4 flex items-center gap-3">
        <label className="flex items-center gap-2 text-sm text-[#374151] cursor-pointer">
          <input
            type="checkbox"
            checked={enterpriseLevel}
            onChange={(e) => setEnterpriseLevel(e.target.checked)}
            className="w-4 h-4 rounded border-border bg-background-secondary text-primary focus:ring-primary"
          />
          Enterprise-wide document (available to all users)
        </label>
      </div>

      {error && <p className="mt-4 text-sm text-red-500">{error}</p>}
      {(usage?.is_embedding_limit_reached ||
        usage?.is_storage_limit_reached) && (
        <p className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {usage.is_embedding_limit_reached
            ? `The demo embedding credit has been used. Contact ${usage.contact_email} to continue.`
            : 'The 40MB demo storage limit has been reached.'}
        </p>
      )}
    </div>
  );
}

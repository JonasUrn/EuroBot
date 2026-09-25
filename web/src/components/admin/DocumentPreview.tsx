'use client';

import { useState, useEffect } from 'react';
import dynamic from 'next/dynamic';
import { documentsApi } from '@/api';
import { Button, Spinner } from '@/components/ui';
import { formatFileSize, formatUploadedAt } from './DocumentList';
import type { Document, DocumentWithContent } from '@/types';

const viewerLoading = () => (
  <div className="grid h-full place-items-center">
    <Spinner size="lg" className="text-[var(--fg-faint)]" />
  </div>
);

const PDFViewer = dynamic(
  () => import('./PDFViewer').then((mod) => mod.PDFViewer),
  { ssr: false, loading: viewerLoading }
);

const DOCXViewer = dynamic(
  () => import('./DOCXViewer').then((mod) => mod.DOCXViewer),
  { ssr: false, loading: viewerLoading }
);

interface DocumentPreviewProps {
  document: Document | null;
  onRemove?: (doc: Document) => void;
}

export function DocumentPreview({ document, onRemove }: DocumentPreviewProps) {
  const [fullDocument, setFullDocument] = useState<DocumentWithContent | null>(
    null
  );
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const documentId = document?.id;

  useEffect(() => {
    if (!documentId) {
      setFullDocument(null);
      return;
    }

    const fetchDocument = async () => {
      setIsLoading(true);
      setError(null);
      try {
        const doc = await documentsApi.get(documentId);
        setFullDocument(doc);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : 'That document could not be read.'
        );
      } finally {
        setIsLoading(false);
      }
    };

    fetchDocument();
  }, [documentId]);

  if (!document) {
    return (
      <div className="grid h-full place-items-center rounded-[18px] border border-[var(--border)] bg-[var(--bg-raised)] shadow-[var(--shadow-card)]">
        <p className="text-[13px] text-[var(--fg-subtle)]">
          Pick a document to read it.
        </p>
      </div>
    );
  }

  const handleDownload = () => {
    if (!fullDocument?.file_data) return;

    const link = window.document.createElement('a');
    link.href = `data:${fullDocument.content_type};base64,${fullDocument.file_data}`;
    link.download = fullDocument.filename;
    link.click();
  };

  const renderContent = () => {
    if (isLoading) return viewerLoading();

    if (error) {
      return (
        <div className="grid h-full place-items-center">
          <p className="text-[13px] text-[var(--clay-deep)]">{error}</p>
        </div>
      );
    }

    if (!fullDocument) return null;

    if (
      fullDocument.content_type === 'text/plain' &&
      fullDocument.text_content
    ) {
      return (
        <pre className="h-full overflow-auto p-5 font-mono text-[12.5px] leading-[1.7] whitespace-pre-wrap text-[var(--fg-strong)]">
          {fullDocument.text_content}
        </pre>
      );
    }

    if (
      fullDocument.content_type === 'application/pdf' &&
      fullDocument.file_data
    ) {
      return <PDFViewer fileData={fullDocument.file_data} />;
    }

    if (
      fullDocument.content_type ===
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document' &&
      fullDocument.file_data
    ) {
      return <DOCXViewer fileData={fullDocument.file_data} />;
    }

    return (
      <div className="flex h-full flex-col items-center justify-center gap-4">
        <p className="text-[13px] text-[var(--fg-subtle)]">
          There is no preview for this kind of file.
        </p>
        {fullDocument.file_data && (
          <Button variant="secondary" onClick={handleDownload}>
            Download it
          </Button>
        )}
      </div>
    );
  };

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-[18px] border border-[var(--border)] bg-[var(--bg-raised)] shadow-[var(--shadow-card)]">
      <div className="flex shrink-0 items-center justify-between gap-3.5 border-b border-[var(--border-soft)] px-4.5 py-3.5">
        <div className="min-w-0">
          <p className="truncate text-[14px] font-semibold">
            {document.filename}
          </p>
          <p className="mt-0.5 font-mono text-[10.5px] text-[var(--fg-faint)]">
            {formatFileSize(document.file_size)} · uploaded{' '}
            {formatUploadedAt(document.uploaded_at)} ·{' '}
            {document.enterprise_level ? 'everyone' : 'just you'}
          </p>
        </div>
        <div className="flex shrink-0 gap-2">
          {fullDocument?.file_data && (
            <Button variant="secondary" size="sm" onClick={handleDownload}>
              Download
            </Button>
          )}
          {onRemove && (
            <Button
              variant="secondary"
              size="sm"
              className="text-[var(--clay-deep)] hover:border-[rgba(176,92,69,.35)] hover:bg-[var(--clay)]"
              onClick={() => onRemove(document)}
            >
              Remove
            </Button>
          )}
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-hidden">{renderContent()}</div>
    </div>
  );
}

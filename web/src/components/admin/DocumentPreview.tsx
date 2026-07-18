'use client';

import { useState, useEffect } from 'react';
import dynamic from 'next/dynamic';
import { documentsApi } from '@/api';
import { Button, Spinner, IconButton } from '@/components/ui';
import type { Document, DocumentWithContent } from '@/types';

const PDFViewer = dynamic(
  () => import('./PDFViewer').then((mod) => mod.PDFViewer),
  {
    ssr: false,
    loading: () => (
      <div className="flex items-center justify-center h-full">
        <Spinner size="lg" />
      </div>
    ),
  }
);

const DOCXViewer = dynamic(
  () => import('./DOCXViewer').then((mod) => mod.DOCXViewer),
  {
    ssr: false,
    loading: () => (
      <div className="flex items-center justify-center h-full">
        <Spinner size="lg" />
      </div>
    ),
  }
);

interface DocumentPreviewProps {
  document: Document | null;
  onClose: () => void;
}

export function DocumentPreview({ document, onClose }: DocumentPreviewProps) {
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
          err instanceof Error ? err.message : 'Failed to load document'
        );
      } finally {
        setIsLoading(false);
      }
    };

    fetchDocument();
  }, [documentId]);

  if (!document) {
    return (
      <div className="h-full rounded-xl border border-[#dbe3f4] bg-white shadow-sm flex items-center justify-center">
        <p className="text-[#6b7280]">Select a document to preview</p>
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
    if (isLoading) {
      return (
        <div className="flex items-center justify-center h-full">
          <Spinner size="lg" />
        </div>
      );
    }

    if (error) {
      return (
        <div className="flex items-center justify-center h-full">
          <p className="text-red-500">{error}</p>
        </div>
      );
    }

    if (!fullDocument) return null;

    // Text files
    if (
      fullDocument.content_type === 'text/plain' &&
      fullDocument.text_content
    ) {
      return (
        <pre className="whitespace-pre-wrap font-mono text-sm text-[#1f2937] p-4 overflow-auto h-full">
          {fullDocument.text_content}
        </pre>
      );
    }

    // PDF files
    if (
      fullDocument.content_type === 'application/pdf' &&
      fullDocument.file_data
    ) {
      return <PDFViewer fileData={fullDocument.file_data} />;
    }

    // DOCX files
    if (
      fullDocument.content_type ===
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document' &&
      fullDocument.file_data
    ) {
      return <DOCXViewer fileData={fullDocument.file_data} />;
    }

    // Fallback
    return (
      <div className="flex flex-col items-center justify-center h-full gap-4">
        <p className="text-foreground-muted">
          Preview not available for this file type
        </p>
        {fullDocument.file_data && (
          <Button onClick={handleDownload}>Download File</Button>
        )}
      </div>
    );
  };

  return (
    <div className="h-full rounded-xl border border-[#dbe3f4] bg-white shadow-sm flex flex-col overflow-hidden">
      <div className="p-4 border-b border-[#e5e7eb] bg-[#f8faff] flex items-center justify-between gap-2">
        <div className="min-w-0 flex-1">
          <h3 className="text-lg font-semibold text-[#1f2937] truncate">
            {document.filename}
          </h3>
          <p className="text-sm text-[#6b7280]">{document.content_type}</p>
        </div>
        <div className="flex items-center gap-1">
          {fullDocument?.file_data && (
            <IconButton
              icon={
                <svg
                  className="w-5 h-5"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"
                  />
                </svg>
              }
              label="Download file"
              onClick={handleDownload}
            />
          )}
          <IconButton
            icon={
              <svg
                className="w-5 h-5"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M6 18L18 6M6 6l12 12"
                />
              </svg>
            }
            label="Close preview"
            onClick={onClose}
          />
        </div>
      </div>

      <div className="flex-1 overflow-hidden">{renderContent()}</div>
    </div>
  );
}

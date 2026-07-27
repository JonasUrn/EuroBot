'use client';

import { useMemo, useState } from 'react';
import { Document, Page, pdfjs } from 'react-pdf';
import { Button, Spinner } from '@/components/ui';
import 'react-pdf/dist/Page/AnnotationLayer.css';
import 'react-pdf/dist/Page/TextLayer.css';

pdfjs.GlobalWorkerOptions.workerSrc = `//unpkg.com/pdfjs-dist@${pdfjs.version}/build/pdf.worker.min.mjs`;

interface PDFViewerProps {
  fileData: string;
}

export function PDFViewer({ fileData }: PDFViewerProps) {
  const [numPages, setNumPages] = useState<number | null>(null);
  const [pageNumber, setPageNumber] = useState(1);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const onDocumentLoadSuccess = ({ numPages }: { numPages: number }) => {
    setNumPages(numPages);
    setIsLoading(false);
  };

  const onDocumentLoadError = (err: Error) => {
    setError(err.message);
    setIsLoading(false);
  };

  const goToPrevPage = () => {
    setPageNumber((prev) => Math.max(prev - 1, 1));
  };

  const goToNextPage = () => {
    setPageNumber((prev) => Math.min(prev + 1, numPages || 1));
  };

  const pdfFile = useMemo(() => ({ data: atob(fileData) }), [fileData]);

  return (
    <div className="flex flex-col h-full">
      {isLoading && (
        <div className="flex items-center justify-center h-full">
          <Spinner size="lg" className="text-[var(--fg-faint)]" />
        </div>
      )}

      {error && (
        <div className="flex items-center justify-center h-full">
          <p className="text-[var(--clay-deep)]">Failed to load PDF: {error}</p>
        </div>
      )}

      <div className="flex-1 overflow-auto flex justify-center bg-[var(--bg-sunken)]">
        <Document
          file={pdfFile}
          onLoadSuccess={onDocumentLoadSuccess}
          onLoadError={onDocumentLoadError}
          loading=""
          className="py-4"
        >
          <Page
            pageNumber={pageNumber}
            renderTextLayer={true}
            renderAnnotationLayer={true}
            className="shadow-lg"
          />
        </Document>
      </div>

      {numPages && (
        <div className="flex items-center justify-center gap-4 p-3 border-t border-[var(--border-soft)] bg-[var(--bg-raised)]">
          <Button
            variant="secondary"
            size="sm"
            onClick={goToPrevPage}
            disabled={pageNumber <= 1}
          >
            Previous
          </Button>
          <span className="font-mono text-[11.5px] text-[var(--fg-subtle)]">
            Page {pageNumber} of {numPages}
          </span>
          <Button
            variant="secondary"
            size="sm"
            onClick={goToNextPage}
            disabled={pageNumber >= numPages}
          >
            Next
          </Button>
        </div>
      )}
    </div>
  );
}

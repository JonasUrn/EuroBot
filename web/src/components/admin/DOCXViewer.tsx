'use client';

import { useRef, useEffect, useState } from 'react';
import { renderAsync } from 'docx-preview';
import { Spinner } from '@/components/ui';

interface DOCXViewerProps {
  fileData: string;
}

export function DOCXViewer({ fileData }: DOCXViewerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!fileData || !containerRef.current) return;

    const loadDocument = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const binary = atob(fileData);
        const bytes = new Uint8Array(binary.length);
        for (let i = 0; i < binary.length; i++) {
          bytes[i] = binary.charCodeAt(i);
        }
        const blob = new Blob([bytes], {
          type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        });

        if (containerRef.current) {
          containerRef.current.innerHTML = '';
          await renderAsync(blob, containerRef.current, undefined, {
            className: 'docx-wrapper',
            inWrapper: true,
            ignoreWidth: true,
            ignoreHeight: false,
            ignoreFonts: false,
            breakPages: true,
            useBase64URL: true,
          });
        }
      } catch (err) {
        setError(
          err instanceof Error ? err.message : 'Failed to load document'
        );
      } finally {
        setIsLoading(false);
      }
    };

    loadDocument();
  }, [fileData]);

  if (error) {
    return (
      <div className="flex items-center justify-center h-full">
        <p className="text-[var(--clay-deep)]">
          Failed to load document: {error}
        </p>
      </div>
    );
  }

  return (
    <div className="h-full overflow-auto bg-[var(--bg-sunken)]">
      {isLoading && (
        <div className="flex items-center justify-center h-full">
          <Spinner size="lg" className="text-[var(--fg-faint)]" />
        </div>
      )}
      <div
        ref={containerRef}
        className="docx-container min-h-full"
        style={{
          display: isLoading ? 'none' : 'block',
        }}
      />
      <style jsx global>{`
        .docx-wrapper {
          background: white;
          padding: 20px;
          min-height: 100%;
          box-sizing: border-box;
          overflow-x: hidden;
        }
        .docx-wrapper > section.docx {
          box-shadow: 0 0 10px rgba(0, 0, 0, 0.1);
          margin: 20px auto;
          background: white;
          max-width: 100% !important;
          width: 100% !important;
          box-sizing: border-box;
        }
      `}</style>
    </div>
  );
}

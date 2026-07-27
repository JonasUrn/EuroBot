'use client';

import { useEffect, useState } from 'react';
import { documentsApi, orgSettingsApi } from '@/api';
import { DocumentUpload } from './DocumentUpload';
import { DocumentList } from './DocumentList';
import { DocumentPreview } from './DocumentPreview';
import { megabytes } from './UsageDashboard';
import type { Document } from '@/types';

export function KnowledgeView() {
  const [selectedDocument, setSelectedDocument] = useState<Document | null>(
    null
  );
  const [refreshTrigger, setRefreshTrigger] = useState(0);
  const [summary, setSummary] = useState<{
    count: number;
    used: number;
    limit: number | null;
  } | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const [documents, usage] = await Promise.all([
          documentsApi.list(1, 1),
          orgSettingsApi.getUsage(),
        ]);
        if (cancelled) return;
        setSummary({
          count: documents.total,
          used: usage.storage_used_bytes,
          limit: usage.storage_limit_bytes,
        });
      } catch {
        if (!cancelled) setSummary(null);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [refreshTrigger]);

  const handleUploadSuccess = () => setRefreshTrigger((prev) => prev + 1);

  const handleRemove = async (doc: Document) => {
    if (!confirm('Remove this document? The bot will stop answering from it.'))
      return;
    try {
      await documentsApi.delete(doc.id);
      setSelectedDocument(null);
      setRefreshTrigger((prev) => prev + 1);
    } catch {
      // The list surfaces its own delete errors; nothing more to do here.
    }
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="shrink-0 border-b border-[var(--border)] px-6 pt-6 pb-4.5 md:px-7">
        <h1 className="text-[21px] font-semibold tracking-[-0.015em]">
          Knowledge
        </h1>
        <p className="mt-1.5 text-[13px] text-[var(--fg-subtle)]">
          Everything the bot is allowed to answer from.
          {summary &&
            ` ${summary.count} document${summary.count === 1 ? '' : 's'}, ${megabytes(summary.used)} used${
              summary.limit ? ` of ${megabytes(summary.limit)}` : ''
            }.`}
        </p>
      </div>

      <div className="flex min-h-0 flex-1 flex-col overflow-y-auto lg:flex-row lg:overflow-hidden">
        <div className="flex shrink-0 flex-col gap-4 border-[var(--border)] p-5 lg:w-[440px] lg:overflow-y-auto lg:border-r">
          <DocumentUpload onUploadSuccess={handleUploadSuccess} />
          <DocumentList
            key={refreshTrigger}
            onSelectDocument={setSelectedDocument}
            selectedDocumentId={selectedDocument?.id}
          />
        </div>

        <div className="flex min-h-[420px] min-w-0 flex-1 flex-col p-5 lg:overflow-hidden">
          <DocumentPreview
            document={selectedDocument}
            onRemove={(doc) => void handleRemove(doc)}
          />
        </div>
      </div>
    </div>
  );
}

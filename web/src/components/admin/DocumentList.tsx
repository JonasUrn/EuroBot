'use client';

import { useState } from 'react';
import { useDocuments } from '@/hooks';
import { Badge, Button, Spinner, Input } from '@/components/ui';
import { cn } from '@/lib/cn';
import type { Document } from '@/types';

interface DocumentListProps {
  onSelectDocument: (doc: Document) => void;
  selectedDocumentId?: string;
}

/** PDF / DOCX / TXT get their own mono tag colour, as in the design. */
function fileTag(doc: Document): { label: string; className: string } {
  const extension = doc.filename.split('.').pop()?.toUpperCase() ?? 'FILE';
  if (doc.content_type === 'application/pdf') {
    return {
      label: 'PDF',
      className: 'bg-[var(--clay)] text-[var(--clay-deep)]',
    };
  }
  if (doc.content_type.includes('wordprocessingml')) {
    return {
      label: 'DOCX',
      className: 'bg-[var(--indigo-tint)] text-[var(--indigo-deep)]',
    };
  }
  return {
    label: extension.slice(0, 4),
    className: 'bg-[var(--grey)] text-[var(--grey-deep)]',
  };
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatUploadedAt(dateString: string): string {
  return new Date(dateString).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
  });
}

export function DocumentList({
  onSelectDocument,
  selectedDocumentId,
}: DocumentListProps) {
  const [page, setPage] = useState(1);
  const [searchQuery, setSearchQuery] = useState('');
  const { documents, hasMore, isLoading, error, deleteDocument } = useDocuments(
    page,
    20
  );
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const normalizedQuery = searchQuery.trim().toLowerCase();
  const filteredDocuments = normalizedQuery
    ? documents.filter(
        (doc) =>
          doc.filename.toLowerCase().includes(normalizedQuery) ||
          doc.project.toLowerCase().includes(normalizedQuery)
      )
    : documents;

  const handleDelete = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    if (!confirm('Remove this document? The bot will stop answering from it.'))
      return;

    setDeleteError(null);
    setDeletingId(id);
    try {
      await deleteDocument(id);
    } catch (err) {
      setDeleteError(
        err instanceof Error
          ? err.message
          : 'That document could not be removed.'
      );
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-[18px] border border-[var(--border)] bg-[var(--bg-raised)] shadow-[var(--shadow-card)]">
      <div className="shrink-0 border-b border-[var(--border-soft)] p-3.5">
        <Input
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="Search documents"
        />
        {deleteError && (
          <p className="mt-2 text-[12px] text-[var(--clay-deep)]">
            {deleteError}
          </p>
        )}
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        {isLoading && documents.length === 0 ? (
          <div className="flex h-32 items-center justify-center">
            <Spinner className="text-[var(--fg-faint)]" />
          </div>
        ) : error ? (
          <p className="p-5 text-[13px] text-[var(--clay-deep)]">
            Could not load documents: {error.message}
          </p>
        ) : filteredDocuments.length === 0 ? (
          <p className="p-6 text-center text-[13px] text-[var(--fg-subtle)]">
            {documents.length === 0
              ? 'No documents yet. Upload one above.'
              : `Nothing matches “${searchQuery.trim()}”.`}
          </p>
        ) : (
          filteredDocuments.map((doc) => {
            const tag = fileTag(doc);
            return (
              <div
                key={doc.id}
                role="button"
                tabIndex={0}
                onClick={() => onSelectDocument(doc)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') onSelectDocument(doc);
                }}
                className={cn(
                  'group flex cursor-pointer items-center gap-3 border-b border-[var(--border-soft)] px-4 py-3.5 transition-colors',
                  selectedDocumentId === doc.id
                    ? 'bg-[#FBF9F6]'
                    : 'hover:bg-[var(--bg-sunken)]'
                )}
              >
                <span
                  className={cn(
                    'grid h-8 w-8 shrink-0 place-items-center rounded-[9px] font-mono text-[9.5px] font-medium',
                    tag.className
                  )}
                >
                  {tag.label}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[13px] font-semibold">
                    {doc.filename}
                  </p>
                  <p className="mt-0.5 font-mono text-[10.5px] text-[var(--fg-faint)]">
                    {formatFileSize(doc.file_size)} ·{' '}
                    {formatUploadedAt(doc.uploaded_at)}
                  </p>
                </div>
                <Badge
                  variant={doc.enterprise_level ? 'sage' : 'neutral'}
                  size="sm"
                >
                  {doc.enterprise_level ? 'Everyone' : 'Just me'}
                </Badge>
                <button
                  type="button"
                  aria-label="Remove document"
                  title="Remove document"
                  onClick={(e) => handleDelete(e, doc.id)}
                  disabled={deletingId === doc.id}
                  className="grid h-7 w-7 shrink-0 cursor-pointer place-items-center rounded-lg text-[var(--fg-faint)] transition-colors hover:bg-[var(--clay)] hover:text-[var(--clay-deep)] disabled:opacity-50"
                >
                  {deletingId === doc.id ? (
                    <Spinner size="sm" />
                  ) : (
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.8"
                      className="h-[14px] w-[14px]"
                    >
                      <polyline points="3 6 5 6 21 6" />
                      <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
                      <path d="M10 11v6" />
                      <path d="M14 11v6" />
                    </svg>
                  )}
                </button>
              </div>
            );
          })
        )}
      </div>

      {(hasMore || page > 1) && (
        <div className="flex shrink-0 items-center justify-between border-t border-[var(--border-soft)] p-3.5">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
          >
            Previous
          </Button>
          <span className="font-mono text-[11px] text-[var(--fg-faint)]">
            Page {page}
          </span>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setPage((p) => p + 1)}
            disabled={!hasMore}
          >
            Next
          </Button>
        </div>
      )}
    </div>
  );
}

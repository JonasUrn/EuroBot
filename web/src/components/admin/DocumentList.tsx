'use client';

import { useState } from 'react';
import { useDocuments } from '@/hooks';
import { Button, Spinner, IconButton, Input } from '@/components/ui';
import { cn } from '@/lib/cn';
import type { Document } from '@/types';

interface DocumentListProps {
  onSelectDocument: (doc: Document) => void;
  selectedDocumentId?: string;
}

export function DocumentList({
  onSelectDocument,
  selectedDocumentId,
}: DocumentListProps) {
  const [page, setPage] = useState(1);
  const [searchQuery, setSearchQuery] = useState('');
  const { documents, total, hasMore, isLoading, error, deleteDocument } =
    useDocuments(page, 20);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const normalizedQuery = searchQuery.trim().toLowerCase();
  const filteredDocuments = normalizedQuery
    ? documents.filter((doc) => {
        const filename = doc.filename.toLowerCase();
        const project = doc.project.toLowerCase();
        return (
          filename.includes(normalizedQuery) ||
          project.includes(normalizedQuery)
        );
      })
    : documents;

  const handleDelete = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    if (!confirm('Are you sure you want to delete this document?')) return;

    setDeleteError(null);
    setDeletingId(id);
    try {
      await deleteDocument(id);
    } catch (err) {
      setDeleteError(
        err instanceof Error
          ? err.message
          : 'Failed to delete document. Please try again.'
      );
    } finally {
      setDeletingId(null);
    }
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const formatDate = (dateString: string): string => {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  };

  const getFileIcon = (contentType: string) => {
    if (contentType === 'application/pdf') {
      return (
        <svg
          className="w-5 h-5 text-red-400"
          fill="currentColor"
          viewBox="0 0 20 20"
        >
          <path
            fillRule="evenodd"
            d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4z"
            clipRule="evenodd"
          />
        </svg>
      );
    }
    if (contentType.includes('wordprocessingml')) {
      return (
        <svg
          className="w-5 h-5 text-blue-400"
          fill="currentColor"
          viewBox="0 0 20 20"
        >
          <path
            fillRule="evenodd"
            d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4z"
            clipRule="evenodd"
          />
        </svg>
      );
    }
    return (
      <svg
        className="w-5 h-5 text-foreground-muted"
        fill="currentColor"
        viewBox="0 0 20 20"
      >
        <path
          fillRule="evenodd"
          d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4z"
          clipRule="evenodd"
        />
      </svg>
    );
  };

  if (isLoading && documents.length === 0) {
    return (
      <div className="flex-1 rounded-xl border border-[#dbe3f4] bg-white p-6 flex items-center justify-center shadow-sm">
        <Spinner />
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex-1 rounded-xl border border-[#dbe3f4] bg-white p-6 shadow-sm">
        <p className="text-red-500">Error loading documents: {error.message}</p>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col rounded-xl border border-[#dbe3f4] bg-white overflow-hidden min-h-0 shadow-sm">
      <div className="p-4 border-b border-[#e5e7eb] bg-[#f8faff]">
        <h2 className="text-lg font-semibold text-[#1f2937]">
          Documents ({total})
        </h2>
        <Input
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="Search documents by name or project"
          className="mt-3"
          rightIcon={
            searchQuery ? (
              <button
                type="button"
                onClick={() => setSearchQuery('')}
                className="text-xs font-medium text-[#64748b] hover:text-[#111827]"
              >
                Clear
              </button>
            ) : undefined
          }
        />
        {normalizedQuery && (
          <p className="mt-2 text-xs text-[#64748b]">
            Showing {filteredDocuments.length} result
            {filteredDocuments.length !== 1 ? 's' : ''} on this page
          </p>
        )}
        {deleteError && (
          <p className="mt-2 text-sm text-red-500">{deleteError}</p>
        )}
      </div>

      <div className="flex-1 overflow-y-auto">
        {documents.length === 0 ? (
          <div className="p-6 text-center text-[#6b7280]">
            No documents uploaded yet
          </div>
        ) : filteredDocuments.length === 0 ? (
          <div className="p-6 text-center text-[#6b7280]">
            No documents found for &quot;{searchQuery.trim()}&quot;
          </div>
        ) : (
          <ul className="divide-y divide-[#eef2f7]">
            {filteredDocuments.map((doc) => (
              <li
                key={doc.id}
                className={cn(
                  'p-4 hover:bg-[#f7f9ff] cursor-pointer transition-colors',
                  selectedDocumentId === doc.id && 'bg-[#f1f5ff]'
                )}
                onClick={() => onSelectDocument(doc)}
              >
                <div className="flex items-center gap-3">
                  {getFileIcon(doc.content_type)}
                  <div className="flex-1 min-w-0">
                    <p className="text-[#111827] font-medium truncate">
                      {doc.filename}
                    </p>
                    <p className="text-sm text-[#6b7280]">
                      {formatFileSize(doc.file_size)} •{' '}
                      {formatDate(doc.uploaded_at)}
                      {doc.enterprise_level && (
                        <span className="ml-2 px-1.5 py-0.5 bg-primary/20 text-primary text-xs rounded">
                          Enterprise
                        </span>
                      )}
                    </p>
                  </div>
                  <IconButton
                    icon={
                      deletingId === doc.id ? (
                        <Spinner size="sm" />
                      ) : (
                        <svg
                          className="w-4 h-4"
                          fill="none"
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                        >
                          <path
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            strokeWidth={2}
                            d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"
                          />
                        </svg>
                      )
                    }
                    label="Delete document"
                    onClick={(e) => handleDelete(e, doc.id)}
                    disabled={deletingId === doc.id}
                  />
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      {(hasMore || page > 1) && (
        <div className="p-4 border-t border-[#e5e7eb] flex justify-between items-center bg-[#fafbff]">
          <Button
            variant="secondary"
            size="sm"
            className="border-[#dbe3f4] bg-white text-[#374151] hover:bg-[#eef2ff]"
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
          >
            Previous
          </Button>
          <span className="text-sm text-[#6b7280]">Page {page}</span>
          <Button
            variant="secondary"
            size="sm"
            className="border-[#dbe3f4] bg-white text-[#374151] hover:bg-[#eef2ff]"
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

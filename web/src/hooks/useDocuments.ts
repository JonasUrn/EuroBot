'use client';

import { useState, useEffect, useCallback } from 'react';
import { documentsApi } from '@/api';
import { useAuth } from '@/context';
import type { Document } from '@/types';

export function useDocuments(page = 1, pageSize = 20) {
  const { user } = useAuth();
  const [documents, setDocuments] = useState<Document[]>([]);
  const [total, setTotal] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);

  const fetchDocuments = useCallback(async () => {
    if (!user) {
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    try {
      const response = await documentsApi.list(page, pageSize);
      setDocuments(response.documents);
      setTotal(response.total);
      setHasMore(response.has_more);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err : new Error('Failed to fetch documents')
      );
    } finally {
      setIsLoading(false);
    }
  }, [user, page, pageSize]);

  useEffect(() => {
    fetchDocuments();
  }, [fetchDocuments]);

  const uploadDocument = useCallback(
    async (file: File, enterpriseLevel: boolean, project?: string) => {
      if (!user) throw new Error('User not authenticated');

      const newDoc = await documentsApi.upload(file, enterpriseLevel, project);
      setDocuments((prev) => [newDoc, ...prev]);
      setTotal((prev) => prev + 1);
      return newDoc;
    },
    [user]
  );

  const deleteDocument = useCallback(async (id: string) => {
    await documentsApi.delete(id);
    setDocuments((prev) => prev.filter((d) => d.id !== id));
    setTotal((prev) => prev - 1);
  }, []);

  return {
    documents,
    total,
    hasMore,
    isLoading,
    error,
    uploadDocument,
    deleteDocument,
    refetch: fetchDocuments,
  };
}

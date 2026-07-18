'use client';

import { useState, useEffect, useCallback } from 'react';
import { conversationsApi } from '@/api';
import { useAuth } from '@/context';
import type { Conversation } from '@/types';

export function useConversations() {
  const { user } = useAuth();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);

  const fetchConversations = useCallback(async () => {
    if (!user) {
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    try {
      const response = await conversationsApi.list();
      setConversations(response.conversations);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err : new Error('Failed to fetch conversations')
      );
    } finally {
      setIsLoading(false);
    }
  }, [user]);

  useEffect(() => {
    fetchConversations();
  }, [fetchConversations]);

  const createConversation = useCallback(
    async (enterprise_id: string) => {
      if (!user) return null;

      const newConversation = await conversationsApi.create(enterprise_id);
      setConversations((prev) => [newConversation, ...prev]);
      return newConversation;
    },
    [user]
  );

  const deleteConversation = useCallback(async (id: string) => {
    await conversationsApi.delete(id);
    setConversations((prev) => prev.filter((c) => c.id !== id));
  }, []);

  const updateConversationTitle = useCallback(
    async (id: string, title: string) => {
      const updated = await conversationsApi.update(id, { title });
      setConversations((prev) => prev.map((c) => (c.id === id ? updated : c)));
      return updated;
    },
    []
  );

  const refreshConversation = useCallback(async (id: string) => {
    try {
      const updated = await conversationsApi.get(id);
      setConversations((prev) =>
        prev.map((c) =>
          c.id === id ? { ...c, ...updated, _titleUpdated: true } : c
        )
      );
      return updated;
    } catch {
      return null;
    }
  }, []);

  return {
    conversations,
    isLoading,
    error,
    createConversation,
    deleteConversation,
    updateConversationTitle,
    refreshConversation,
    refetch: fetchConversations,
  };
}

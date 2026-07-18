'use client';

import { useState, useEffect, useCallback } from 'react';
import { messagesApi } from '@/api';
import type { ChatMessage } from '@/types';

export function useMessages(conversationId: string | null) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const fetchMessages = useCallback(async (id: string) => {
    setIsLoading(true);
    try {
      const response = await messagesApi.getHistory(id);
      setMessages(response.messages);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err : new Error('Failed to fetch messages')
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (conversationId) {
      fetchMessages(conversationId);
    } else {
      setMessages([]);
    }
  }, [conversationId, fetchMessages]);

  const addMessage = useCallback((message: ChatMessage) => {
    setMessages((prev) => [...prev, message]);
  }, []);

  const updateLastMessage = useCallback(
    (contentOrMessage: string | Partial<ChatMessage>) => {
      setMessages((prev) => {
        if (prev.length === 0) return prev;
        const updated = [...prev];
        const last = updated[updated.length - 1];
        const patch =
          typeof contentOrMessage === 'string'
            ? { content: contentOrMessage }
            : contentOrMessage;
        updated[updated.length - 1] = { ...last, ...patch };
        return updated;
      });
    },
    []
  );

  const removeLastMessage = useCallback(() => {
    setMessages((prev) => prev.slice(0, -1));
  }, []);

  const clearMessages = useCallback(() => {
    setMessages([]);
  }, []);

  const refetch = useCallback(async () => {
    if (!conversationId) return;
    await fetchMessages(conversationId);
  }, [conversationId, fetchMessages]);

  const refetchSilent = useCallback(async () => {
    if (!conversationId) return;
    try {
      const response = await messagesApi.getHistory(conversationId);
      setMessages(response.messages);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err : new Error('Failed to fetch messages')
      );
    }
  }, [conversationId]);

  return {
    messages,
    isLoading,
    error,
    addMessage,
    updateLastMessage,
    removeLastMessage,
    clearMessages,
    refetch: conversationId ? refetch : undefined,
    refetchSilent: conversationId ? refetchSilent : undefined,
  };
}

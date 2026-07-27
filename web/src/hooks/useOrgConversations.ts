'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import { conversationsApi } from '@/api';
import type {
  Conversation,
  ConversationScope,
  ConversationStatus,
} from '@/types';

/** Mirrors the server-side scope query so live upserts don't leak rows in. */
function matchesScope(
  conversation: Conversation,
  scope: ConversationScope | undefined,
  currentUserId: string | undefined
): boolean {
  if (!scope || scope === 'all') return true;
  const assignee = conversation.assigned_employee_id ?? null;
  if (scope === 'mine') return assignee === currentUserId;
  return assignee === null || assignee === currentUserId;
}

export function useOrgConversations(
  limit: number = 10,
  status?: ConversationStatus,
  scope?: ConversationScope,
  currentUserId?: string
) {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [total, setTotal] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  // Tracks how many items are visible — used by background polling to
  // refresh all currently loaded rows in a single request.
  const displayedCountRef = useRef(limit);

  const initialFetch = useCallback(async () => {
    displayedCountRef.current = limit;
    setIsLoading(true);
    setConversations([]);
    try {
      const response = await conversationsApi.listOrg(1, limit, status, scope);
      setConversations(response.conversations);
      setTotal(response.total);
      setHasMore(response.has_more);
      displayedCountRef.current = response.conversations.length;
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err : new Error('Failed to fetch conversations')
      );
    } finally {
      setIsLoading(false);
    }
  }, [limit, status, scope]);

  useEffect(() => {
    void initialFetch();
  }, [initialFetch]);

  const upsertConversation = useCallback(
    (conversation: Conversation) => {
      const matchesFilter =
        (status === undefined || conversation.status === status) &&
        matchesScope(conversation, scope, currentUserId);

      setConversations((prev) => {
        const index = prev.findIndex((item) => item.id === conversation.id);

        // If conversation no longer matches filter, remove it
        if (!matchesFilter && index !== -1) {
          return prev.filter((item) => item.id !== conversation.id);
        }

        // If conversation matches filter and exists, update it
        if (matchesFilter && index !== -1) {
          const next = [...prev];
          next[index] = conversation;
          return next;
        }

        // If conversation matches filter and is new, add it
        if (matchesFilter && index === -1) {
          return [conversation, ...prev];
        }

        // Otherwise, no change
        return prev;
      });
    },
    [status, scope, currentUserId]
  );

  const loadMore = useCallback(async () => {
    if (isLoadingMore || !hasMore) return;
    setIsLoadingMore(true);
    try {
      const currentCount = displayedCountRef.current;
      const nextPage = Math.floor(currentCount / limit) + 1;
      const response = await conversationsApi.listOrg(
        nextPage,
        limit,
        status,
        scope
      );
      let addedCount = 0;
      setConversations((prev) => {
        const existingIds = new Set(prev.map((c) => c.id));
        const newItems = response.conversations.filter(
          (c) => !existingIds.has(c.id)
        );
        addedCount = newItems.length;
        return [...prev, ...newItems];
      });
      setTotal(response.total);
      setHasMore(response.has_more);
      displayedCountRef.current = currentCount + addedCount;
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Failed to load more'));
    } finally {
      setIsLoadingMore(false);
    }
  }, [limit, status, scope, hasMore, isLoadingMore]);

  return {
    conversations,
    total,
    isLoading,
    isLoadingMore,
    error,
    hasMore,
    loadMore,
    upsertConversation,
  };
}

'use client';

import { useEffect, useRef } from 'react';
import { getApiBaseUrl } from '@/api/client';
import type { Conversation } from '@/types';

interface OrgConversationEvent {
  type: 'connected' | 'conversation_upsert';
  conversation?: Conversation;
}

interface UseOrgConversationEventsProps {
  enterpriseId: string | null | undefined;
  onConversationUpsert: (conversation: Conversation) => void;
}

function getWsBaseUrl(): string {
  return getApiBaseUrl().replace(/^http/, 'ws');
}

export function useOrgConversationEvents({
  enterpriseId,
  onConversationUpsert,
}: UseOrgConversationEventsProps) {
  const onConversationUpsertRef = useRef(onConversationUpsert);

  useEffect(() => {
    onConversationUpsertRef.current = onConversationUpsert;
  }, [onConversationUpsert]);

  useEffect(() => {
    if (!enterpriseId) return;

    const token = localStorage.getItem('access_token');
    if (!token) return;

    const ws = new WebSocket(
      `${getWsBaseUrl()}/conversations/events/organization/ws`
    );

    ws.onopen = () => {
      ws.send(JSON.stringify({ token }));
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as OrgConversationEvent;
        if (data.type === 'conversation_upsert' && data.conversation) {
          onConversationUpsertRef.current(data.conversation);
        }
      } catch {
        // ignore malformed messages
      }
    };

    ws.onerror = () => {
      ws.close();
    };

    return () => {
      ws.close();
    };
  }, [enterpriseId]);
}

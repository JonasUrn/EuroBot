'use client';

import { useEffect, useRef } from 'react';
import { getApiBaseUrl } from '@/api/client';
import type { Notification } from '@/api/notifications';
import type { Conversation } from '@/types';

interface OrgConversationEvent {
  type: 'connected' | 'conversation_upsert' | 'notification';
  conversation?: Conversation;
  notification?: Notification;
}

interface UseOrgConversationEventsProps {
  enterpriseId: string | null | undefined;
  onConversationUpsert: (conversation: Conversation) => void;
  /**
   * The socket has always carried `notification` events; nothing listened,
   * so the dashboard polled `status=open` every 60 seconds instead. The
   * server sends a notification only to the staff member it is addressed to
   * -- it goes out on a user-keyed channel, not the enterprise one -- so no
   * client-side filtering is needed.
   */
  onNotification?: (notification: Notification) => void;
}

function getWsBaseUrl(): string {
  return getApiBaseUrl().replace(/^http/, 'ws');
}

export function useOrgConversationEvents({
  enterpriseId,
  onConversationUpsert,
  onNotification,
}: UseOrgConversationEventsProps) {
  const onConversationUpsertRef = useRef(onConversationUpsert);
  const onNotificationRef = useRef(onNotification);

  useEffect(() => {
    onConversationUpsertRef.current = onConversationUpsert;
  }, [onConversationUpsert]);

  useEffect(() => {
    onNotificationRef.current = onNotification;
  }, [onNotification]);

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
        } else if (data.type === 'notification' && data.notification) {
          onNotificationRef.current?.(data.notification);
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

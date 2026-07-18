import { useEffect, useRef } from 'react';
import { getApiBaseUrl, getTokenKey } from '@/api/client';

interface WebSocketMessage {
  type: 'connected' | 'message' | 'status_change';
  id?: string | null;
  conversation_id?: string;
  enterprise_id?: string;
  role?: string;
  content?: string;
  status?: string;
  response_type?: string | null;
  answer_type?: string | null;
  total_tokens?: number | null;
  created_at?: string;
}

interface UseConversationWebSocketProps {
  conversationId: string | null;
  onMessage: (message: WebSocketMessage) => void;
  reconnectKey?: string | null;
}

function getWsBaseUrl(): string {
  return getApiBaseUrl().replace(/^http/, 'ws');
}

export function useConversationWebSocket({
  conversationId,
  onMessage,
  reconnectKey,
}: UseConversationWebSocketProps) {
  const wsRef = useRef<WebSocket | null>(null);
  const onMessageRef = useRef(onMessage);

  useEffect(() => {
    onMessageRef.current = onMessage;
  });

  useEffect(() => {
    if (!conversationId) return;

    const token = localStorage.getItem(getTokenKey());
    if (!token) return;

    const ws = new WebSocket(
      `${getWsBaseUrl()}/conversations/${conversationId}/ws`
    );
    wsRef.current = ws;

    ws.onopen = () => {
      ws.send(JSON.stringify({ token }));
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as WebSocketMessage;
        if (
          data.type === 'connected' ||
          data.type === 'message' ||
          data.type === 'status_change'
        ) {
          onMessageRef.current(data);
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
      wsRef.current = null;
    };
  }, [conversationId, reconnectKey]);
}

'use client';

import { useState, useCallback, useRef } from 'react';
import { messagesApi } from '@/api';
import type { ChatMessage, StreamingChunk } from '@/types';

interface UseSendMessageOptions {
  conversationId: string;
  onStreamStart?: () => void;
  onStreamChunk?: (content: string) => void;
  onComplete?: (message: ChatMessage) => void;
  onError?: (error: Error) => void;
}

export function useSendMessage({
  conversationId,
  onStreamStart,
  onStreamChunk,
  onComplete,
  onError,
}: UseSendMessageOptions) {
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef<(() => void) | null>(null);
  const contentRef = useRef('');

  const sendMessage = useCallback(
    async (content: string, targetConversationId?: string) => {
      const resolvedConversationId = targetConversationId || conversationId;
      if (!resolvedConversationId || isStreaming) return;

      setIsStreaming(true);
      contentRef.current = '';
      onStreamStart?.();

      abortRef.current = messagesApi.send(
        resolvedConversationId,
        { content },
        (chunk: StreamingChunk) => {
          if (chunk.error) {
            const streamError = new Error(chunk.error);
            onError?.(streamError);
            setIsStreaming(false);
            return;
          }

          if (typeof chunk.content === 'string' && chunk.content.length > 0) {
            contentRef.current += chunk.content;
            onStreamChunk?.(contentRef.current);
          }

          if (chunk.done) {
            const finalMessage: ChatMessage = {
              id: crypto.randomUUID(),
              conversation_id: resolvedConversationId,
              enterprise_id: 'test-enterprise',
              role: 'assistant',
              content: contentRef.current,
              response_type: chunk.response_type ?? null,
              answer_type: chunk.answer_type ?? null,
              total_tokens: chunk.total_tokens ?? null,
              created_at: new Date().toISOString(),
            };
            onComplete?.(finalMessage);
            setIsStreaming(false);
          }
        },
        (error) => {
          console.error('Streaming error:', error);
          onError?.(error);
          setIsStreaming(false);
        },
        () => {
          setIsStreaming(false);
        }
      );
    },
    [
      conversationId,
      isStreaming,
      onStreamStart,
      onStreamChunk,
      onComplete,
      onError,
    ]
  );

  const cancelStream = useCallback(() => {
    if (abortRef.current) {
      abortRef.current();
      abortRef.current = null;
      setIsStreaming(false);
    }
  }, []);

  return { sendMessage, isStreaming, cancelStream };
}

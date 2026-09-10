'use client';

import { useState, useCallback, useRef } from 'react';
import { messagesApi } from '@/api';
import type { ChatMessage, StreamingChunk } from '@/types';

interface UseSendMessageOptions {
  conversationId: string;
  onStreamStart?: () => void;
  onStreamChunk?: (content: string) => void;
  onComplete?: (message: ChatMessage) => void;
  // The backend can emit more than one `done` event per request: AI-only mode
  // appends a fallback notice as a second assistant message after the reply.
  // That one is a new bubble, not an update to the one that just finished.
  onExtraMessage?: (message: ChatMessage) => void;
  onError?: (error: Error) => void;
}

export function useSendMessage({
  conversationId,
  onStreamStart,
  onStreamChunk,
  onComplete,
  onExtraMessage,
  onError,
}: UseSendMessageOptions) {
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef<(() => void) | null>(null);
  const contentRef = useRef('');
  const completedRef = useRef(false);

  const sendMessage = useCallback(
    async (content: string, targetConversationId?: string) => {
      const resolvedConversationId = targetConversationId || conversationId;
      if (!resolvedConversationId || isStreaming) return;

      setIsStreaming(true);
      contentRef.current = '';
      completedRef.current = false;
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

          // The final event carries the whole answer, not a trailing delta --
          // appending it would render every reply twice.
          if (
            typeof chunk.content === 'string' &&
            chunk.content.length > 0 &&
            !chunk.done
          ) {
            contentRef.current += chunk.content;
            onStreamChunk?.(contentRef.current);
          }

          if (chunk.done) {
            // Paths that send only a final event and no deltas (handoff,
            // reply-limit, empty response, stream error) have nothing
            // accumulated, so the event's own content is the answer.
            const finalContent = contentRef.current || chunk.content || '';
            const finalMessage: ChatMessage = {
              id: crypto.randomUUID(),
              conversation_id: resolvedConversationId,
              enterprise_id: 'test-enterprise',
              role: 'assistant',
              content: finalContent,
              response_type: chunk.response_type ?? null,
              answer_type: chunk.answer_type ?? null,
              total_tokens: chunk.total_tokens ?? null,
              created_at: new Date().toISOString(),
            };
            if (completedRef.current) {
              onExtraMessage?.(finalMessage);
            } else {
              completedRef.current = true;
              onComplete?.(finalMessage);
            }
            contentRef.current = '';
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
      onExtraMessage,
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

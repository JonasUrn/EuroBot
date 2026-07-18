'use client';

import { useState, useCallback } from 'react';
import { useChatContext } from '@/context';
import { useConversationWebSocket } from '@/hooks/useConversationWebSocket';
import { MessageList } from './MessageList';
import { MessageInput } from './MessageInput';
import { EmptyChat } from './EmptyChat';
import { HandoffModal } from './HandoffModal';
import type { ChatMessage, ConversationStatus } from '@/types';

function getInputPlaceholder(
  isStreaming: boolean,
  status: string | undefined
): string {
  if (isStreaming) return 'Waiting for response...';
  if (status === 'open') return 'Waiting for support agent...';
  if (status === 'employee') return 'Type a message...';
  if (status === 'closed') return 'This conversation is closed';
  return 'Type a message...';
}

function StatusBanner({ status }: { status?: string }) {
  if (!status || status === 'bot') return null;

  const config = {
    open: {
      text: 'Waiting for a specialist...',
      bg: 'bg-amber-50 border-amber-200 text-amber-700',
    },
    employee: {
      text: 'Chatting with support agent',
      bg: 'bg-emerald-50 border-emerald-200 text-emerald-700',
    },
    closed: {
      text: 'This conversation has been closed',
      bg: 'bg-gray-50 border-gray-200 text-gray-500',
    },
  }[status];

  if (!config) return null;

  return (
    <div className={`px-4 py-2 text-sm text-center border-b ${config.bg}`}>
      {config.text}
    </div>
  );
}

interface ChatWindowProps {
  onNewChat: () => void;
}

export function ChatWindow({ onNewChat }: ChatWindowProps) {
  const {
    activeConversationId,
    activeConversation,
    messages,
    messagesLoading,
    isStreaming,
    sendMessage,
    showHandoffModal,
    acceptHandoff,
    rejectHandoff,
  } = useChatContext();
  const [wsMessages, setWsMessages] = useState<ChatMessage[]>([]);
  const [wsStatusByConversation, setWsStatusByConversation] = useState<
    Record<string, ConversationStatus>
  >({});

  const wsStatus = activeConversationId
    ? wsStatusByConversation[activeConversationId]
    : undefined;

  const handleWsMessage = useCallback(
    (msg: {
      type: string;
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
    }) => {
      if (msg.type === 'message' && msg.content && msg.role !== 'user') {
        const conversationId =
          msg.conversation_id ?? activeConversationId ?? '';
        const role = msg.role === 'employee' ? 'employee' : 'assistant';
        const newMsg: ChatMessage = {
          id: msg.id ?? crypto.randomUUID(),
          conversation_id: conversationId,
          enterprise_id:
            msg.enterprise_id ?? activeConversation?.enterprise_id ?? '',
          role,
          content: msg.content,
          created_at: msg.created_at ?? new Date().toISOString(),
          response_type:
            (msg.response_type as ChatMessage['response_type']) ?? null,
          answer_type: (msg.answer_type as ChatMessage['answer_type']) ?? null,
          total_tokens: msg.total_tokens ?? null,
        };
        setWsMessages((prev) => {
          if (prev.some((item) => item.id === newMsg.id)) {
            return prev;
          }
          return [...prev, newMsg];
        });
        if (msg.role === 'employee') {
          setWsStatusByConversation((prev) => ({
            ...prev,
            [conversationId]: 'employee',
          }));
        }
      }

      if (msg.type === 'status_change' && msg.status) {
        const conversationId =
          msg.conversation_id ?? activeConversationId ?? undefined;
        if (!conversationId) return;
        setWsStatusByConversation((prev) => ({
          ...prev,
          [conversationId]: msg.status as ConversationStatus,
        }));
      }
    },
    [activeConversation?.enterprise_id, activeConversationId]
  );

  useConversationWebSocket({
    conversationId: activeConversationId ?? null,
    onMessage: handleWsMessage,
  });

  // Merge API messages with WS messages, deduplicating by message id.
  const allMessages = [
    ...messages,
    ...wsMessages.filter(
      (wm) =>
        wm.conversation_id === activeConversationId &&
        !messages.some((m) => m.id === wm.id)
    ),
  ].sort(
    (a, b) =>
      new Date(a.created_at).getTime() - new Date(b.created_at).getTime()
  );

  const inputDisabled =
    isStreaming ||
    (wsStatus ?? activeConversation?.status) === 'open' ||
    (wsStatus ?? activeConversation?.status) === 'closed';

  const inputStatusMessage = getInputPlaceholder(
    isStreaming,
    wsStatus ?? activeConversation?.status
  );

  return (
    <div className="relative flex h-full flex-col">
      {!activeConversationId ? (
        <EmptyChat onNewChat={onNewChat} />
      ) : (
        <>
          <StatusBanner status={wsStatus ?? activeConversation?.status} />
          <MessageList
            messages={allMessages}
            isLoading={messagesLoading}
            isStreaming={isStreaming}
          />
          {showHandoffModal ? (
            <HandoffModal
              open={showHandoffModal}
              onYes={acceptHandoff}
              onNo={rejectHandoff}
            />
          ) : inputDisabled ? (
            <div className="border-t border-[#e5e9f2] bg-white/70 p-4">
              <p className="mx-auto w-full max-w-4xl text-sm text-[#64748b]">
                {inputStatusMessage}
              </p>
            </div>
          ) : (
            <MessageInput
              onSend={sendMessage}
              placeholder={inputStatusMessage}
            />
          )}
        </>
      )}
    </div>
  );
}

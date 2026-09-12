'use client';

import { useState, useCallback } from 'react';
import { useChatContext } from '@/context';
import { useConversationWebSocket } from '@/hooks/useConversationWebSocket';
import { MessageList } from './MessageList';
import { MessageInput } from './MessageInput';
import { EmptyChat } from './EmptyChat';
import { HandoffModal } from './HandoffModal';
import { Avatar, StatusIndicator } from '@/components/ui';
import type { ChatMessage, ConversationStatus } from '@/types';

function getInputPlaceholder(
  isStreaming: boolean,
  status: string | undefined
): string {
  if (isStreaming) return 'Waiting for a reply…';
  if (status === 'open') return 'Waiting for someone to pick this up…';
  if (status === 'closed') return 'This conversation is resolved';
  return 'Type your message…';
}

/** One line under the conversation title — who is answering right now. */
function presenceLine(status: string | undefined, orgName: string) {
  switch (status) {
    case 'open':
      return {
        state: 'away' as const,
        text: 'Waiting for someone at ' + orgName,
      };
    case 'employee':
      return {
        state: 'online' as const,
        text: `Someone from ${orgName} is in this chat`,
      };
    case 'closed':
      return {
        state: 'offline' as const,
        text: 'This conversation is resolved',
      };
    default:
      return { state: 'online' as const, text: 'The assistant is answering' };
  }
}

interface ChatWindowProps {
  onNewChat: () => void;
  /** Tighter chrome and no header — for the embedded widget. */
  compact?: boolean;
}

export function ChatWindow({ onNewChat, compact = false }: ChatWindowProps) {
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
    orgCache,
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

  const status = wsStatus ?? activeConversation?.status;
  const inputDisabled = isStreaming || status === 'open' || status === 'closed';
  const inputStatusMessage = getInputPlaceholder(isStreaming, status);

  const orgName = activeConversation
    ? (orgCache.get(activeConversation.enterprise_id)?.title ?? 'the company')
    : 'the company';
  const presence = presenceLine(status, orgName);

  return (
    <div className="flex h-full min-h-0 flex-col">
      {!activeConversationId ? (
        <EmptyChat onNewChat={onNewChat} />
      ) : (
        <>
          {!compact && (
            <div className="flex shrink-0 items-center gap-3 border-b border-[var(--border-soft)] px-5 py-3.5">
              <Avatar
                tone="dark"
                shape="tile"
                initials={orgName.charAt(0)}
                className="h-8 w-8 rounded-[10px] text-[13px]"
              />
              <div className="min-w-0 flex-1">
                <p className="truncate text-[14px] font-semibold">
                  {activeConversation?.title ?? 'New conversation'}
                </p>
                <StatusIndicator
                  status={presence.state}
                  showLabel
                  label={presence.text}
                  className="mt-0.5"
                />
              </div>
            </div>
          )}

          <MessageList
            messages={allMessages}
            isLoading={messagesLoading}
            isStreaming={isStreaming}
            compact={compact}
          />

          {showHandoffModal ? (
            <HandoffModal
              open={showHandoffModal}
              onYes={acceptHandoff}
              onNo={rejectHandoff}
            />
          ) : inputDisabled ? (
            <div className="shrink-0 border-t border-[var(--border-soft)] px-5 py-4">
              <p className="mx-auto w-full max-w-[720px] text-[12.5px] text-[var(--fg-subtle)]">
                {inputStatusMessage}
              </p>
            </div>
          ) : (
            <MessageInput
              onSend={sendMessage}
              placeholder={inputStatusMessage}
              compact={compact}
            />
          )}
        </>
      )}
    </div>
  );
}

'use client';

import { useState, useEffect, useRef, useCallback } from 'react';
import { useOrgConversations } from '@/hooks';
import { useOrgConversationEvents } from '@/hooks';
import { useMessages } from '@/hooks';
import { useConversationStates } from '@/hooks';
import { useConversationWebSocket } from '@/hooks/useConversationWebSocket';
import { useToast } from '@/hooks/useToast';
import { MessageBubble } from '@/components/chat';
import { Button, Spinner, IconButton, Toast } from '@/components/ui';
import { cn } from '@/lib/cn';
import { useAuth } from '@/context';
import { conversationsApi } from '@/api/conversations';
import { messagesApi } from '@/api/messages';
import type { Conversation, ConversationStatus, ChatMessage } from '@/types';

type StatusFilter = 'all' | ConversationStatus;

const STATUS_LABELS: Record<ConversationStatus, string> = {
  bot: 'Bot',
  open: 'Open',
  employee: 'Taken',
  closed: 'Resolved',
};

const LIMIT_OPTIONS = [10, 25, 50] as const;

function formatWaitTime(
  lastUserMessageAt: string | null | undefined
): string | null {
  if (!lastUserMessageAt) return null;
  // Motor returns naive datetimes (no Z/offset) — treat as UTC
  const ts =
    lastUserMessageAt.endsWith('Z') || lastUserMessageAt.includes('+')
      ? lastUserMessageAt
      : lastUserMessageAt + 'Z';
  const diffMs = Date.now() - new Date(ts).getTime();
  const minutes = Math.floor(diffMs / 60_000);
  if (minutes < 1) return 'Waiting <1m';
  if (minutes < 60) return `Waiting ${minutes}m`;
  const hours = Math.floor(minutes / 60);
  const remainingMins = minutes % 60;
  if (remainingMins === 0) return `Waiting ${hours}h`;
  return `Waiting ${hours}h ${remainingMins}m`;
}

export function OrgConversationsView() {
  const { user } = useAuth();
  const [limit, setLimit] = useState<number>(10);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');
  const [selectedConversation, setSelectedConversation] =
    useState<Conversation | null>(null);
  const [employeeInput, setEmployeeInput] = useState('');
  const [isSending, setIsSending] = useState(false);
  const [isActioning, setIsActioning] = useState(false);
  const [liveMessages, setLiveMessages] = useState<ChatMessage[]>([]);
  const { toast, showToast, dismissToast } = useToast();

  const { states: availableStates } = useConversationStates();

  const activeStatusFilter: StatusFilter =
    statusFilter !== 'all' && !availableStates.includes(statusFilter)
      ? 'all'
      : statusFilter;

  const statusParam: ConversationStatus | undefined =
    activeStatusFilter === 'all' ? undefined : activeStatusFilter;
  const filterOptions: StatusFilter[] = ['all', ...availableStates];

  const {
    conversations,
    total,
    isLoading,
    isLoadingMore,
    error,
    hasMore,
    loadMore,
    upsertConversation,
  } = useOrgConversations(limit, statusParam);

  useOrgConversationEvents({
    enterpriseId: user?.enterprise_id,
    onConversationUpsert: (conversation: Conversation) => {
      upsertConversation(conversation);
      setSelectedConversation((prev) =>
        prev?.id === conversation.id ? conversation : prev
      );
    },
  });

  const handleStatusFilter = (filter: StatusFilter) => {
    setStatusFilter(filter);
  };

  const handleLimitChange = (newLimit: number) => {
    setLimit(newLimit);
  };

  const { messages, isLoading: messagesLoading } = useMessages(
    selectedConversation?.id ?? null
  );

  // sync messages into liveMessages when conversation changes
  useEffect(() => {
    setLiveMessages(messages);
  }, [messages]);

  // Keep selectedConversation in sync with polled list
  const selectedId = selectedConversation?.id ?? null;
  useEffect(() => {
    if (!selectedId || isLoading) return;
    const updated = conversations.find((c) => c.id === selectedId);
    if (!updated) {
      setSelectedConversation(null);
    } else {
      setSelectedConversation(updated);
    }
  }, [conversations, selectedId, isLoading]);

  const handleWsMessage = useCallback(
    (msg: { type: string; role?: string; content?: string }) => {
      if (msg.type === 'message' && msg.role && msg.content) {
        const newMsg: ChatMessage = {
          id: crypto.randomUUID(),
          conversation_id: selectedConversation?.id ?? '',
          enterprise_id: '',
          role: msg.role as ChatMessage['role'],
          content: msg.content,
          created_at: new Date().toISOString(),
          response_type: null,
          total_tokens: null,
        };
        setLiveMessages((prev) => [...prev, newMsg]);
      }
      if (msg.type === 'status_change' && selectedConversation?.id) {
        const id = selectedConversation.id;
        void conversationsApi.get(id).then((fresh) => {
          upsertConversation(fresh);
          setSelectedConversation((prev) => (prev?.id === id ? fresh : prev));
        });
      }
    },
    [selectedConversation?.id, upsertConversation]
  );

  useConversationWebSocket({
    conversationId: selectedConversation?.id ?? null,
    onMessage: handleWsMessage,
    reconnectKey: selectedConversation?.assigned_employee_id ?? null,
  });

  const messagesEndRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [liveMessages]);

  const formatDate = (dateString: string) =>
    new Date(dateString).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });

  const handleAssign = useCallback(async () => {
    if (!selectedConversation) return;
    setIsActioning(true);
    try {
      const updated = await conversationsApi.assign(selectedConversation.id);
      upsertConversation(updated);
      setSelectedConversation(updated);
    } catch {
      showToast('Could not assign conversation. It may already be taken.');
      try {
        const fresh = await conversationsApi.get(selectedConversation.id);
        setSelectedConversation(fresh);
      } catch {
        // will sync on next poll
      }
    } finally {
      setIsActioning(false);
    }
  }, [selectedConversation, showToast]);

  const handleUnassign = useCallback(async () => {
    if (!selectedConversation) return;
    setIsActioning(true);
    try {
      const updated = await conversationsApi.unassign(selectedConversation.id);
      upsertConversation(updated);
      setSelectedConversation(updated);
    } catch {
      showToast('You can only unassign conversations assigned to you.');
    } finally {
      setIsActioning(false);
    }
  }, [selectedConversation, showToast]);

  const handleClose = useCallback(async () => {
    if (!selectedConversation) return;
    setIsActioning(true);
    try {
      const updated = await conversationsApi.close(selectedConversation.id);
      upsertConversation(updated);
      setSelectedConversation(updated);
    } catch {
      showToast('You can only close conversations assigned to you.');
    } finally {
      setIsActioning(false);
    }
  }, [selectedConversation, showToast]);

  const handleSendMessage = useCallback(async () => {
    if (!selectedConversation || !employeeInput.trim()) return;
    setIsSending(true);
    try {
      await messagesApi.sendEmployeeMessage(selectedConversation.id, {
        content: employeeInput.trim(),
      });
      setEmployeeInput('');
    } catch (err) {
      const status = (err as { status?: number })?.status;
      if (status === 404) {
        setSelectedConversation(null);
      } else {
        showToast('Failed to send message.');
      }
    } finally {
      setIsSending(false);
    }
  }, [selectedConversation, employeeInput, showToast]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void handleSendMessage();
    }
  };

  return (
    <div className="flex flex-col h-full">
      {toast && (
        <Toast
          message={toast.message}
          type={toast.type}
          onDismiss={dismissToast}
        />
      )}
      <div className="mb-4 rounded-xl border border-[#dbe3f4] bg-white px-5 py-4 shadow-sm">
        <h2 className="text-2xl font-semibold text-[#1f2937]">Tickets</h2>
        <p className="mt-1 text-sm text-[#6b7280]">
          {total} conversation{total !== 1 ? 's' : ''} total
        </p>
      </div>

      <div className="flex-1 overflow-hidden">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 h-full">
          {/* Left — conversation list */}
          <div className="flex flex-col rounded-xl border border-[#dbe3f4] bg-white overflow-hidden min-h-0 shadow-sm">
            <div className="p-4 border-b border-[#e5e7eb] space-y-3 bg-[#f8faff]">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-lg font-semibold text-[#1f2937]">
                  Conversations
                </h2>
                <div className="flex items-center gap-1.5">
                  <span className="text-xs text-[#6b7280]">Show</span>
                  <div className="flex gap-1">
                    {LIMIT_OPTIONS.map((opt) => (
                      <button
                        key={opt}
                        onClick={() => handleLimitChange(opt)}
                        className={cn(
                          'px-2 py-1 rounded-md text-xs font-medium transition-colors',
                          limit === opt
                            ? 'bg-[#5864f2] text-white'
                            : 'bg-[#edf2ff] text-[#4b5563] hover:bg-[#e0e7ff]'
                        )}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {filterOptions.map((filter) => (
                  <button
                    key={filter}
                    onClick={() => handleStatusFilter(filter)}
                    className={cn(
                      'px-3 py-1.5 rounded-lg text-sm font-medium transition-colors',
                      activeStatusFilter === filter
                        ? 'bg-[#5864f2] text-white shadow-sm'
                        : 'bg-[#edf2ff] text-[#4b5563] hover:bg-[#e0e7ff]'
                    )}
                  >
                    {filter === 'all' ? 'All' : STATUS_LABELS[filter]}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto">
              {isLoading ? (
                <div className="flex items-center justify-center h-32">
                  <Spinner />
                </div>
              ) : error ? (
                <div className="p-4 text-sm text-red-500">
                  Failed to load conversations: {error.message}
                </div>
              ) : conversations.length === 0 ? (
                <div className="p-6 text-center text-[#6b7280] text-sm">
                  No conversations found
                </div>
              ) : (
                <ul className="divide-y divide-[#eef2f7]">
                  {conversations.map((conv) => {
                    const waitTime =
                      conv.status === 'open'
                        ? formatWaitTime(conv.last_user_message_at)
                        : null;
                    return (
                      <li
                        key={conv.id}
                        onClick={() => {
                          if (conv.id !== selectedConversation?.id) {
                            setLiveMessages([]);
                          }
                          setSelectedConversation(conv);
                        }}
                        className={cn(
                          'p-4 cursor-pointer transition-colors hover:bg-[#f7f9ff]',
                          selectedConversation?.id === conv.id && 'bg-[#f1f5ff]'
                        )}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <p className="text-[#111827] font-medium truncate min-w-0">
                            {conv.title ?? 'Untitled conversation'}
                          </p>
                          <span
                            className={cn(
                              'shrink-0 text-xs px-2 py-0.5 rounded',
                              conv.status === 'open' &&
                                'bg-amber-500/20 text-amber-400',
                              conv.status === 'employee' &&
                                'bg-emerald-500/20 text-emerald-400',
                              conv.status === 'closed' &&
                                'bg-foreground-muted/20 text-foreground-muted',
                              conv.status === 'bot' &&
                                'bg-[#e0ecff] text-[#2563eb]'
                            )}
                          >
                            {STATUS_LABELS[conv.status]}
                          </span>
                        </div>
                        <p className="text-sm text-[#6b7280] mt-0.5 truncate">
                          {conv.creator_email ?? 'Anonymous'}
                        </p>
                        {conv.assigned_employee_email && (
                          <p className="text-xs text-emerald-600 mt-0.5 truncate">
                            Assigned to: {conv.assigned_employee_email}
                          </p>
                        )}
                        <div className="flex items-center justify-between mt-0.5">
                          <p className="text-xs text-[#9ca3af]">
                            {formatDate(conv.created_at)}
                          </p>
                          {waitTime && (
                            <span className="text-xs font-medium text-amber-500">
                              {waitTime}
                            </span>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>

            {hasMore && (
              <div className="p-4 border-t border-[#e5e7eb] bg-[#fafbff]">
                <Button
                  variant="secondary"
                  onClick={() => void loadMore()}
                  disabled={isLoadingMore}
                  className="w-full"
                >
                  {isLoadingMore ? (
                    <span className="flex items-center justify-center gap-2">
                      <Spinner size="sm" />
                      Loading…
                    </span>
                  ) : (
                    'Load more'
                  )}
                </Button>
              </div>
            )}
          </div>

          {/* Right — messages + actions */}
          <div className="flex flex-col rounded-xl border border-[#dbe3f4] bg-white overflow-hidden min-h-0 shadow-sm">
            {!selectedConversation ? (
              <div className="flex-1 flex items-center justify-center text-[#6b7280] text-sm">
                Select a conversation to view messages
              </div>
            ) : (
              <>
                {/* Action bar */}
                <div className="p-3 border-b border-[#e5e7eb] bg-[#f8faff] flex items-center gap-2 flex-wrap">
                  {selectedConversation.status === 'open' &&
                    !selectedConversation.assigned_employee_id && (
                      <Button
                        onClick={() => {
                          void handleAssign();
                        }}
                        disabled={isActioning}
                      >
                        Assign to me
                      </Button>
                    )}
                  {selectedConversation.assigned_employee_id === user?.id &&
                    selectedConversation.status !== 'closed' && (
                      <>
                        <Button
                          variant="secondary"
                          onClick={() => void handleUnassign()}
                          disabled={isActioning}
                        >
                          Unassign
                        </Button>
                        <Button
                          variant="secondary"
                          onClick={() => void handleClose()}
                          disabled={isActioning}
                        >
                          Close
                        </Button>
                      </>
                    )}
                  {selectedConversation.assigned_employee_email && (
                    <span className="text-xs text-[#6b7280] ml-auto">
                      Assigned to:{' '}
                      {selectedConversation.assigned_employee_email}
                    </span>
                  )}
                </div>
                {/* Messages */}
                {messagesLoading ? (
                  <div className="flex-1 flex items-center justify-center">
                    <Spinner size="lg" />
                  </div>
                ) : (
                  <div className="flex-1 overflow-y-auto py-4">
                    {liveMessages.length === 0 ? (
                      <div className="h-full flex items-center justify-center text-sm text-[#6b7280]">
                        No messages in this conversation
                      </div>
                    ) : (
                      liveMessages.map((message) => (
                        <MessageBubble
                          key={message.id}
                          message={message}
                          isStreaming={false}
                          variant="admin-light"
                        />
                      ))
                    )}
                    <div ref={messagesEndRef} />
                  </div>
                )}

                {/* Message input — only for the assigned employee */}
                {selectedConversation.assigned_employee_id === user?.id &&
                  selectedConversation.status !== 'closed' && (
                    <div className="p-3 border-t border-[#e5e7eb]">
                      <div className="relative">
                        <textarea
                          value={employeeInput}
                          onChange={(e) => setEmployeeInput(e.target.value)}
                          onKeyDown={handleKeyDown}
                          placeholder="Type a message..."
                          rows={1}
                          className="w-full resize-none overflow-hidden rounded-xl border border-[#dbe3f4] px-4 py-3 pr-12 text-sm outline-none focus:border-[#5864f2] text-[#111827] bg-white"
                        />
                        <div className="absolute inset-y-0 right-2 flex items-center">
                          <IconButton
                            type="button"
                            onClick={handleSendMessage}
                            disabled={isSending || !employeeInput.trim()}
                            icon={
                              <svg
                                xmlns="http://www.w3.org/2000/svg"
                                width="20"
                                height="20"
                                viewBox="0 0 24 24"
                                fill="none"
                                stroke="currentColor"
                                strokeWidth="2"
                                strokeLinecap="round"
                                strokeLinejoin="round"
                              >
                                <path d="M22 2L11 13" />
                                <path d="M22 2l-7 20-4-9-9-4 20-7z" />
                              </svg>
                            }
                            label="Send message"
                            variant="primary"
                          />
                        </div>
                      </div>
                    </div>
                  )}
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

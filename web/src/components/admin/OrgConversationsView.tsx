'use client';

import { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { useOrgConversations } from '@/hooks';
import { useOrgConversationEvents } from '@/hooks';
import { useMessages } from '@/hooks';
import { useConversationStates } from '@/hooks';
import { useConversationWebSocket } from '@/hooks/useConversationWebSocket';
import { useToast } from '@/hooks/useToast';
import { MessageBubble } from '@/components/chat';
import {
  Button,
  Spinner,
  IconButton,
  Toast,
  StatusPill,
  CONVERSATION_STATUS,
  Input,
} from '@/components/ui';
import { cn } from '@/lib/cn';
import { languageAdminLabel } from '@/lib';
import { useAuth } from '@/context';
import { usersApi } from '@/api';
import { conversationsApi } from '@/api/conversations';
import { messagesApi } from '@/api/messages';
import type {
  Conversation,
  ConversationScope,
  ConversationStatus,
  ChatMessage,
} from '@/types';

type StatusFilter = 'all' | ConversationStatus;

const SCOPE_LABELS: Record<ConversationScope, string> = {
  mine: 'Assigned to me',
  mine_or_unassigned: 'Mine + unassigned',
  all: 'Everything in the org',
};

const ADMIN_ROLES = ['admin', 'owner'];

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

function formatWhen(dateString: string) {
  const date = new Date(dateString);
  const today = new Date();
  const isToday = date.toDateString() === today.toDateString();
  if (isToday) {
    return `Today ${date.toLocaleTimeString('en-GB', {
      hour: '2-digit',
      minute: '2-digit',
    })}`;
  }
  return date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
}

function FilterChip({
  label,
  active,
  dot,
  onClick,
}: {
  label: string;
  active: boolean;
  dot?: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        'flex shrink-0 cursor-pointer items-center gap-1.5 rounded-full px-3 py-1.5 text-[12px] font-semibold whitespace-nowrap transition-colors',
        active
          ? 'bg-[var(--fg)] text-[var(--fg-inverse)]'
          : 'bg-[var(--grey)] text-[var(--grey-deep)] hover:bg-[#E9E5DD]'
      )}
    >
      {dot && (
        <span
          className="h-[7px] w-[7px] shrink-0 rounded-full"
          style={{ background: active ? 'currentColor' : dot }}
        />
      )}
      {label}
    </button>
  );
}

/**
 * The reply language the visitor chose, read straight off the conversation.
 *
 * Rendered for every conversation rather than only non-default ones: an agent
 * scanning the inbox should not have to know what the org default is to work
 * out which language a ticket is in.
 */
function LanguageBadge({ language }: { language: string }) {
  if (!language) return null;
  return (
    <span className="inline-flex w-fit items-center rounded-md bg-[var(--bg-sunken)] px-1.5 py-0.5 text-[10.5px] font-semibold tracking-wide text-[var(--fg-subtle)] uppercase">
      {language}
      <span className="sr-only"> — {languageAdminLabel(language)}</span>
    </span>
  );
}

export function OrgConversationsView() {
  const { user } = useAuth();
  const isAdmin = ADMIN_ROLES.includes(user?.role ?? '');

  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');
  const [scope, setScope] = useState<ConversationScope>('mine_or_unassigned');
  const [search, setSearch] = useState('');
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

  const scopeOptions: ConversationScope[] = isAdmin
    ? ['mine', 'mine_or_unassigned', 'all']
    : ['mine', 'mine_or_unassigned'];

  const {
    conversations,
    total,
    isLoading,
    isLoadingMore,
    error,
    hasMore,
    loadMore,
    upsertConversation,
  } = useOrgConversations(25, statusParam, scope, user?.id);

  useOrgConversationEvents({
    enterpriseId: user?.enterprise_id,
    onConversationUpsert: (conversation: Conversation) => {
      upsertConversation(conversation);
      setSelectedConversation((prev) =>
        prev?.id === conversation.id ? conversation : prev
      );
    },
  });

  const visibleConversations = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return conversations;
    return conversations.filter(
      (conversation) =>
        (conversation.title ?? '').toLowerCase().includes(query) ||
        (conversation.creator_email ?? '').toLowerCase().includes(query)
    );
  }, [conversations, search]);

  const waitingCount = conversations.filter((c) => c.status === 'open').length;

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
  }, [selectedConversation, showToast, upsertConversation]);

  /**
   * Agents this admin can hand a ticket to. Loaded once, admin-only, because
   * the dropdown is the only consumer -- an employee cannot reassign.
   */
  const [assignableAgents, setAssignableAgents] = useState<
    { id: string; email: string }[]
  >([]);
  useEffect(() => {
    if (!isAdmin || !user?.enterprise_id) return;
    let cancelled = false;
    usersApi
      .listByOrg(user.enterprise_id)
      .then((people) => {
        if (cancelled) return;
        setAssignableAgents(
          people
            .filter((person) =>
              ['employee', 'admin', 'owner'].includes(person.role)
            )
            .map((person) => ({ id: person.id, email: person.email ?? '' }))
        );
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [isAdmin, user?.enterprise_id]);

  /**
   * Give the ticket to a named agent.
   *
   * `assign-to` only works on an unassigned open ticket; `reassign` moves one
   * that is already held. Picking between them here keeps the dropdown a
   * single control rather than making the admin know which case they are in.
   */
  const handleAssignTo = useCallback(
    async (employeeId: string) => {
      if (!selectedConversation || !employeeId) return;
      setIsActioning(true);
      try {
        const updated = selectedConversation.assigned_employee_id
          ? await conversationsApi.reassign(selectedConversation.id, employeeId)
          : await conversationsApi.assignTo(selectedConversation.id, employeeId);
        upsertConversation(updated);
        setSelectedConversation(updated);
      } catch {
        showToast('Could not reassign this conversation.');
      } finally {
        setIsActioning(false);
      }
    },
    [selectedConversation, showToast, upsertConversation]
  );

  const handleUnassign = useCallback(async () => {
    if (!selectedConversation) return;
    setIsActioning(true);
    try {
      const updated = await conversationsApi.unassign(selectedConversation.id);
      upsertConversation(updated);
      setSelectedConversation(updated);
    } catch {
      showToast('You can only hand back conversations assigned to you.');
    } finally {
      setIsActioning(false);
    }
  }, [selectedConversation, showToast, upsertConversation]);

  const handleClose = useCallback(async () => {
    if (!selectedConversation) return;
    setIsActioning(true);
    try {
      const updated = await conversationsApi.close(selectedConversation.id);
      upsertConversation(updated);
      setSelectedConversation(updated);
    } catch {
      showToast('You can only resolve conversations assigned to you.');
    } finally {
      setIsActioning(false);
    }
  }, [selectedConversation, showToast, upsertConversation]);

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

  const isMine = selectedConversation?.assigned_employee_id === user?.id;
  // Admins can reply to any conversation in their enterprise without claiming
  // it (D15) -- the server allows it, and the composer has to agree or the
  // permission is unreachable from the product.
  const canReply =
    (isMine || isAdmin) && selectedConversation?.status !== 'closed';

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {toast && (
        <Toast
          message={toast.message}
          type={toast.type}
          onDismiss={dismissToast}
        />
      )}

      <div className="flex shrink-0 flex-wrap items-end justify-between gap-5 border-b border-[var(--border)] px-6 pt-6 pb-4.5 md:px-7">
        <div>
          <h1 className="text-[21px] font-semibold tracking-[-0.015em]">
            Inbox
          </h1>
          <p className="mt-1.5 text-[13px] text-[var(--fg-subtle)]">
            {total} conversation{total !== 1 ? 's' : ''} ·{' '}
            {waitingCount} waiting for a human
          </p>
        </div>
        <Input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search conversations"
          className="w-[230px]"
          leftIcon={
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              className="h-[15px] w-[15px]"
            >
              <circle cx="11" cy="11" r="7" />
              <line x1="21" y1="21" x2="16.65" y2="16.65" />
            </svg>
          }
        />
      </div>

      <div className="flex min-h-0 flex-1 overflow-hidden">
        {/* List column */}
        <div
          className={cn(
            'flex min-w-0 flex-col border-r border-[var(--border)] bg-[var(--bg-raised)] md:w-[392px] md:shrink-0',
            selectedConversation ? 'hidden md:flex' : 'flex flex-1'
          )}
        >
          <div className="shrink-0 space-y-2 border-b border-[var(--border-soft)] px-3.5 py-3">
            <div className="flex gap-1.5 overflow-x-auto pb-0.5">
              {filterOptions.map((filter) => (
                <FilterChip
                  key={filter}
                  label={
                    filter === 'all'
                      ? 'All'
                      : CONVERSATION_STATUS[filter].label
                  }
                  dot={
                    filter === 'all'
                      ? '#B0A99F'
                      : CONVERSATION_STATUS[filter].dot
                  }
                  active={activeStatusFilter === filter}
                  onClick={() => setStatusFilter(filter)}
                />
              ))}
            </div>
            <div className="flex gap-1.5 overflow-x-auto pb-0.5">
              {scopeOptions.map((option) => (
                <FilterChip
                  key={option}
                  label={SCOPE_LABELS[option]}
                  active={scope === option}
                  onClick={() => setScope(option)}
                />
              ))}
            </div>
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto">
            {isLoading ? (
              <div className="flex h-32 items-center justify-center">
                <Spinner className="text-[var(--fg-faint)]" />
              </div>
            ) : error ? (
              <p className="p-5 text-[13px] text-[var(--clay-deep)]">
                Could not load conversations: {error.message}
              </p>
            ) : visibleConversations.length === 0 ? (
              <p className="p-6 text-center text-[13px] text-[var(--fg-subtle)]">
                {search.trim()
                  ? 'No conversations match your search.'
                  : 'Nothing here with these filters.'}
              </p>
            ) : (
              visibleConversations.map((conv) => {
                const isActive = selectedConversation?.id === conv.id;
                const waitTime =
                  conv.status === 'open'
                    ? formatWaitTime(conv.last_user_message_at)
                    : null;
                return (
                  <button
                    key={conv.id}
                    type="button"
                    onClick={() => {
                      if (conv.id !== selectedConversation?.id) {
                        setLiveMessages([]);
                      }
                      setSelectedConversation(conv);
                    }}
                    style={{
                      borderLeftColor: isActive
                        ? CONVERSATION_STATUS[conv.status].accent
                        : 'transparent',
                    }}
                    className={cn(
                      'flex w-full cursor-pointer flex-col gap-1.5 border-b border-l-[3px] border-b-[var(--border-soft)] px-4 py-3.5 text-left transition-colors',
                      isActive
                        ? 'bg-[#FBF9F6]'
                        : 'hover:bg-[var(--bg-sunken)]'
                    )}
                  >
                    <div className="flex items-center gap-2">
                      <p className="min-w-0 flex-1 truncate text-[13.5px] font-semibold">
                        {conv.title ?? 'Untitled conversation'}
                      </p>
                      <StatusPill status={conv.status} size="sm" />
                    </div>
                    {/* The visitor's chosen reply language. The agent writes
                        their own replies -- nothing auto-translates staff
                        messages -- so they need to see it before typing. */}
                    <LanguageBadge language={conv.language} />
                    <p className="truncate font-mono text-[11px] text-[var(--fg-faint)]">
                      {conv.creator_email ?? 'anonymous visitor'}
                    </p>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11.5px] text-[var(--fg-faint)]">
                        {formatWhen(conv.updated_at)}
                      </span>
                      <span
                        className={cn(
                          'truncate text-[11.5px] font-semibold',
                          waitTime
                            ? 'text-[var(--amber-deep)]'
                            : 'text-[var(--fg-subtle)]'
                        )}
                      >
                        {waitTime ??
                          (conv.assigned_employee_email
                            ? conv.assigned_employee_id === user?.id
                              ? 'You'
                              : conv.assigned_employee_email
                            : '')}
                      </span>
                    </div>
                  </button>
                );
              })
            )}

            {hasMore && !search.trim() && (
              <div className="p-3.5">
                <Button
                  variant="secondary"
                  onClick={() => void loadMore()}
                  isLoading={isLoadingMore}
                  className="w-full"
                >
                  Load more
                </Button>
              </div>
            )}
          </div>
        </div>

        {/* Thread pane */}
        <div
          className={cn(
            'min-w-0 flex-1 flex-col overflow-hidden bg-[var(--bg)]',
            selectedConversation ? 'flex' : 'hidden md:flex'
          )}
        >
          {!selectedConversation ? (
            <div className="grid flex-1 place-items-center px-6 text-center">
              <p className="text-[13px] text-[var(--fg-subtle)]">
                Pick a conversation to read it.
              </p>
            </div>
          ) : (
            <>
              <div className="flex shrink-0 flex-wrap items-center gap-x-3.5 gap-y-2.5 border-b border-[var(--border)] bg-[var(--bg-raised)] px-5 py-4">
                <IconButton
                  label="Back to the list"
                  variant="outline"
                  className="md:hidden"
                  onClick={() => setSelectedConversation(null)}
                  icon={
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      className="h-[15px] w-[15px]"
                    >
                      <polyline points="15 18 9 12 15 6" />
                    </svg>
                  }
                />
                <div className="min-w-[200px] flex-1">
                  <div className="flex items-center gap-2.5">
                    <h2 className="min-w-0 truncate text-[15.5px] font-semibold">
                      {selectedConversation.title ?? 'Untitled conversation'}
                    </h2>
                    <StatusPill status={selectedConversation.status} />
                    <LanguageBadge language={selectedConversation.language} />
                  </div>
                  <p className="mt-1 truncate font-mono text-[11px] text-[var(--fg-faint)]">
                    {selectedConversation.creator_email ?? 'anonymous visitor'}
                    {selectedConversation.assigned_employee_email &&
                      ` · ${
                        isMine
                          ? 'you'
                          : selectedConversation.assigned_employee_email
                      }`}
                  </p>
                </div>
                <div className="ml-auto flex shrink-0 items-center gap-2">
                  {isAdmin &&
                    selectedConversation.status !== 'closed' &&
                    assignableAgents.length > 0 && (
                      <select
                        aria-label="Assign to"
                        value={selectedConversation.assigned_employee_id ?? ''}
                        disabled={isActioning}
                        onChange={(event) =>
                          void handleAssignTo(event.target.value)
                        }
                        className="rounded-lg border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5 text-[12.5px]"
                      >
                        <option value="" disabled>
                          Assign to…
                        </option>
                        {assignableAgents.map((agent) => (
                          <option key={agent.id} value={agent.id}>
                            {agent.id === user?.id ? 'Me' : agent.email}
                          </option>
                        ))}
                      </select>
                    )}
                  {selectedConversation.status === 'open' &&
                    !selectedConversation.assigned_employee_id && (
                      <Button
                        size="sm"
                        onClick={() => void handleAssign()}
                        disabled={isActioning}
                      >
                        Take this one
                      </Button>
                    )}
                  {canReply && (
                    <>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => void handleUnassign()}
                        disabled={isActioning}
                      >
                        Hand back to bot
                      </Button>
                      <Button
                        size="sm"
                        onClick={() => void handleClose()}
                        disabled={isActioning}
                      >
                        Mark resolved
                      </Button>
                    </>
                  )}
                </div>
              </div>

              {messagesLoading ? (
                <div className="grid flex-1 place-items-center">
                  <Spinner size="lg" className="text-[var(--fg-faint)]" />
                </div>
              ) : (
                <div className="min-h-0 flex-1 overflow-y-auto py-5.5">
                  <div className="mx-auto max-w-[760px] px-6">
                    {liveMessages.length === 0 ? (
                      <p className="py-10 text-center text-[13px] text-[var(--fg-subtle)]">
                        No messages in this conversation yet.
                      </p>
                    ) : (
                      liveMessages.map((message) => (
                        <MessageBubble
                          key={message.id}
                          message={message}
                          isStreaming={false}
                          surface="agent"
                        />
                      ))
                    )}
                    <div ref={messagesEndRef} />
                  </div>
                </div>
              )}

              <div className="shrink-0 border-t border-[var(--border)] bg-[var(--bg-raised)] px-5 pt-3.5 pb-4.5">
                <div className="mx-auto max-w-[760px]">
                  {canReply ? (
                    <>
                      <div className="flex items-end gap-2.5 rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-raised)] py-2 pr-2 pl-3.5 transition-[border-color,box-shadow] focus-within:border-[var(--indigo)] focus-within:ring-[3px] focus-within:ring-[var(--indigo-tint)]">
                        <textarea
                          value={employeeInput}
                          onChange={(e) => setEmployeeInput(e.target.value)}
                          onKeyDown={handleKeyDown}
                          placeholder="Write a reply to the customer…"
                          rows={1}
                          className="max-h-[120px] min-h-[38px] flex-1 resize-none border-0 bg-transparent py-2 text-[13.5px] leading-[1.55] outline-none placeholder:text-[var(--fg-faint)]"
                        />
                        <IconButton
                          label="Send message"
                          variant="accent"
                          size="lg"
                          onClick={() => void handleSendMessage()}
                          disabled={isSending || !employeeInput.trim()}
                          icon={
                            <svg
                              viewBox="0 0 24 24"
                              fill="none"
                              stroke="currentColor"
                              strokeWidth="1.9"
                              className="h-[17px] w-[17px]"
                            >
                              <path d="M22 2 11 13" />
                              <path d="M22 2l-7 20-4-9-9-4 20-7z" />
                            </svg>
                          }
                        />
                      </div>
                      <p className="mt-2 px-0.5 text-[11.5px] text-[var(--fg-faint)]">
                        The customer sees your name and replies here in real
                        time.
                      </p>
                    </>
                  ) : (
                    <p className="text-[12.5px] text-[var(--fg-subtle)]">
                      {selectedConversation.status === 'closed'
                        ? 'This conversation is resolved.'
                        : selectedConversation.assigned_employee_email
                          ? `${selectedConversation.assigned_employee_email} is handling this one.`
                          : 'Take this conversation to reply to the customer.'}
                    </p>
                  )}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

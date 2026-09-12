'use client';

import { useCallback, useEffect, useState } from 'react';
import { notificationsApi, type Notification } from '@/api';
import { useOrgConversationEvents } from '@/hooks/useOrgConversationEvents';
import { IconButton } from '@/components/ui';

/**
 * The consumer the notifications API never had.
 *
 * `api/app/api/notifications/` was complete — `new_ticket` fans out to all
 * staff on escalation, `assigned` goes to the assignee, `new_message` goes to
 * the assignee on a customer reply — persisted and broadcast on the enterprise
 * WebSocket, with nothing in `web/src` listening. The dashboard polled
 * `status=open` every 60 seconds instead, which was both slower and blind to
 * everything except new tickets.
 *
 * The socket connection here is the same one the inbox uses; the hook
 * multiplexes, so this adds an event handler rather than a second socket.
 */

const TYPE_LABEL: Record<Notification['type'], string> = {
  new_ticket: 'New ticket',
  new_message: 'New message',
  assigned: 'Assigned to you',
};

interface NotificationBellProps {
  enterpriseId: string | null | undefined;
  onUnreadCountChange?: (count: number) => void;
  onOpenConversation?: (conversationId: string) => void;
}

export function NotificationBell({
  enterpriseId,
  onUnreadCountChange,
  onOpenConversation,
}: NotificationBellProps) {
  const [items, setItems] = useState<Notification[]>([]);
  const [unread, setUnread] = useState(0);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    onUnreadCountChange?.(unread);
  }, [unread, onUnreadCountChange]);

  // One read at mount for the backlog. Everything after this arrives on the
  // socket, so there is no interval.
  useEffect(() => {
    if (!enterpriseId) return;
    let cancelled = false;
    notificationsApi
      .list()
      .then((response) => {
        if (cancelled) return;
        setItems(response.items);
        setUnread(response.unread_count);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [enterpriseId]);

  const handleNotification = useCallback((notification: Notification) => {
    setItems((current) => {
      if (current.some((item) => item.id === notification.id)) return current;
      return [notification, ...current].slice(0, 50);
    });
    if (!notification.is_read) setUnread((count) => count + 1);
  }, []);

  useOrgConversationEvents({
    enterpriseId,
    // This component only cares about notifications; the inbox owns
    // conversation upserts on its own mount of the same hook.
    onConversationUpsert: () => {},
    onNotification: handleNotification,
  });

  const handleToggle = async () => {
    const next = !open;
    setOpen(next);
    if (next && unread > 0) {
      setUnread(0);
      setItems((current) =>
        current.map((item) => ({ ...item, is_read: true }))
      );
      // Optimistic: the badge clearing is what the reader cares about, and a
      // failed write only means it comes back on the next load.
      await notificationsApi.markAllRead().catch(() => {});
    }
  };

  const handleClear = async () => {
    setItems([]);
    setUnread(0);
    await notificationsApi.clearAll().catch(() => {});
  };

  return (
    <div className="relative">
      <IconButton
        label={
          unread > 0 ? `Notifications (${unread} unread)` : 'Notifications'
        }
        size="sm"
        onClick={() => void handleToggle()}
        icon={
          <span className="relative block">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              className="h-4 w-4"
            >
              <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
              <path d="M13.7 21a2 2 0 0 1-3.4 0" />
            </svg>
            {unread > 0 && (
              <span className="absolute -top-1 -right-1 h-2 w-2 rounded-full bg-[var(--clay-deep)]" />
            )}
          </span>
        }
      />

      {open && (
        <div className="absolute right-0 bottom-9 z-30 flex max-h-[320px] w-[300px] flex-col rounded-xl border border-[var(--border)] bg-[var(--bg-raised)] shadow-lg">
          <div className="flex items-center justify-between border-b border-[var(--border-soft)] px-3 py-2">
            <span className="text-[12px] font-semibold tracking-wide text-[var(--fg-subtle)] uppercase">
              Notifications
            </span>
            {items.length > 0 && (
              <button
                type="button"
                onClick={() => void handleClear()}
                className="cursor-pointer text-[11.5px] text-[var(--fg-subtle)] underline underline-offset-2"
              >
                Clear
              </button>
            )}
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto">
            {items.length === 0 ? (
              <p className="px-3 py-4 text-[12.5px] text-[var(--fg-subtle)]">
                Nothing waiting.
              </p>
            ) : (
              items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    setOpen(false);
                    onOpenConversation?.(item.conversation_id);
                  }}
                  className="block w-full cursor-pointer border-b border-[var(--border-soft)] px-3 py-2.5 text-left last:border-b-0 hover:bg-[var(--bg-sunken)]"
                >
                  <span className="block text-[11.5px] font-semibold text-[var(--fg-subtle)]">
                    {TYPE_LABEL[item.type]}
                  </span>
                  <span className="mt-0.5 block truncate text-[12.5px]">
                    {item.preview_text}
                  </span>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}

'use client';

import { useChatContext } from '@/context';
import { useAuth } from '@/context';
import { Avatar, Eyebrow } from '@/components/ui';
import { NewChatButton } from './NewChatButton';
import { ConversationList } from './ConversationList';

interface SidebarProps {
  onNewChat: () => void;
}

export function Sidebar({ onNewChat }: SidebarProps) {
  const {
    conversations,
    conversationsLoading,
    activeConversationId,
    activeConversation,
    setActiveConversationId,
    deleteConversation,
    orgCache,
  } = useChatContext();

  const activeOrgName = activeConversation
    ? orgCache.get(activeConversation.enterprise_id)?.title
    : null;

  const { user, logout } = useAuth();

  return (
    <aside className="hidden h-full w-[286px] shrink-0 flex-col overflow-hidden rounded-[18px] border border-[var(--border)] bg-[var(--bg-raised)] shadow-[var(--shadow-card)] md:flex">
      <div className="px-4.5 pt-4.5 pb-3.5">
        <p className="truncate text-[15px] font-semibold tracking-[-0.01em]">
          {activeOrgName ?? 'EuroBot'}
        </p>
        <Eyebrow className="mt-0.5">Support chat</Eyebrow>
      </div>

      <div className="px-3.5 pb-3">
        <NewChatButton onClick={onNewChat} />
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto border-t border-[var(--border-soft)] px-2.5 pt-1.5 pb-3.5">
        <ConversationList
          conversations={conversations}
          activeConversationId={activeConversationId}
          isLoading={conversationsLoading}
          orgCache={orgCache}
          onSelect={setActiveConversationId}
          onDelete={deleteConversation}
        />
      </div>

      <div className="flex items-center gap-2.5 border-t border-[var(--border-soft)] px-3.5 py-3">
        <Avatar
          tone="muted"
          size="xs"
          initials={(user?.email ?? '?').charAt(0)}
        />
        <span className="min-w-0 flex-1 truncate text-[12.5px] text-[var(--fg-muted)]">
          {user?.email ?? ''}
        </span>
        <button
          type="button"
          onClick={logout}
          aria-label="Sign out"
          title="Sign out"
          className="grid h-7 w-7 shrink-0 cursor-pointer place-items-center rounded-lg text-[var(--fg-subtle)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--fg)]"
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            className="h-4 w-4"
          >
            <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
            <polyline points="16 17 21 12 16 7" />
            <line x1="21" y1="12" x2="9" y2="12" />
          </svg>
        </button>
      </div>
    </aside>
  );
}

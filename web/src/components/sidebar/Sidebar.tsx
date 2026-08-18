'use client';

import { useEffect, useState } from 'react';
import { useChatContext } from '@/context';
import { useAuth } from '@/context';
import { conversationsApi, orgSettingsApi } from '@/api';
import { Avatar, Eyebrow } from '@/components/ui';
import { UserSettingsPopover } from '@/components/settings/UserSettingsPopover';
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
    refreshActiveConversation,
    requestHuman,
    orgCache,
  } = useChatContext();
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [enabledLanguages, setEnabledLanguages] = useState<string[]>([]);
  // D2: hidden in AI-only mode, where there is nobody to escalate to. The
  // data-rights entries below it are never hidden.
  const [humanHandoffEnabled, setHumanHandoffEnabled] = useState(true);

  // Logged-in customers had no rights UI at all before this — the slash
  // commands were the only route, and nothing advertised them.
  const enterpriseId = activeConversation?.enterprise_id;
  useEffect(() => {
    if (!enterpriseId) return;
    let cancelled = false;
    orgSettingsApi
      .listPublic()
      .then((orgs) => {
        const match = orgs.find((org) => org.enterprise_id === enterpriseId);
        if (!cancelled && match) {
          setEnabledLanguages(match.enabled_languages ?? []);
          setHumanHandoffEnabled(match.escalation_mode !== 'ai_only');
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [enterpriseId]);

  const activeOrgName = activeConversation
    ? orgCache.get(activeConversation.enterprise_id)?.title
    : null;

  const { user, logout } = useAuth();

  return (
    <aside className="relative hidden h-full w-[286px] shrink-0 flex-col overflow-hidden rounded-[18px] border border-[var(--border)] bg-[var(--bg-raised)] shadow-[var(--shadow-card)] md:flex">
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
          onClick={() => setSettingsOpen((current) => !current)}
          aria-label="Settings"
          title="Settings"
          aria-expanded={settingsOpen}
          className="grid h-7 w-7 shrink-0 cursor-pointer place-items-center rounded-lg text-[var(--fg-subtle)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--fg)]"
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            className="h-4 w-4"
          >
            <circle cx="12" cy="12" r="3" />
            <path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M19.1 4.9 17 7M7 17l-2.1 2.1" />
          </svg>
        </button>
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

      {settingsOpen && (
        <div className="absolute right-3 bottom-14 z-30">
          <UserSettingsPopover
            surface="app"
            onClose={() => setSettingsOpen(false)}
            language={
              activeConversation
                ? {
                    enabled: enabledLanguages,
                    current: activeConversation.language,
                    onChange: async (code) => {
                      await conversationsApi.setLanguage(
                        activeConversation.id,
                        code
                      );
                      await refreshActiveConversation();
                    },
                  }
                : undefined
            }
            onTalkToHuman={
              humanHandoffEnabled &&
              activeConversation &&
              activeConversation.status === 'bot'
                ? () => void requestHuman(activeConversation.id)
                : undefined
            }
            onErased={() => logout()}
          />
        </div>
      )}
    </aside>
  );
}

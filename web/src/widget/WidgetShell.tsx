import { useState, useEffect, useCallback, useRef } from 'react';
import { useAuth } from '@/context';
import { useChatContext } from '@/context';
import { ChatWindow } from '@/components/chat/ChatWindow';
import { orgSettingsApi } from '@/api';

const convKey = (eid: string) => `widget_conv_${eid}`;

interface WidgetShellProps {
  enterpriseId: string;
}

export function WidgetShell({ enterpriseId }: WidgetShellProps) {
  const [open, setOpen] = useState(false);
  const [initialized, setInitialized] = useState(false);
  const [orgName, setOrgName] = useState('Support');
  const hasInitialized = useRef(false);

  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const { createConversation, setActiveConversationId } = useChatContext();

  useEffect(() => {
    let cancelled = false;
    orgSettingsApi
      .listPublic()
      .then((orgs) => {
        const match = orgs.find((org) => org.enterprise_id === enterpriseId);
        if (!cancelled && match) setOrgName(match.title);
      })
      .catch(() => {
        // Falls back to the generic "Support" label.
      });
    return () => {
      cancelled = true;
    };
  }, [enterpriseId]);

  useEffect(() => {
    if (!isAuthenticated || authLoading || hasInitialized.current) return;
    hasInitialized.current = true;

    async function initConversation() {
      const savedId = localStorage.getItem(convKey(enterpriseId));
      if (savedId) {
        setActiveConversationId(savedId);
        setInitialized(true);
        return;
      }
      try {
        const conv = await createConversation(enterpriseId);
        if (conv) {
          localStorage.setItem(convKey(enterpriseId), conv.id);
        }
      } finally {
        setInitialized(true);
      }
    }

    void initConversation();
  }, [
    isAuthenticated,
    authLoading,
    enterpriseId,
    createConversation,
    setActiveConversationId,
  ]);

  const handleNewChat = useCallback(async () => {
    localStorage.removeItem(convKey(enterpriseId));
    try {
      const conv = await createConversation(enterpriseId);
      if (conv) {
        localStorage.setItem(convKey(enterpriseId), conv.id);
      }
    } catch {
      // ignore
    }
  }, [enterpriseId, createConversation]);

  return (
    <div
      className="font-sans"
      style={{
        position: 'fixed',
        right: '24px',
        bottom: '24px',
        zIndex: 2147483647,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'flex-end',
        gap: '12px',
        color: 'var(--fg)',
      }}
    >
      {open && (
        <div
          className="widget-panel"
          style={{
            width: '380px',
            height: '560px',
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden',
            background: 'var(--bg-raised)',
            border: '1px solid var(--border)',
            borderRadius: '20px',
            boxShadow: 'var(--shadow-overlay)',
          }}
        >
          <div className="flex shrink-0 items-center gap-2.5 border-b border-[var(--border-soft)] px-4 py-3.5">
            <div className="grid h-[30px] w-[30px] shrink-0 place-items-center rounded-[10px] bg-[var(--fg)] text-[12px] font-bold text-[var(--fg-inverse)]">
              {orgName.charAt(0).toUpperCase()}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[13.5px] font-semibold">{orgName}</p>
              <div className="mt-0.5 flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-[var(--sage-dot)]" />
                <span className="text-[11px] text-[var(--fg-subtle)]">
                  Usually replies in a minute
                </span>
              </div>
            </div>
            <button
              type="button"
              onClick={() => void handleNewChat()}
              title="Start a new question"
              className="shrink-0 cursor-pointer rounded-lg px-2 py-1 text-[11.5px] font-semibold text-[var(--fg-subtle)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--fg)]"
            >
              New
            </button>
            <button
              type="button"
              onClick={() => setOpen(false)}
              title="Close"
              aria-label="Close"
              className="grid h-7 w-7 shrink-0 cursor-pointer place-items-center rounded-lg text-[var(--fg-subtle)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--fg)]"
            >
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.9"
                className="h-[15px] w-[15px]"
              >
                <path d="M6 6l12 12M18 6 6 18" />
              </svg>
            </button>
          </div>

          <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
            {authLoading || !initialized ? (
              <div className="grid flex-1 place-items-center">
                <div className="flex gap-1">
                  <span className="animate-eb-dot dot-1 h-[5px] w-[5px] rounded-full bg-[var(--fg-subtle)]" />
                  <span className="animate-eb-dot dot-2 h-[5px] w-[5px] rounded-full bg-[var(--fg-subtle)]" />
                  <span className="animate-eb-dot dot-3 h-[5px] w-[5px] rounded-full bg-[var(--fg-subtle)]" />
                </div>
              </div>
            ) : (
              <ChatWindow onNewChat={handleNewChat} compact />
            )}
          </div>

          <p className="shrink-0 pb-3 text-center font-mono text-[9.5px] tracking-[0.09em] text-[#B0A99F] uppercase">
            Powered by EuroBot
          </p>
        </div>
      )}

      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-label={open ? 'Close chat' : 'Open chat'}
        style={{
          width: '56px',
          height: '56px',
          flexShrink: 0,
          display: 'grid',
          placeItems: 'center',
          border: 'none',
          borderRadius: '999px',
          background: 'var(--indigo)',
          color: '#FFFFFF',
          cursor: 'pointer',
          boxShadow: '0 12px 28px -10px rgba(91,106,207,.55)',
          transition: 'transform .15s ease, background .15s ease',
        }}
        onMouseEnter={(e) => {
          const el = e.currentTarget as HTMLButtonElement;
          el.style.transform = 'scale(1.06)';
          el.style.background = 'var(--indigo-deep)';
        }}
        onMouseLeave={(e) => {
          const el = e.currentTarget as HTMLButtonElement;
          el.style.transform = 'scale(1)';
          el.style.background = 'var(--indigo)';
        }}
      >
        {open ? (
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.2"
            style={{ width: 22, height: 22 }}
          >
            <path d="M18 6L6 18M6 6l12 12" />
          </svg>
        ) : (
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.9"
            style={{ width: 24, height: 24 }}
          >
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
          </svg>
        )}
      </button>
    </div>
  );
}

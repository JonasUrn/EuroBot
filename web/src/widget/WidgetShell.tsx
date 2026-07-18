import { useState, useEffect, useCallback, useRef } from 'react';
import { useAuth } from '@/context';
import { useChatContext } from '@/context';
import { ChatWindow } from '@/components/chat/ChatWindow';

const convKey = (eid: string) => `widget_conv_${eid}`;

interface WidgetShellProps {
  enterpriseId: string;
}

export function WidgetShell({ enterpriseId }: WidgetShellProps) {
  const [open, setOpen] = useState(false);
  const [initialized, setInitialized] = useState(false);
  const hasInitialized = useRef(false);

  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const { createConversation, setActiveConversationId } = useChatContext();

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
      style={{
        position: 'fixed',
        bottom: '24px',
        right: '24px',
        zIndex: 2147483647,
        fontFamily: 'system-ui, -apple-system, sans-serif',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'flex-end',
        gap: '12px',
      }}
    >
      {open && (
        <div
          className="widget-panel"
          style={{
            width: '380px',
            height: '600px',
            background: '#ffffff',
            borderRadius: '16px',
            boxShadow:
              '0 8px 32px rgba(0,0,0,0.16), 0 2px 8px rgba(0,0,0,0.08)',
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden',
            border: '1px solid #dbe3f4',
          }}
        >
          {/* Header */}
          <div
            style={{
              background: '#5864f2',
              padding: '12px 16px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexShrink: 0,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <div
                style={{
                  width: '8px',
                  height: '8px',
                  borderRadius: '50%',
                  background: '#4ade80',
                }}
              />
              <span
                style={{ color: '#ffffff', fontWeight: 600, fontSize: '14px' }}
              >
                Support
              </span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <button
                type="button"
                onClick={handleNewChat}
                title="New chat"
                style={{
                  background: 'rgba(255,255,255,0.15)',
                  border: 'none',
                  borderRadius: '6px',
                  color: '#ffffff',
                  cursor: 'pointer',
                  fontSize: '11px',
                  fontWeight: 600,
                  padding: '4px 10px',
                  letterSpacing: '0.3px',
                }}
              >
                New Chat
              </button>
              <button
                type="button"
                onClick={() => setOpen(false)}
                title="Close"
                style={{
                  background: 'transparent',
                  border: 'none',
                  color: 'rgba(255,255,255,0.8)',
                  cursor: 'pointer',
                  fontSize: '20px',
                  lineHeight: 1,
                  padding: '2px 4px',
                  display: 'flex',
                  alignItems: 'center',
                }}
              >
                ×
              </button>
            </div>
          </div>

          {/* Chat body */}
          <div style={{ flex: 1, overflow: 'hidden', background: '#f4f5ff' }}>
            {authLoading || !initialized ? (
              <div
                style={{
                  height: '100%',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <div className="flex gap-1">
                  <span className="animate-bounce-dot dot-1 h-2 w-2 rounded-full bg-primary" />
                  <span className="animate-bounce-dot dot-2 h-2 w-2 rounded-full bg-primary" />
                  <span className="animate-bounce-dot dot-3 h-2 w-2 rounded-full bg-primary" />
                </div>
              </div>
            ) : (
              <ChatWindow onNewChat={handleNewChat} />
            )}
          </div>
        </div>
      )}

      {/* Toggle button */}
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        style={{
          width: '56px',
          height: '56px',
          borderRadius: '50%',
          background: '#5864f2',
          border: 'none',
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          boxShadow: '0 4px 16px rgba(88, 100, 242, 0.45)',
          transition: 'transform 0.15s ease, box-shadow 0.15s ease',
          flexShrink: 0,
        }}
        onMouseEnter={(e) => {
          (e.currentTarget as HTMLButtonElement).style.transform =
            'scale(1.08)';
          (e.currentTarget as HTMLButtonElement).style.boxShadow =
            '0 6px 20px rgba(88, 100, 242, 0.55)';
        }}
        onMouseLeave={(e) => {
          (e.currentTarget as HTMLButtonElement).style.transform = 'scale(1)';
          (e.currentTarget as HTMLButtonElement).style.boxShadow =
            '0 4px 16px rgba(88, 100, 242, 0.45)';
        }}
      >
        {open ? (
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="22"
            height="22"
            viewBox="0 0 24 24"
            fill="none"
            stroke="#ffffff"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M18 6L6 18M6 6l12 12" />
          </svg>
        ) : (
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="24"
            height="24"
            viewBox="0 0 24 24"
            fill="none"
            stroke="#ffffff"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
          </svg>
        )}
      </button>
    </div>
  );
}

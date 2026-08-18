import { useCallback, useEffect, useMemo, useState } from 'react';
import { useAuth, useChatContext } from '@/context';
import { ChatWindow } from '@/components/chat/ChatWindow';
import { dataRightsApi, orgSettingsApi } from '@/api';
import { getApiBaseUrl } from '@/api/client';
import { useWidgetHistory } from './WidgetAuthContext';
import {
  WIDGET_TOKEN_KEY,
  removeStored,
  resumeKey,
} from './widgetTokenStorage';
import { intlLocaleFor, normalizeLanguage } from '@/lib';
import type { Conversation } from '@/types';

/**
 * BCP-47 codes, matching the backend registry
 * (`api/app/api/infrastructure/languages.py`). These used to be the long
 * English words, which were simultaneously the stored value, the catalog key
 * and the input to a hand-written `Intl` ternary.
 *
 * The widget's own chrome is only translated into these two; a visitor whose
 * bot replies are in a third registered language reads English labels. That is
 * a recorded product decision (D9), not an oversight.
 */
type WidgetLanguage = 'en' | 'lt';
type WidgetView = 'messages' | 'chat';

const copy = {
  en: {
    assistant: 'AI Assistant',
    disclosure: "You're chatting with an AI assistant",
    human: 'Talk to a human',
    messages: 'Messages',
    emptyTitle: 'No messages yet',
    emptyBody: 'Start a conversation whenever you need a hand.',
    newMessage: 'Send us a message',
    newConversation: 'New conversation',
    remember: 'Remember chats on this browser for 30 days',
    rememberHint: 'Avoid this on a shared device. You can turn it off anytime.',
    forget: 'Forget this browser',
    confirmTitle: 'Talk to a person?',
    confirmBody:
      'We’ll add this conversation to the support queue for a person to pick up.',
    cancel: 'Not now',
    confirm: 'Yes, connect me',
    close: 'Close chat',
    back: 'Back to messages',
    fallbackPreview: 'Open conversation',
    error: 'Something went wrong. Please try again.',
    remembered: 'Chat history is remembered on this browser.',
    // GDPR Art. 13. Shown at the point of collection, not behind a gate:
    // answering a question the user opened runs on legitimate interest, and
    // what is required there is transparency rather than a consent click.
    notice:
      'Messages you send are processed to answer your question and stored for a limited period.',
    noticeLink: 'Privacy policy',
    rights: 'Your data',
    exportData: 'Download my data',
    deleteData: 'Delete my data',
    exportDone: 'Your data has been downloaded.',
    deleteTitle: 'Delete all your data?',
    deleteBody:
      'This permanently removes your messages, conversations and stored details. It cannot be undone.',
    deleteConfirm: 'Yes, delete everything',
    deleteDone: 'Your data has been deleted.',
  },
  lt: {
    assistant: 'DI asistentas',
    disclosure: 'Jūs bendraujate su dirbtinio intelekto (DI) asistentu',
    human: 'Kalbėtis su žmogumi',
    messages: 'Žinutės',
    emptyTitle: 'Žinučių dar nėra',
    emptyBody: 'Pradėkite pokalbį, kai tik prireiks pagalbos.',
    newMessage: 'Parašykite mums',
    newConversation: 'Naujas pokalbis',
    remember: 'Prisiminti pokalbius šioje naršyklėje 30 dienų',
    rememberHint:
      'Nenaudokite bendrame įrenginyje. Šią parinktį bet kada galite išjungti.',
    forget: 'Pamiršti šią naršyklę',
    confirmTitle: 'Kalbėtis su žmogumi?',
    confirmBody:
      'Įtrauksime šį pokalbį į klientų aptarnavimo specialistų eilę.',
    cancel: 'Ne dabar',
    confirm: 'Taip, sujungti',
    close: 'Uždaryti pokalbį',
    back: 'Grįžti į žinutes',
    fallbackPreview: 'Atidaryti pokalbį',
    error: 'Kažkas nepavyko. Bandykite dar kartą.',
    remembered: 'Pokalbių istorija prisimenama šioje naršyklėje.',
    notice:
      'Jūsų siunčiamos žinutės tvarkomos siekiant atsakyti į jūsų klausimą ir saugomos ribotą laiką.',
    noticeLink: 'Privatumo politika',
    rights: 'Jūsų duomenys',
    exportData: 'Atsisiųsti mano duomenis',
    deleteData: 'Ištrinti mano duomenis',
    exportDone: 'Jūsų duomenys atsisiųsti.',
    deleteTitle: 'Ištrinti visus jūsų duomenis?',
    deleteBody:
      'Tai visam laikui pašalins jūsų žinutes, pokalbius ir saugomus duomenis. Šio veiksmo atšaukti negalima.',
    deleteConfirm: 'Taip, ištrinti viską',
    deleteDone: 'Jūsų duomenys ištrinti.',
  },
} as const;

/**
 * Where the Art. 13 notice links.
 *
 * Set per embed via `data-privacy-url`, because the enterprise embedding the
 * widget is the controller for its own customers and should point at its own
 * policy. The fallback is made absolute on purpose: the widget runs inside the
 * customer's page, so a relative "/privacy" would resolve against *their*
 * domain and 404.
 */
function privacyPolicyUrl(): string {
  if (typeof window === 'undefined') return '/privacy';
  const configured = (window as { __FLOWABOT_PRIVACY_URL__?: string })
    .__FLOWABOT_PRIVACY_URL__;
  if (configured) return configured;
  try {
    return new URL('/privacy', getApiBaseUrl()).toString();
  } catch {
    return '/privacy';
  }
}

function formatRelativeTime(date: string, language: WidgetLanguage): string {
  const elapsed = Math.max(0, Date.now() - new Date(date).getTime());
  const minutes = Math.floor(elapsed / 60000);
  const locale = intlLocaleFor(language);
  const formatter = new Intl.RelativeTimeFormat(locale, { numeric: 'auto' });
  if (minutes < 60) return formatter.format(-Math.max(1, minutes), 'minute');
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return formatter.format(-hours, 'hour');
  const days = Math.floor(hours / 24);
  if (days < 30) return formatter.format(-days, 'day');
  return new Intl.DateTimeFormat(locale, {
    day: 'numeric',
    month: 'short',
  }).format(new Date(date));
}

function BotGlyph({ small = false }: { small?: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      className={small ? 'h-4 w-4' : 'h-5 w-5'}
      aria-hidden="true"
    >
      <rect x="5" y="7" width="14" height="11" rx="4" />
      <path d="M12 3v4M9 12h.01M15 12h.01M9 15h6" />
      <path d="M4 11H2M22 11h-2" />
    </svg>
  );
}

interface WidgetShellProps {
  enterpriseId: string;
}

export function WidgetShell({ enterpriseId }: WidgetShellProps) {
  const [open, setOpen] = useState(false);
  const [view, setView] = useState<WidgetView>('messages');
  const [orgName, setOrgName] = useState('EuroBot');
  const [language, setLanguage] = useState<WidgetLanguage>('en');
  const [confirmHandoff, setConfirmHandoff] = useState(false);
  const [handoffBusy, setHandoffBusy] = useState(false);
  const [rememberBusy, setRememberBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmErasure, setConfirmErasure] = useState(false);
  const [rightsBusy, setRightsBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const {
    conversations,
    conversationsLoading,
    activeConversation,
    setActiveConversationId,
    createConversation,
    requestHuman,
  } = useChatContext();
  const { isRemembered, rememberChats, forgetChats } = useWidgetHistory();
  const t = copy[language];

  useEffect(() => {
    let cancelled = false;
    orgSettingsApi
      .listPublic()
      .then((orgs) => {
        const match = orgs.find((org) => org.enterprise_id === enterpriseId);
        if (!cancelled && match) {
          setOrgName(match.title);
          // Normalised because the server may still be holding a legacy
          // `"lithuanian"` document, and because the widget only has copy for
          // the two languages in `copy` above.
          const code = normalizeLanguage(match.default_language);
          setLanguage(code in copy ? (code as WidgetLanguage) : 'en');
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [enterpriseId]);

  const visibleConversations = useMemo(
    () => conversations.filter((item) => item.enterprise_id === enterpriseId),
    [conversations, enterpriseId]
  );

  const handleNewChat = useCallback(async () => {
    setError(null);
    try {
      const conversation = await createConversation(enterpriseId);
      if (conversation) setView('chat');
    } catch {
      setError(t.error);
    }
  }, [createConversation, enterpriseId, t.error]);

  const handleSelect = useCallback(
    (conversation: Conversation) => {
      setError(null);
      setActiveConversationId(conversation.id);
      setView('chat');
    },
    [setActiveConversationId]
  );

  const handleConfirmHandoff = useCallback(async () => {
    setHandoffBusy(true);
    setError(null);
    try {
      let conversation = view === 'chat' ? activeConversation : null;
      if (!conversation || conversation.status === 'closed') {
        conversation = await createConversation(enterpriseId);
      }
      if (!conversation) throw new Error('Conversation unavailable');
      setActiveConversationId(conversation.id);
      if (conversation.status === 'bot') {
        await requestHuman(conversation.id);
      }
      setView('chat');
      setConfirmHandoff(false);
    } catch {
      setError(t.error);
    } finally {
      setHandoffBusy(false);
    }
  }, [
    activeConversation,
    createConversation,
    enterpriseId,
    requestHuman,
    setActiveConversationId,
    t.error,
    view,
  ]);

  const handleRemember = useCallback(async () => {
    setRememberBusy(true);
    setError(null);
    try {
      await rememberChats();
    } catch {
      setError(t.error);
    } finally {
      setRememberBusy(false);
    }
  }, [rememberChats, t.error]);

  const handleForget = useCallback(async () => {
    setRememberBusy(true);
    setError(null);
    try {
      await forgetChats();
    } catch {
      setError(t.error);
    } finally {
      setRememberBusy(false);
    }
  }, [forgetChats, t.error]);

  const handleExport = useCallback(async () => {
    setRightsBusy(true);
    setError(null);
    setNotice(null);
    try {
      const data = await dataRightsApi.export();
      // AI Act Art. 50(2): the transcript has to say which turns a machine
      // produced. Every message already carries `ai_generated`, but a person
      // opening the file should not have to infer what that key means, so the
      // download leads with a plain-language note. Added client-side because
      // it describes the file, not the stored record.
      const marked = {
        ai_disclosure: {
          notice:
            'Messages with "ai_generated": true were produced by an AI ' +
            'assistant, not by a human.',
          marking_method: 'metadata',
          regulation: 'EU AI Act Art. 50(2)',
        },
        ...data,
      };
      // Handed straight to the browser as a file. The export is returned
      // inline rather than stored behind a link, so there is no second copy
      // of the person's data sitting anywhere waiting to be secured.
      const blob = new Blob([JSON.stringify(marked, null, 2)], {
        type: 'application/json',
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `my-data-${data.generated_at.slice(0, 10)}.json`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
      setNotice(t.exportDone);
    } catch {
      setError(t.error);
    } finally {
      setRightsBusy(false);
    }
  }, [t.error, t.exportDone]);

  const handleErasure = useCallback(async () => {
    setRightsBusy(true);
    setError(null);
    setNotice(null);
    try {
      // Two calls: the confirmation token is what stops a captured widget
      // token being enough on its own to destroy someone's data.
      const { confirmation_token } = await dataRightsApi.requestErasureToken();
      await dataRightsApi.erase(confirmation_token);
      setConfirmErasure(false);
      setNotice(t.deleteDone);
      // The identity is gone server-side; drop the local credentials so the
      // next message starts a genuinely new anonymous session.
      removeStored(WIDGET_TOKEN_KEY);
      removeStored(resumeKey(enterpriseId));
      window.location.reload();
    } catch {
      setError(t.error);
    } finally {
      setRightsBusy(false);
    }
  }, [enterpriseId, t.deleteDone, t.error]);

  const isLoading = authLoading || (isAuthenticated && conversationsLoading);

  return (
    <div className="widget-root font-sans">
      {open && (
        <section className="widget-panel" aria-label={t.assistant}>
          <header className="widget-header">
            {view === 'chat' ? (
              <button
                type="button"
                onClick={() => setView('messages')}
                className="widget-header-action widget-header-action-left"
                aria-label={t.back}
                title={t.back}
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                  <path d="m15 18-6-6 6-6" />
                </svg>
              </button>
            ) : (
              <span className="widget-header-spacer" />
            )}
            <div className="widget-title">
              <span className="widget-title-icon">
                <BotGlyph small />
              </span>
              <span>{t.assistant}</span>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="widget-header-action"
              aria-label={t.close}
              title={t.close}
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <path d="M6 6l12 12M18 6 6 18" />
              </svg>
            </button>
          </header>

          <div className="widget-disclosure" role="note">
            <div className="widget-disclosure-copy">
              <BotGlyph small />
              <span>{t.disclosure}</span>
            </div>
            <button type="button" onClick={() => setConfirmHandoff(true)}>
              {t.human}
            </button>
          </div>

          {error && <p className="widget-error">{error}</p>}
          {notice && <p className="widget-notice-banner">{notice}</p>}

          <div className="widget-content">
            {isLoading ? (
              <div className="widget-loading" aria-label="Loading">
                <span className="animate-eb-dot dot-1" />
                <span className="animate-eb-dot dot-2" />
                <span className="animate-eb-dot dot-3" />
              </div>
            ) : view === 'messages' ? (
              <div className="widget-inbox">
                <div className="widget-inbox-heading">
                  <div>
                    <p className="widget-eyebrow">{orgName}</p>
                    <h2>{t.messages}</h2>
                  </div>
                  <span>{visibleConversations.length}</span>
                </div>

                <div className="widget-conversation-list">
                  {visibleConversations.length === 0 ? (
                    <div className="widget-empty">
                      <span className="widget-empty-icon">
                        <BotGlyph />
                      </span>
                      <h3>{t.emptyTitle}</h3>
                      <p>{t.emptyBody}</p>
                    </div>
                  ) : (
                    visibleConversations.map((conversation) => (
                      <button
                        type="button"
                        className="widget-conversation-row"
                        key={conversation.id}
                        onClick={() => handleSelect(conversation)}
                      >
                        <span className="widget-conversation-avatar">
                          {orgName.charAt(0).toUpperCase()}
                          <i data-status={conversation.status} />
                        </span>
                        <span className="widget-conversation-copy">
                          <strong>
                            {conversation.title ?? t.newConversation}
                          </strong>
                          <span>
                            {conversation.last_message_preview ??
                              t.fallbackPreview}
                          </span>
                        </span>
                        <time>
                          {formatRelativeTime(
                            conversation.last_message_at ??
                              conversation.updated_at,
                            language
                          )}
                        </time>
                      </button>
                    ))
                  )}
                </div>

                <div className="widget-inbox-footer">
                  <div className="widget-memory-card">
                    {isRemembered ? (
                      <div className="widget-memory-active">
                        <span>{t.remembered}</span>
                        <button
                          type="button"
                          onClick={() => void handleForget()}
                          disabled={rememberBusy}
                        >
                          {t.forget}
                        </button>
                      </div>
                    ) : (
                      <label>
                        <input
                          type="checkbox"
                          checked={false}
                          disabled={rememberBusy || !isAuthenticated}
                          onChange={(event) => {
                            if (event.target.checked) void handleRemember();
                          }}
                        />
                        <span>
                          <strong>{t.remember}</strong>
                          <small>{t.rememberHint}</small>
                        </span>
                      </label>
                    )}
                  </div>
                  <div className="widget-rights">
                    <span className="widget-rights-label">{t.rights}</span>
                    <button
                      type="button"
                      onClick={() => void handleExport()}
                      disabled={rightsBusy || !isAuthenticated}
                    >
                      {t.exportData}
                    </button>
                    <button
                      type="button"
                      className="widget-rights-danger"
                      onClick={() => setConfirmErasure(true)}
                      disabled={rightsBusy || !isAuthenticated}
                    >
                      {t.deleteData}
                    </button>
                  </div>
                  <button
                    type="button"
                    className="widget-primary-cta"
                    onClick={() => void handleNewChat()}
                    disabled={!isAuthenticated}
                  >
                    <span>{t.newMessage}</span>
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                      <path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z" />
                    </svg>
                  </button>
                  {/* Art. 13 notice at the point of collection. Deliberately
                      not a gate -- the user can start typing immediately. */}
                  <p className="widget-privacy-notice">
                    {t.notice}{' '}
                    <a
                      href={privacyPolicyUrl()}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {t.noticeLink}
                    </a>
                  </p>
                  <p className="widget-powered">Powered by EuroBot</p>
                </div>
              </div>
            ) : (
              <ChatWindow onNewChat={handleNewChat} compact />
            )}
          </div>

          {confirmHandoff && (
            <div className="widget-confirm-backdrop">
              <div
                className="widget-confirm"
                role="dialog"
                aria-modal="true"
                aria-labelledby="widget-confirm-title"
              >
                <span className="widget-confirm-icon">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                    <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
                    <circle cx="9" cy="7" r="3.5" />
                    <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
                  </svg>
                </span>
                <h2 id="widget-confirm-title">{t.confirmTitle}</h2>
                <p>{t.confirmBody}</p>
                <div>
                  <button
                    type="button"
                    className="widget-confirm-cancel"
                    onClick={() => setConfirmHandoff(false)}
                    disabled={handoffBusy}
                  >
                    {t.cancel}
                  </button>
                  <button
                    type="button"
                    className="widget-confirm-submit"
                    onClick={() => void handleConfirmHandoff()}
                    disabled={handoffBusy}
                  >
                    {t.confirm}
                  </button>
                </div>
              </div>
            </div>
          )}
          {confirmErasure && (
            <div className="widget-confirm-backdrop">
              <div
                className="widget-confirm"
                role="dialog"
                aria-modal="true"
                aria-labelledby="widget-erasure-title"
              >
                <span className="widget-confirm-icon widget-confirm-icon-danger">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                    <path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14" />
                  </svg>
                </span>
                <h2 id="widget-erasure-title">{t.deleteTitle}</h2>
                <p>{t.deleteBody}</p>
                <div>
                  <button
                    type="button"
                    className="widget-confirm-cancel"
                    onClick={() => setConfirmErasure(false)}
                    disabled={rightsBusy}
                  >
                    {t.cancel}
                  </button>
                  <button
                    type="button"
                    className="widget-confirm-submit widget-confirm-danger"
                    onClick={() => void handleErasure()}
                    disabled={rightsBusy}
                  >
                    {t.deleteConfirm}
                  </button>
                </div>
              </div>
            </div>
          )}
        </section>
      )}

      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-label={open ? t.close : t.assistant}
        className="widget-launcher"
      >
        {open ? (
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
            <path d="m6 9 6 6 6-6" />
          </svg>
        ) : (
          <BotGlyph />
        )}
      </button>
    </div>
  );
}
